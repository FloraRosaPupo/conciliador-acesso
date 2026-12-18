"""Regras puras do conciliador de acesso.

Nada aqui acessa banco, rede ou modelo: só recebe dados e devolve decisões.
Princípio: o LLM lê, a regra decide.
"""

from __future__ import annotations

import calendar
import itertools
import re
import unicodedata
from collections import Counter
from datetime import date, datetime
from difflib import SequenceMatcher
from functools import lru_cache
from typing import Any, Literal

from pydantic import BaseModel, Field, ValidationError, field_validator

DURACAO_MESES = 12
LIMIAR_SIMILARIDADE = 0.8
DIAS_SEM_ACESSO_RISCO = 10
DIAS_NUNCA_ACESSOU_RISCO = 5
JANELA_DUPLICIDADE_DIAS = 30

Status = Literal["aprovada", "reembolsada", "cancelada"]
TIPOS_ACAO = (
    "cadastrar_oferta",
    "liberar",
    "liberar_bloqueado",
    "remover",
    "vincular_email",
    "revisar",
    "risco",
)
TIPOS_SO_LEITURA = ("revisar", "risco")  # nunca aplicadas automaticamente
GRUPO_PADRAO = "Alunos"  # grupo da comunidade quando a planilha não diz outro (anexo B/C)


def efeito_da_acao(acao: dict, vendas: list[dict], hoje: str) -> tuple[str, tuple]:
    """Traduz uma ação confirmada na operação de banco a executar: (nome da função em db, argumentos).

    A decisão (grupo, duração, quem entra) fica aqui, com teste; a API só executa.
    """
    tipo, ev = acao["tipo"], acao["evidencia"]
    if tipo == "cadastrar_oferta":
        # grupo e duração padrão da escola; o preço fica para a equipe confirmar
        return "cadastrar_oferta", (acao["id"].partition(":")[2], None, GRUPO_PADRAO, DURACAO_MESES)
    if tipo == "liberar":
        if ev.get("membro"):
            return "adicionar_grupo", (ev["membro"], ev["grupo"])
        venda = next(v for v in vendas if v["id_venda"] == ev["id_venda"])
        return "adicionar_membro", (venda["email"], venda.get("nome"), hoje, ev.get("grupo") or GRUPO_PADRAO)
    if tipo == "remover":
        return "remover_membro", (ev["membro"],)
    if tipo == "vincular_email":
        return "vincular_email", (ev["membro"], ev["email"])
    raise ValueError(f"Ação sem efeito definido: {tipo}")


# ---------------------------------------------------------------------------
# Normalização
# ---------------------------------------------------------------------------

def normalizar_email(email: str | None) -> str | None:
    if email is None:
        return None
    limpo = re.sub(r"\s+", "", str(email)).lower()
    return limpo or None


def email_valido(email: str | None) -> bool:
    return bool(email) and re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email) is not None


def normalizar_telefone(telefone: str | None) -> str | None:
    """Telefone brasileiro em E.164. Retorna None se não der para confiar."""
    if telefone is None:
        return None
    digitos = re.sub(r"\D", "", str(telefone))
    if not digitos:
        return None
    if len(digitos) in (10, 11):
        return "+55" + digitos
    if len(digitos) in (12, 13) and digitos.startswith("55"):
        return "+" + digitos
    return None


_FORMATOS_DATA = ("%d/%m/%Y", "%Y-%m-%d", "%d-%m-%Y", "%Y/%m/%d", "%d.%m.%Y")


def normalizar_data(valor: Any) -> str | None:
    """Converte para AAAA-MM-DD. Aceita dd/mm/aaaa, ISO e as duas com horário."""
    if valor is None:
        return None
    if isinstance(valor, datetime):
        return valor.date().isoformat()
    if isinstance(valor, date):
        return valor.isoformat()
    texto = str(valor).strip()
    if not texto:
        return None
    # com horário: 2026-11-23T14:02:11-03:00 · 28/11/2026 10:15
    m = re.match(r"^(\d{4}-\d{2}-\d{2}|\d{2}/\d{2}/\d{4})[T ]", texto)
    if m:
        texto = m.group(1)
    for formato in _FORMATOS_DATA:
        try:
            return datetime.strptime(texto, formato).date().isoformat()
        except ValueError:
            continue
    return None


def normalizar_valor(valor: Any) -> float | None:
    """'1.497,00', '124,75', 1497 -> float."""
    if valor is None or valor == "":
        return None
    if isinstance(valor, (int, float)):
        return float(valor)
    texto = re.sub(r"[^\d,.\-]", "", str(valor))
    if "," in texto:
        texto = texto.replace(".", "").replace(",", ".")
    try:
        return float(texto)
    except ValueError:
        return None


def sem_acento(texto: str) -> str:
    return "".join(
        c for c in unicodedata.normalize("NFKD", texto) if not unicodedata.combining(c)
    ).lower()


@lru_cache(maxsize=1024)  # poucos nomes de oferta, consultados milhares de vezes por conciliação
def chave_oferta(nome: str) -> str:
    """Ofertas são comparadas pelo nome, sem acento, caixa ou espaços extras."""
    return re.sub(r"\s+", " ", sem_acento(nome or "")).strip()


def grupos_de(membro: dict) -> set[str]:
    return {g.strip() for g in (membro.get("grupos") or "").split(",") if g.strip()}


# ---------------------------------------------------------------------------
# Datas
# ---------------------------------------------------------------------------

def somar_meses(d: date, meses: int) -> date:
    """Soma meses ajustando o dia (31/01 + 1 mês = 28 ou 29/02)."""
    total = d.month - 1 + meses
    ano = d.year + total // 12
    mes = total % 12 + 1
    dia = min(d.day, calendar.monthrange(ano, mes)[1])
    return date(ano, mes, dia)


def vencimento(data_compra: str, meses: int = DURACAO_MESES) -> str:
    return somar_meses(date.fromisoformat(data_compra), meses).isoformat()


def _d(texto: str | None) -> date | None:
    return date.fromisoformat(texto) if texto else None


# ---------------------------------------------------------------------------
# Evento de venda (saída comum dos parsers e do LLM)
# ---------------------------------------------------------------------------

class Evento(BaseModel):
    id_venda: str = Field(min_length=1)
    plataforma: Literal["A", "B", "C"]
    status: Status
    oferta: str = Field(min_length=1)
    data: str
    email: str
    nome: str | None = None
    telefone: str | None = None
    valor: float | None = None

    @field_validator("email")
    @classmethod
    def _email(cls, v: str) -> str:
        v = normalizar_email(v) or ""
        if not email_valido(v):
            raise ValueError("e-mail inválido")
        return v

    @field_validator("data")
    @classmethod
    def _data(cls, v: str) -> str:
        n = normalizar_data(v)
        if not n:
            raise ValueError("data em formato desconhecido")
        return n

    @field_validator("telefone")
    @classmethod
    def _tel(cls, v: str | None) -> str | None:
        return normalizar_telefone(v) if v else None

    @field_validator("valor", mode="before")
    @classmethod
    def _valor(cls, v: Any) -> float | None:
        return normalizar_valor(v)

    @field_validator("id_venda")
    @classmethod
    def _id(cls, v: str) -> str:
        return str(v).strip().upper()

    @field_validator("oferta", "nome")
    @classmethod
    def _limpo(cls, v: str | None) -> str | None:
        return re.sub(r"\s+", " ", str(v)).strip() if v else v


def _erros_pydantic(exc: ValidationError) -> list[str]:
    return [f"{'.'.join(str(p) for p in e['loc'])}: {e['msg']}" for e in exc.errors()]


def validar_evento(dados: dict) -> tuple[Evento | None, list[str]]:
    try:
        return Evento(**dados), []
    except ValidationError as exc:
        return None, _erros_pydantic(exc)


# ---------------------------------------------------------------------------
# Parsers dos avisos conhecidos (formatos do anexo E)
# ---------------------------------------------------------------------------

_STATUS_A = {
    "PURCHASE_APPROVED": "aprovada",
    "PURCHASE_REFUNDED": "reembolsada",
    "PURCHASE_CHARGEBACK": "reembolsada",
    "PURCHASE_CANCELED": "cancelada",
}
_STATUS_B = {
    "venda_aprovada": "aprovada",
    "aprovada": "aprovada",
    "reembolso": "reembolsada",
    "chargeback": "reembolsada",
    "cancelamento": "cancelada",
}


def _eh_formato_a(p: dict) -> bool:
    return isinstance(p.get("data"), dict) and "transaction" in p["data"] and "event" in p


def _eh_formato_b(p: dict) -> bool:
    return all(k in p for k in ("tipo", "id_venda", "data_evento", "cliente"))


def parse_aviso(payload: Any) -> dict:
    """Retorna {evento, via, erros}. Formato desconhecido: evento=None, via=None."""
    if not isinstance(payload, dict):
        return {"evento": None, "via": None, "erros": ["aviso não é um objeto JSON"]}

    if _eh_formato_a(payload):
        d = payload["data"]
        b = d.get("buyer") or payload.get("buyer") or {}
        produto = d.get("product") or {}
        status = _STATUS_A.get(str(payload.get("event", "")).upper())
        if status is None:
            return {"evento": None, "via": "A", "erros": [f"evento desconhecido: {payload.get('event')}"]}
        bruto = {
            "id_venda": d.get("transaction"),
            "plataforma": "A",
            "status": status,
            "oferta": produto.get("offer_name") or produto.get("code"),
            "data": d.get("approved_at") or d.get("refunded_at") or d.get("date"),
            "email": b.get("email"),
            "nome": b.get("name"),
            "telefone": b.get("phone"),
            "valor": d.get("price"),
        }
        evento, erros = validar_evento(bruto)
        return {"evento": evento.model_dump() if evento else None, "via": "A", "erros": erros}

    if _eh_formato_b(payload):
        c = payload.get("cliente") or {}
        status = _STATUS_B.get(str(payload.get("tipo", "")).lower())
        if status is None:
            return {"evento": None, "via": "B", "erros": [f"tipo desconhecido: {payload.get('tipo')}"]}
        bruto = {
            "id_venda": payload.get("id_venda"),
            "plataforma": "B",
            "status": status,
            "oferta": payload.get("oferta"),
            "data": payload.get("data_evento"),
            "email": c.get("email"),
            "nome": c.get("nome"),
            "telefone": c.get("telefone"),
            "valor": payload.get("valor"),
        }
        evento, erros = validar_evento(bruto)
        return {"evento": evento.model_dump() if evento else None, "via": "B", "erros": erros}

    return {"evento": None, "via": None, "erros": ["formato desconhecido"]}


def _textos_do_payload(payload: Any) -> list[str]:
    saida: list[str] = []
    if isinstance(payload, dict):
        for v in payload.values():
            saida += _textos_do_payload(v)
    elif isinstance(payload, list):
        for v in payload:
            saida += _textos_do_payload(v)
    elif payload is not None:
        saida.append(str(payload))
    return saida


def conferir_com_original(evento: dict, payload: Any) -> list[str]:
    """Guarda contra alucinação: o que o modelo extraiu precisa existir no aviso.

    Compara e-mail, id da venda, oferta e data (normalizados) com os valores do aviso.
    """
    textos = _textos_do_payload(payload)
    emails = {normalizar_email(t) for t in textos}
    brutos = {chave_oferta(str(t)) for t in textos}
    datas = {normalizar_data(t) for t in textos}
    erros = []
    if evento.get("email") not in emails:
        erros.append("e-mail não aparece no aviso original")
    if chave_oferta(str(evento.get("id_venda", ""))) not in brutos:
        erros.append("id da venda não aparece no aviso original")
    if chave_oferta(str(evento.get("oferta", ""))) not in brutos:
        erros.append("oferta não aparece no aviso original")
    if evento.get("data") not in datas:
        erros.append("data não aparece no aviso original")
    return erros


# Plano B: mapeamento por padrões de nome de campo e de valor -----------------

_CHAVES = {
    "id_venda": ("transaction", "transacao", "id_venda", "pedido", "order", "order_id", "ref", "codigo_pedido", "id"),
    "oferta": ("offer_name", "product", "produto", "oferta", "offer", "sku", "plano", "code"),
    "data": ("approved_at", "paid_at", "date", "data", "quando", "created_at", "data_evento", "when", "pago_em"),
    "nome": ("name", "nome", "comprador", "cliente_nome", "customer_name"),
    "telefone": ("phone", "telefone", "celular", "whatsapp", "fone"),
    "valor": ("price", "valor", "amount", "total"),
    "status": ("status", "situacao", "event", "evento", "tipo"),
}
_PALAVRAS_STATUS = {
    "aprovada": ("paid", "pago", "aprovad", "approved", "completed", "confirmad"),
    "reembolsada": ("refund", "reembols", "estorn", "chargeback", "devolvid"),
    "cancelada": ("cancel",),
}


def _achatar(payload: Any, prefixo: str = "") -> dict[str, Any]:
    plano: dict[str, Any] = {}
    if isinstance(payload, dict):
        for k, v in payload.items():
            plano.update(_achatar(v, f"{prefixo}{k}."))
    else:
        plano[prefixo.rstrip(".")] = payload
    return plano


def mapear_por_padroes(payload: Any, plataforma: str = "C") -> dict:
    """Tenta montar um Evento a partir de um aviso desconhecido, só com regras.

    Não grava nada: serve para uma pessoa conferir e decidir.
    """
    plano = _achatar(payload)
    mapa: dict[str, str] = {}
    bruto: dict[str, Any] = {"plataforma": plataforma}

    for caminho, valor in plano.items():
        if "email" not in bruto and isinstance(valor, str) and "@" in valor:
            bruto["email"] = valor
            mapa["email"] = caminho

    for campo, chaves in _CHAVES.items():
        for chave in chaves:  # a ordem das chaves é a prioridade
            for caminho, valor in plano.items():
                ultima = caminho.split(".")[-1].lower()
                if campo in bruto or caminho in mapa.values():
                    continue
                if ultima == chave:
                    bruto[campo] = valor
                    mapa[campo] = caminho

    if "status" in bruto:
        texto = sem_acento(str(bruto["status"]))
        bruto["status"] = next(
            (s for s, palavras in _PALAVRAS_STATUS.items() if any(p in texto for p in palavras)),
            bruto["status"],
        )

    evento, erros = validar_evento(bruto)
    return {
        "evento": evento.model_dump() if evento else None,
        "mapa_campos": mapa,
        "erros": erros,
        "origem": "plano_b",
    }


# ---------------------------------------------------------------------------
# Aplicação idempotente de evento
# ---------------------------------------------------------------------------

def aplicar_evento(vendas: list[dict], evento: dict, hoje: str) -> tuple[list[dict], str]:
    """Mesmo id_venda atualiza, não duplica. Retorna (vendas, 'criada'|'atualizada'|'sem_mudanca')."""
    novas = [dict(v) for v in vendas]
    registro = {
        "id_venda": evento["id_venda"],
        "plataforma": evento["plataforma"],
        "oferta": evento["oferta"],
        "email": evento["email"],
        "nome": evento.get("nome"),
        "telefone": evento.get("telefone"),
        "data_compra": evento["data"],
        "status": evento["status"],
        "valor": evento.get("valor"),
    }
    for i, v in enumerate(novas):
        if v["id_venda"] == registro["id_venda"]:
            # A data da compra é a do primeiro aviso: reembolso não muda a data da compra.
            registro["data_compra"] = v["data_compra"]
            registro["plataforma"] = v["plataforma"]
            for campo in ("nome", "telefone", "valor"):
                registro[campo] = registro[campo] or v.get(campo)
            mudou = any(v.get(k) != registro[k] for k in registro)
            novas[i] = {**v, **registro, "atualizado_em": hoje if mudou else v.get("atualizado_em")}
            return novas, "atualizada" if mudou else "sem_mudanca"
    novas.append({**registro, "atualizado_em": hoje})
    return novas, "criada"


# ---------------------------------------------------------------------------
# Conciliação
# ---------------------------------------------------------------------------

def similaridade(a: str, b: str) -> float:
    return SequenceMatcher(None, a, b).ratio()


Perfil = tuple[int, Counter]


def perfil(email: str) -> Perfil:
    """Tamanho e contagem de letras: calculados uma vez por e-mail."""
    return len(email), Counter(email)


def pode_ser_parecido(a: Perfil, b: Perfil, minimo: float = LIMIAR_SIMILARIDADE) -> bool:
    """Limite superior barato da similaridade (o mesmo do quick_ratio do difflib): se der False, o par nunca
    chega ao mínimo, e o cálculo caro é pulado. O resultado da conciliação não muda.
    Sem esse corte, 42 mil alunos levavam ~86 s (scripts/escala.py)."""
    (la, ca), (lb, cb) = a, b
    total = la + lb
    if not total or 2 * min(la, lb) / total < minimo:
        return False
    return 2 * sum(min(n, cb[c]) for c, n in ca.items()) / total >= minimo


def _acao(tipo: str, chave: str, titulo: str, motivo: str, evidencia: dict) -> dict:
    return {
        "id": f"{tipo}:{chave}",
        "tipo": tipo,
        "chave": chave,
        "titulo": titulo,
        "motivo": motivo,
        "evidencia": evidencia,
        "aplicavel": tipo not in TIPOS_SO_LEITURA,
    }


def _nome(v: dict) -> str:
    return v.get("nome") or v["email"]


def venda_vigente(venda: dict, hoje: str, meses: int = DURACAO_MESES) -> bool:
    return venda["status"] == "aprovada" and hoje <= vencimento(venda["data_compra"], meses)


def conciliar(ofertas: list[dict], vendas: list[dict], membros: list[dict], hoje: str) -> list[dict]:
    """Compara vendas x planilha de ofertas x comunidade e devolve as ações sugeridas."""
    hoje_d = date.fromisoformat(hoje)
    planilha = {chave_oferta(o["codigo"]): o for o in ofertas}
    acoes: list[dict] = []

    def meses(v: dict) -> int:
        return int((planilha.get(chave_oferta(v["oferta"])) or {}).get("meses") or DURACAO_MESES)

    def vigente(v: dict) -> bool:
        return venda_vigente(v, hoje, meses(v))

    membro_por_email: dict[str, dict] = {}
    for m in membros:
        membro_por_email[m["email"]] = m
        if m.get("email_venda"):
            membro_por_email[m["email_venda"]] = m

    vendas_por_email: dict[str, list[dict]] = {}
    for v in vendas:
        vendas_por_email.setdefault(v["email"], []).append(v)

    def tem_vigente(email: str) -> bool:
        return any(vigente(v) for v in vendas_por_email.get(email, []))

    orfaos = [m for m in membros if m["email"] not in vendas_por_email and m.get("email_venda") not in vendas_por_email]
    perfis_orfaos = {m["email"]: perfil(m["email"]) for m in orfaos}
    orfaos_sugeridos: set[str] = set()
    ofertas_faltando: dict[str, tuple[str, list[str]]] = {}

    for v in sorted(vendas, key=lambda x: x["id_venda"]):
        if v["status"] != "aprovada":
            continue
        venc = vencimento(v["data_compra"], meses(v))
        membro = membro_por_email.get(v["email"])
        oferta = planilha.get(chave_oferta(v["oferta"]))
        evid = {
            "id_venda": v["id_venda"], "email": v["email"], "oferta": v["oferta"],
            "data_compra": v["data_compra"], "vencimento": venc, "plataforma": v["plataforma"],
        }

        if hoje > venc:
            if membro and not tem_vigente(v["email"]):
                acoes.append(_acao(
                    "remover", membro["email"],
                    f"Remover {_nome(v)} da comunidade",
                    f"Acesso de {meses(v)} meses venceu em {_br(venc)} e o membro continua dentro.",
                    {**evid, "membro": membro["email"]},
                ))
            continue

        if oferta is None:
            if not membro:
                ofertas_faltando.setdefault(chave_oferta(v["oferta"]), (v["oferta"], []))[1].append(v["id_venda"])
                acoes.append(_acao(
                    "liberar_bloqueado", v["id_venda"],
                    f"Liberar {_nome(v)} (bloqueado pela oferta)",
                    f"Pagou a \"{v['oferta']}\", que não está na planilha. Cadastre a oferta antes de liberar.",
                    evid,
                ))
            continue

        grupo = oferta.get("grupo") or GRUPO_PADRAO
        if membro:
            if grupo not in grupos_de(membro):  # "estou no grupo errado"
                acoes.append(_acao(
                    "liberar", v["id_venda"],
                    f"Colocar {_nome(v)} no grupo {grupo}",
                    f"Está na comunidade, mas fora do grupo \"{grupo}\" que a oferta dá direito.",
                    {**evid, "membro": membro["email"], "grupo": grupo, "grupos_atuais": membro.get("grupos")},
                ))
            continue

        pv = perfil(v["email"])
        candidatos = [(similaridade(v["email"], m["email"]), m) for m in orfaos
                      if m["email"] not in orfaos_sugeridos and pode_ser_parecido(pv, perfis_orfaos[m["email"]])]
        melhor = max(candidatos, key=lambda c: c[0], default=None)
        if melhor and melhor[0] >= LIMIAR_SIMILARIDADE:
            orfaos_sugeridos.add(melhor[1]["email"])
            acoes.append(_acao(
                "vincular_email", v["id_venda"],
                f"Vincular {melhor[1]['email']} à compra de {v['email']}",
                f"E-mail da compra diferente do e-mail da comunidade (similaridade {melhor[0]:.2f}).",
                {**evid, "membro": melhor[1]["email"], "similaridade": round(melhor[0], 2)},
            ))
        else:
            acoes.append(_acao(
                "liberar", v["id_venda"],
                f"Liberar acesso de {_nome(v)}",
                f"Compra aprovada e vigente, sem acesso à comunidade (grupo \"{grupo}\").",
                {**evid, "grupo": grupo},
            ))

    for _, (nome_oferta, ids) in sorted(ofertas_faltando.items()):
        acoes.append(_acao(
            "cadastrar_oferta", nome_oferta,
            f"Cadastrar \"{nome_oferta}\" na planilha de ofertas",
            f"Oferta vendida que não está na planilha; {len(ids)} aluno(s) pagaram e estão bloqueados.",
            {"oferta": nome_oferta, "vendas": ids},
        ))

    # Reembolsados/cancelados que continuam com acesso
    for email, vs in sorted(vendas_por_email.items()):
        encerradas = [v for v in vs if v["status"] in ("reembolsada", "cancelada")]
        membro = membro_por_email.get(email)
        if encerradas and membro and not tem_vigente(email):
            v = encerradas[0]
            acoes.append(_acao(
                "remover", membro["email"],
                f"Remover {_nome(v)} da comunidade",
                f"Venda {v['id_venda']} {v['status']} e o membro continua com acesso.",
                {"id_venda": v["id_venda"], "status": v["status"], "email": email, "membro": membro["email"]},
            ))

    # Membro sem venda correspondente (e sem sugestão de vínculo)
    for m in sorted(orfaos, key=lambda x: x["email"]):
        if m["email"] in orfaos_sugeridos:
            continue
        acoes.append(_acao(
            "revisar", f"membro/{m['email']}",
            f"Conferir membro sem venda: {m['email']}",
            "Está na comunidade, mas nenhuma venda tem esse e-mail. Pode ser cortesia, equipe ou acesso indevido.",
            {"membro": m["email"], "ultimo_acesso": m.get("ultimo_acesso")},
        ))

    # Duplicidade: duas compras aprovadas e vigentes do mesmo e-mail em até 30 dias
    for email, vs in sorted(vendas_por_email.items()):
        vigentes = sorted((v for v in vs if vigente(v)), key=lambda v: v["data_compra"])
        for a, b in itertools.pairwise(vigentes):
            if (_d(b["data_compra"]) - _d(a["data_compra"])).days <= JANELA_DUPLICIDADE_DIAS:
                acoes.append(_acao(
                    "revisar", f"duplicidade/{email}",
                    f"Possível compra em dobro: {email}",
                    f"Vendas {a['id_venda']} e {b['id_venda']} em menos de {JANELA_DUPLICIDADE_DIAS} dias. Uma pessoa confere antes de qualquer estorno.",
                    {"email": email, "vendas": [a["id_venda"], b["id_venda"]]},
                ))
                break

    # Risco de abandono: só para quem tem acesso legítimo
    for m in sorted(membros, key=lambda x: x["email"]):
        emails = {m["email"], m.get("email_venda")} - {None}
        vigentes = [v for e in emails for v in vendas_por_email.get(e, []) if vigente(v)]
        if not vigentes:
            continue
        ultimo = _d(m.get("ultimo_acesso"))
        # sem data de entrada na comunidade, conta a partir da compra
        entrou = _d(m.get("entrou_em")) or min(_d(v["data_compra"]) for v in vigentes)
        if ultimo and (hoje_d - ultimo).days > DIAS_SEM_ACESSO_RISCO:
            motivo = f"Sem acessar há {(hoje_d - ultimo).days} dias."
        elif not ultimo and (hoje_d - entrou).days > DIAS_NUNCA_ACESSOU_RISCO:
            motivo = f"Nunca acessou; comprou há {(hoje_d - entrou).days} dias. Quem falta às aulas ao vivo no primeiro mês raramente renova."
        else:
            continue
        acoes.append(_acao(
            "risco", m["email"], f"Aluno em risco: {_nome(vigentes[0])}", motivo,
            {"membro": m["email"], "ultimo_acesso": m.get("ultimo_acesso"), "desde": entrou.isoformat()},
        ))

    return acoes


def resumo(acoes: list[dict]) -> dict:
    conta = {t: 0 for t in TIPOS_ACAO}
    for a in acoes:
        conta[a["tipo"]] += 1
    return {
        "pagantes_sem_acesso": conta["liberar"] + conta["liberar_bloqueado"] + conta["vincular_email"],
        "acessos_indevidos": conta["remover"],
        "ofertas_sem_cadastro": conta["cadastrar_oferta"],
        "alunos_em_risco": conta["risco"],
        "para_revisar": conta["revisar"],
        "por_tipo": conta,
        "total": len(acoes),
    }


# ---------------------------------------------------------------------------
# Ficha do aluno
# ---------------------------------------------------------------------------

def montar_ficha(email: str, vendas: list[dict], membros: list[dict], acoes: list[dict], hoje: str) -> dict:
    minhas = [v for v in vendas if v["email"] == email]
    membro = next((m for m in membros if m["email"] == email or m.get("email_venda") == email), None)
    if membro:
        emails = {membro["email"], membro.get("email_venda")} - {None}
        minhas = [v for v in vendas if v["email"] in emails]
    vigente = any(venda_vigente(v, hoje) for v in minhas)
    if vigente and membro:
        situacao = "com acesso"
    elif vigente:
        situacao = "pagou e está sem acesso"
    elif membro:
        situacao = "com acesso sem contrato vigente"
    else:
        situacao = "sem contrato e sem acesso"
    chaves = {email} | ({membro["email"]} if membro else set()) | {v["id_venda"] for v in minhas}
    pendentes = [
        a for a in acoes
        if a["chave"] in chaves or a["chave"].split("/")[-1] in chaves
        or a["evidencia"].get("email") in chaves or a["evidencia"].get("membro") in chaves
    ]
    nome = next((v.get("nome") for v in minhas if v.get("nome")), None) or (membro or {}).get("nome")
    return {
        "email": email,
        "nome": nome or nome_do_email(email),
        "telefone": next((v.get("telefone") for v in minhas if v.get("telefone")), None),
        "situacao": situacao,
        "vendas": [
            {**v, "vencimento": vencimento(v["data_compra"]), "vigente": venda_vigente(v, hoje)}
            for v in sorted(minhas, key=lambda x: x["data_compra"])
        ],
        "membro": membro,
        "acoes_pendentes": pendentes,
    }


def nome_do_email(email: str) -> str:
    """'ana.souza@x' -> 'Ana Souza' (os anexos não trazem nome; os webhooks trazem)."""
    partes = re.split(r"[._\-]", email.split("@")[0])
    return " ".join(p.capitalize() for p in partes[:2] if p)


def buscar_emails(q: str, vendas: list[dict], membros: list[dict]) -> list[str]:
    """Busca por e-mail, primeiro nome ou telefone. Retorna e-mails de compra (ou da comunidade)."""
    q = (q or "").strip()
    if not q:
        return []
    achados: list[str] = []
    email_q = normalizar_email(q)
    digitos = re.sub(r"\D", "", q)
    nome_q = sem_acento(q).split()[0]
    pessoas = [(v["email"], v.get("nome") or nome_do_email(v["email"]), v.get("telefone")) for v in vendas]
    pessoas += [(m.get("email_venda") or m["email"], m.get("nome") or nome_do_email(m["email"]), None) for m in membros]
    for email, nome, tel in pessoas:
        por_email = "@" in q and email_q and email_q in email
        por_tel = len(digitos) >= 8 and tel and re.sub(r"\D", "", tel).endswith(digitos[-8:])
        por_nome = "@" not in q and not digitos and nome and sem_acento(nome).split()[0] == nome_q
        if (por_email or por_tel or por_nome) and email not in achados:
            achados.append(email)
    return achados


def _br(iso: str) -> str:
    return date.fromisoformat(iso).strftime("%d/%m/%Y")


def contexto_minimo(ficha: dict) -> dict:
    """Só o que o modelo precisa para redigir (LGPD): sem e-mail, telefone ou valor."""
    ultima = ficha["vendas"][-1] if ficha["vendas"] else None
    membro = ficha.get("membro") or {}
    return {
        "primeiro_nome": (ficha.get("nome") or "aluno(a)").split()[0],
        "situacao": ficha["situacao"],
        "id_compra": ultima["id_venda"] if ultima else None,
        "oferta": ultima["oferta"] if ultima else None,
        "data_compra": _br(ultima["data_compra"]) if ultima else None,
        "vencimento": _br(ultima["vencimento"]) if ultima else None,
        "status_compra": ultima["status"] if ultima else None,
        "nivel": membro.get("nivel"),
        "pendencias": [a["titulo"] for a in ficha.get("acoes_pendentes", []) if a["tipo"] != "risco"],
    }


def resposta_padrao(ficha: dict, categoria: str) -> str:
    """Plano B da redação: modelo de texto por regra, só com fatos da ficha."""
    c = contexto_minimo(ficha)
    ola = f"Olá, {c['primeiro_nome']}! Obrigado por escrever."
    if categoria == "acesso":
        if c["situacao"] == "com acesso":
            corpo = (f"Sua compra {c['id_compra']} está ativa até {c['vencimento']} e o seu cadastro na comunidade está ativo. "
                     "Se ainda não conseguir entrar, responda com um print da tela que a equipe verifica.")
        elif c["situacao"] == "pagou e está sem acesso":
            corpo = (f"Encontramos sua compra {c['id_compra']} de {c['data_compra']}. "
                     "A equipe vai verificar o seu acesso e te avisa por aqui assim que estiver resolvido.")
        else:
            corpo = "Não encontramos uma compra ativa com este e-mail. Pode nos enviar o e-mail usado no pagamento?"
    elif categoria == "aula_ao_vivo":
        corpo = "O calendário e os links das aulas ao vivo ficam na comunidade. A equipe vai confirmar o horário da sua turma."
    elif categoria == "nivel":
        nivel = f" Hoje seu nível registrado é {c['nivel']}." if c.get("nivel") else ""
        corpo = f"Você pode enviar a autoavaliação de nível agora; um professor confirma na primeira aula ao vivo.{nivel}"
    elif categoria == "conteudo":
        corpo = "Obrigado pelo aviso sobre o material. A equipe vai verificar e te responde por aqui."
    else:
        corpo = "A equipe vai ler sua mensagem e te responde por aqui."
    return f"{ola} {corpo}"


# ---------------------------------------------------------------------------
# Juiz determinístico da resposta
# ---------------------------------------------------------------------------

_RE_DATA = re.compile(r"\b(\d{2}/\d{2}/\d{4}|\d{4}-\d{2}-\d{2})\b")
_RE_ID = re.compile(r"\b(V\d{3,}|[ABC]-\d{3,})\b", re.IGNORECASE)
_RE_FEITO = {
    "liberar": re.compile(r"\b(j[aá] )?(liberei|liberamos|foi liberad[oa]|est[aá] liberad[oa]|acesso (j[aá] )?liberado|adicionei|adicionamos)\b", re.IGNORECASE),
    "remover": re.compile(r"\b(removi|removemos|foi removid[oa])\b", re.IGNORECASE),
    "reembolso": re.compile(r"\b(reembolsei|reembolsamos|reembolso (foi|j[aá]) (feito|realizado|processado|aprovado)|estornei|estornamos|estorno (foi|j[aá]) (feito|realizado))\b", re.IGNORECASE),
    "cancelar": re.compile(r"\b(cancelei|cancelamos|foi cancelad[oa])\b", re.IGNORECASE),
    "vincular": re.compile(r"\b(vinculei|vinculamos|atualizei (o|seu) e-?mail)\b", re.IGNORECASE),
}


def juiz(texto: str, ficha: dict | None, acoes_feitas: list[str] | None = None) -> dict:
    """Confere uma resposta contra a ficha: datas, IDs de compra e ações ditas como feitas.

    acoes_feitas: tipos de ação já registrados na auditoria para esse aluno (ex.: ['liberar']).
    """
    problemas: list[str] = []
    ficha = ficha or {"vendas": [], "membro": None}
    acoes_feitas = acoes_feitas or []

    datas_validas: set[str] = set()
    for v in ficha.get("vendas", []):
        datas_validas |= {v["data_compra"], v["vencimento"]}
    membro = ficha.get("membro") or {}
    datas_validas |= {d for d in (membro.get("entrou_em"), membro.get("ultimo_acesso")) if d}

    for bruto in _RE_DATA.findall(texto):
        if normalizar_data(bruto) not in datas_validas:
            problemas.append(f"Data {bruto} não confere com a ficha.")

    ids_validos = {v["id_venda"].upper() for v in ficha.get("vendas", [])}
    for bruto in _RE_ID.findall(texto):
        if bruto.upper() not in ids_validos:
            problemas.append(f"ID de compra {bruto} não pertence a este aluno.")

    equivalencia = {"liberar": ("liberar", "liberar_bloqueado"), "remover": ("remover",),
                    "vincular": ("vincular_email",), "reembolso": (), "cancelar": ()}
    for acao, padrao in _RE_FEITO.items():
        m = padrao.search(texto)
        if m and not any(t in acoes_feitas for t in equivalencia[acao]):
            problemas.append(f"Diz que a ação foi feita (\"{m.group(0)}\"), mas não há registro dela.")

    return {"aprovado": not problemas, "problemas": problemas, "origem": "regra"}


# ---------------------------------------------------------------------------
# Filtro de risco e destino da mensagem
# ---------------------------------------------------------------------------

_TERMOS_RISCO = re.compile(
    r"\b(reembols\w*|cancel\w*|cobran\w*|cobrad\w*|cobrar\w*|estorn\w*|processo|processar|procon|"
    r"chargeback|advogad\w*|devolu\w* do dinheiro|meu dinheiro de volta)\b"
)
# "a aula de quinta foi cancelada?" é logística (19% do suporte), não risco financeiro
_CANCELAMENTO_DE_AULA = re.compile(r"\b(aula|live|encontro|turma|professor)\b")
_CANCELAMENTO_DE_COMPRA = re.compile(r"\b(assinatura|curso|compra|plano|matricula|programa|contrato|pagamento)\b")

CATEGORIAS = ("acesso", "aula_ao_vivo", "nivel", "financeiro", "conteudo", "outros")
LIMIAR_AGENTE = 0.7


def filtro_risco(texto: str) -> str | None:
    """Devolve o termo de risco encontrado (sem acento, minúsculo) ou None."""
    t = sem_acento(texto)
    for m in _TERMOS_RISCO.finditer(t):
        termo = m.group(0)
        if termo.startswith("cancel") and _CANCELAMENTO_DE_AULA.search(t) and not _CANCELAMENTO_DE_COMPRA.search(t):
            continue
        return termo
    return None


def destino(categoria: str, confianca: float, termo_risco: str | None = None) -> str:
    if termo_risco or categoria == "financeiro" or confianca < LIMIAR_AGENTE:
        return "pessoa"
    return "agente"


# ---------------------------------------------------------------------------
# Sugestão de nível pela autoavaliação (texto livre)
# ---------------------------------------------------------------------------

NIVEIS = ("Básico", "Intermediário", "Avançado")

_SINAIS_NIVEL = (
    # (peso, padrão sem acento, rótulo para a justificativa)
    (2, r"sem legenda", "entende sem legenda"),
    (2, r"fluente", "diz ser fluente"),
    (2, r"(reunio\w*|apresenta\w*) em ingles", "reuniões/apresentações em inglês"),
    (2, r"morei \w+ anos?|morei (dois|tres|varios) anos", "morou anos fora"),
    (1, r"\bmorei\b", "morou fora"),
    (1, r"\bentendo\b", "entende"),
    (1, r"\bseries?\b|\bfilmes?\b", "séries/filmes"),
    (1, r"uso (o )?ingles", "usa inglês"),
    (1, r"e-?mails?", "escreve e-mails"),
    (1, r"\bleio\b|\bviajo\b", "lê/viaja"),
    (-1, r"\bbasico\b|comecando|\bpouco\b|nao sei nada", "diz saber pouco"),
    (-2, r"\btravo\b|\btrava\b|vergonha de falar|nao consigo falar|tenho vergonha", "trava para falar"),
)


def sugerir_nivel_regra(texto: str) -> dict:
    """Plano B: sinais de palavras na autoavaliação. Fala pesa porque o curso é de conversação."""
    if not texto or not texto.strip():
        raise ValueError("autoavaliação vazia")
    t = sem_acento(texto)
    pontos, sinais, usados = 0, [], set()
    for peso, padrao, rotulo in _SINAIS_NIVEL:
        if re.search(padrao, t) and rotulo not in usados:
            if rotulo == "morou fora" and "morou anos fora" in usados:
                continue
            pontos += peso
            sinais.append(f"{rotulo} ({peso:+d})")
            usados.add(rotulo)
    nivel = "Básico" if pontos <= 0 else "Intermediário" if pontos <= 2 else "Avançado"
    return {
        "nivel": nivel,
        "confianca": 0.5 if sinais else 0.3,
        "justificativa": f"Pontos {pontos:+d}: " + (", ".join(sinais) if sinais else "nenhum sinal reconhecido") + ".",
        "origem": "regra",
        "revisao": "Professor confirma na primeira aula ao vivo.",
    }


CERTEZA_MINIMA_NIVEL = 0.6  # abaixo disso, a sugestão do modelo não substitui a da regra


def motivo_para_manter_regra(nivel_modelo: str, certeza: float, nivel_regra: str) -> str | None:
    """Decide se a sugestão de nível do modelo vale. Devolve o motivo para manter a regra, ou None.

    Caso real (anexo D): a Karen, avaliada Intermediário pelo professor, recebeu "Básico" do modelo com
    certeza 35%; a regra dizia Intermediário. Com certeza baixa, o modelo não deve prevalecer.
    """
    distancia = abs(NIVEIS.index(nivel_modelo) - NIVEIS.index(nivel_regra))
    if distancia > 1:
        return f"Modelo sugeriu {nivel_modelo}, longe demais da regra ({nivel_regra}): mantida a regra."
    if distancia and certeza < CERTEZA_MINIMA_NIVEL:
        return (f"Modelo sugeriu {nivel_modelo} com certeza {certeza:.0%} (abaixo de {CERTEZA_MINIMA_NIVEL:.0%}), "
                f"diferente da regra ({nivel_regra}): mantida a regra.")
    return None
