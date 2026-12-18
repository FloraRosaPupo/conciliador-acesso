"""Regras determinísticas do conciliador de acesso.

Nada aqui usa LLM. Quem tem acesso, o que liberar ou remover e como cruzar
dados são decisões de regra, para serem exatas, testáveis e auditáveis.
"""
from __future__ import annotations

import re
from datetime import date, datetime, timedelta, timezone
from typing import Any

DEFAULTS = {"hoje": "2026-12-03", "dias_sem_acesso": 10, "dias_nunca_acessou": 5, "limiar_email": 0.8}

# ---------- Normalização ----------

def norm_email(s: Any) -> str:
    return str(s or "").strip().lower()


def norm_phone(s: Any) -> str:
    d = re.sub(r"\D", "", str(s or ""))
    if not d:
        return ""
    if len(d) in (10, 11):
        d = "55" + d
    return "+" + d


def norm_date(s: Any) -> str:
    s = str(s or "").strip()
    m = re.match(r"^(\d{2})/(\d{2})/(\d{4})", s)
    if m:
        return f"{m[3]}-{m[2]}-{m[1]}"
    m = re.match(r"^(\d{4})-(\d{2})-(\d{2})", s)
    if m:
        return f"{m[1]}-{m[2]}-{m[3]}"
    return ""


def norm_offer(s: Any) -> str:
    return re.sub(r"\s+", " ", str(s or "")).strip()


def offer_key(s: Any) -> str:
    return norm_offer(s).lower()


def fmt(iso: str) -> str:
    if iso and re.match(r"^\d{4}-\d{2}-\d{2}$", iso):
        return f"{iso[8:10]}/{iso[5:7]}/{iso[:4]}"
    return iso or "—"


def add_months(iso: str, n: int) -> str:
    y, m, d = map(int, iso.split("-"))
    total = m - 1 + n
    y, m = y + total // 12, total % 12 + 1
    # Ajusta o dia para meses curtos
    for day in (d, 30, 29, 28):
        try:
            return date(y, m, day).isoformat()
        except ValueError:
            continue
    return date(y, m, 28).isoformat()


def days_between(a: str, b: str) -> int:
    return (date.fromisoformat(b) - date.fromisoformat(a)).days


# ---------- Correspondência de e-mails ----------

def _lev(a: str, b: str) -> int:
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        cur = [i]
        for j, cb in enumerate(b, 1):
            cur.append(min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (ca != cb)))
        prev = cur
    return prev[-1]


def email_similarity(a: str, b: str) -> float:
    la, lb = a.split("@")[0], b.split("@")[0]
    if la == lb:
        return 0.95
    if any(lb.startswith(la + sep) or la.startswith(lb + sep) for sep in (".", "_")):
        return 0.85
    d = _lev(la, lb)
    return max(0.0, 1 - d / max(len(la), len(lb)))


# ---------- Avisos (webhooks) ----------

def _status_from(s: Any) -> str:
    t = str(s)
    if re.search(r"refund|reembols|chargeback|estorn|cancel", t, re.I):
        return "reembolsada"
    if re.search(r"approv|aprov|paid|pago|complete|sucesso", t, re.I):
        return "aprovada"
    return ""


def _validate(e: dict) -> list[str]:
    erros = []
    if not e.get("id_venda"):
        erros.append("sem id da venda")
    if e.get("tipo") not in ("aprovada", "reembolsada"):
        erros.append("tipo de evento não reconhecido")
    if not re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", e.get("email", "")):
        erros.append("e-mail inválido")
    if not e.get("oferta") and e.get("tipo") == "aprovada":
        erros.append("sem nome de oferta")
    if not e.get("data"):
        erros.append("sem data")
    return erros


def parse_webhook(w: dict) -> dict:
    """Converte o aviso de uma plataforma conhecida para o formato único.

    Devolve {"evento", "via", "erros"}. Formato desconhecido não entra aqui:
    quem traduz é o adaptador de IA (ou o plano B por padrões), com validação depois.
    """
    if isinstance(w.get("data"), dict) and "transaction" in w["data"] and "event" in w:
        d = w["data"]
        e = {
            "id_venda": d["transaction"], "tipo": _status_from(w["event"]),
            "data": norm_date(d.get("approved_at") or d.get("refunded_at")),
            "email": norm_email((d.get("buyer") or {}).get("email")),
            "nome": (d.get("buyer") or {}).get("name", ""),
            "telefone": norm_phone((d.get("buyer") or {}).get("phone")),
            "oferta": norm_offer((d.get("product") or {}).get("offer_name")), "plataforma": "A",
        }
        return {"evento": e, "via": "regra · plataforma A", "erros": _validate(e)}
    if w.get("tipo") and w.get("id_venda"):
        cli = w.get("cliente") or {}
        e = {
            "id_venda": w["id_venda"], "tipo": _status_from(w["tipo"]), "data": norm_date(w.get("data_evento")),
            "email": norm_email(cli.get("email")), "nome": cli.get("nome", ""),
            "telefone": norm_phone(cli.get("telefone")), "oferta": norm_offer(w.get("oferta")), "plataforma": "B",
        }
        return {"evento": e, "via": "regra · plataforma B", "erros": _validate(e)}
    return {"evento": None, "via": "desconhecido", "erros": ["formato não reconhecido pelas regras"]}


def heuristic_map(w: Any) -> dict:
    """Plano B sem IA: procura campos pelo conteúdo e pelo nome da chave."""
    found: dict[str, str] = {}

    def walk(o: Any, path: list[str]) -> None:
        if isinstance(o, dict):
            for k, v in o.items():
                walk(v, path + [k])
            return
        if isinstance(o, list):
            for v in o:
                walk(v, path)
            return
        k = ".".join(path).lower()
        v = str(o)
        if "email" not in found and "@" in v and "." in v:
            found["email"] = v
        elif "telefone" not in found and re.search(r"phone|tel|mobile|celular|whats", k):
            found["telefone"] = v
        elif "id_venda" not in found and re.search(r"transaction|order|venda|code|id", k) and re.search(r"\d", v) and not re.search(r"phone|tel", k):
            found["id_venda"] = v
        elif "data" not in found and re.search(r"date|data|_at|time", k):
            found["data"] = v
        elif "oferta" not in found and re.search(r"offer|oferta|product|produto|item|title|plan", k):
            found["oferta"] = v
        elif "nome" not in found and re.search(r"name|nome", k):
            found["nome"] = v
        if "tipo" not in found and re.search(r"event|evt|tipo|status|type", k):
            st = _status_from(v)
            if st:
                found["tipo"] = st

    walk(w, [])
    return {
        "id_venda": found.get("id_venda", ""), "tipo": found.get("tipo", ""), "data": norm_date(found.get("data")),
        "email": norm_email(found.get("email")), "nome": found.get("nome", ""),
        "telefone": norm_phone(found.get("telefone")), "oferta": norm_offer(found.get("oferta")), "plataforma": "?",
    }


def apply_event(vendas: list[dict], e: dict) -> tuple[list[dict], str]:
    """Aplica um evento. O mesmo aviso repetido não duplica a venda (idempotente)."""
    out = [dict(v) for v in vendas]
    for v in out:
        if v["id"] == e["id_venda"]:
            if e["tipo"] == "reembolsada":
                v["status"] = "reembolsada"
            elif e["tipo"] == "aprovada" and v["status"] != "reembolsada":
                v["status"] = "aprovada"
            v["email"] = e.get("email") or v["email"]
            v["telefone"] = e.get("telefone") or v["telefone"]
            v["nome"] = e.get("nome") or v["nome"]
            return out, "atualizada"
    out.append({"id": e["id_venda"], "data": e["data"], "email": e["email"], "plataforma": e["plataforma"],
                "oferta": e["oferta"], "status": e["tipo"], "telefone": e["telefone"], "nome": e["nome"]})
    return out, "nova"


# ---------- Conciliação ----------

def _acao(tipo: str, prioridade: int, chave: str, **kw: Any) -> dict:
    return {"id": f"{tipo}:{chave}", "tipo": tipo, "prioridade": prioridade, **kw}


def reconcile(state: dict, cfg: dict | None = None) -> dict:
    """Compara o que deveria existir (vendas válidas × ofertas) com o que existe (membros)."""
    c = {**DEFAULTS, **(cfg or {})}
    oferta_por_chave = {offer_key(o["oferta"]): o for o in state["ofertas"]}
    membro_por_email = {norm_email(m["email"]): m for m in state["membros"]}
    vinculos = state.get("vinculos", {})
    acoes: list[dict] = []
    usados: set[str] = set()
    alunos: list[dict] = []

    for v in state["vendas"]:
        email = norm_email(v["email"])
        oferta = oferta_por_chave.get(offer_key(v["oferta"]))
        vence = add_months(v["data"], oferta["meses"]) if oferta else ""
        vencido = bool(vence) and vence <= c["hoje"]
        deve = v["status"] == "aprovada" and not vencido
        email_com = vinculos.get(email, email)
        m = membro_por_email.get(email_com)
        if m:
            usados.add(email_com)
        alunos.append({"venda": v, "email": email, "oferta": oferta, "vence": vence, "vencido": vencido,
                       "deve": deve, "membro": m, "email_com": email_com})

    # Ofertas vendidas sem cadastro, agrupadas
    sem_cadastro: dict[str, list[str]] = {}
    for a in alunos:
        if not a["oferta"] and a["venda"]["status"] == "aprovada":
            sem_cadastro.setdefault(norm_offer(a["venda"]["oferta"]), []).append(a["email"])
    for nome, emails in sem_cadastro.items():
        acoes.append(_acao("cadastrar_oferta", 1, nome, oferta=nome, alunos=emails,
                           titulo=f"Cadastrar a oferta “{nome}” na planilha",
                           motivo=f"{len(emails)} venda(s) aprovada(s) desta oferta não têm grupo definido, então a automação não libera o acesso."))

    def membros_livres() -> list[dict]:
        return [m for m in state["membros"] if norm_email(m["email"]) not in usados]

    for a in alunos:
        v = a["venda"]
        if a["deve"] and not a["membro"]:
            melhor, score = None, 0.0
            for m in membros_livres():
                s = email_similarity(a["email"], norm_email(m["email"]))
                if s >= c["limiar_email"] and s > score:
                    melhor, score = m, s
            if melhor:
                usados.add(norm_email(melhor["email"]))
                acoes.append(_acao("vincular_email", 2, a["email"], aluno=a["email"], venda=v["id"],
                                   emailComunidade=melhor["email"], confianca=round(score, 2),
                                   titulo=f"Vincular {a['email']} a {melhor['email']}",
                                   motivo=f"Comprou com um e-mail e parece ter entrado na comunidade com outro (semelhança {round(score * 100)}%). Confirmar com o aluno antes de unir."))
            elif not a["oferta"]:
                acoes.append(_acao("liberar_bloqueado", 1, a["email"], aluno=a["email"], venda=v["id"], oferta=v["oferta"],
                                   titulo=f"Liberar {a['email']}",
                                   motivo=f"Pagou ({v['id']}, plataforma {v['plataforma']}) e está sem acesso. Bloqueado até a oferta “{v['oferta']}” ser cadastrada."))
            else:
                acoes.append(_acao("liberar", 1, a["email"], aluno=a["email"], venda=v["id"], grupo=a["oferta"]["grupo"],
                                   titulo=f"Liberar {a['email']} no grupo {a['oferta']['grupo']}",
                                   motivo=f"Pagou ({v['id']}, plataforma {v['plataforma']}) e não está na comunidade."))
        elif a["deve"] and a["membro"]:
            if a["oferta"] and a["oferta"]["grupo"] not in a["membro"]["grupos"]:
                acoes.append(_acao("mover", 2, a["email"], aluno=a["email"], grupo=a["oferta"]["grupo"],
                                   titulo=f"Colocar {a['email_com']} no grupo {a['oferta']['grupo']}",
                                   motivo="Está na comunidade, mas fora do grupo que a oferta dá direito."))
            u = a["membro"]["ultimo"]
            dias_compra = days_between(v["data"], c["hoje"])
            if u == "nunca" and dias_compra >= c["dias_nunca_acessou"]:
                acoes.append(_acao("risco", 3, a["email"], aluno=a["email"], titulo=f"Contatar {a['email']}: nunca acessou",
                                   motivo=f"Comprou há {dias_compra} dias e nunca entrou. Quem não vai a nenhuma aula ao vivo nos primeiros 30 dias raramente renova."))
            elif re.match(r"^\d{4}-\d{2}-\d{2}$", u) and days_between(u, c["hoje"]) >= c["dias_sem_acesso"]:
                d = days_between(u, c["hoje"])
                acoes.append(_acao("risco", 3, a["email"], aluno=a["email"], titulo=f"Contatar {a['email']}: {d} dias sem acessar",
                                   motivo=f"Último acesso em {fmt(u)}. Sinal de abandono no início do programa."))
        elif not a["deve"] and a["membro"]:
            porque = f"foi reembolsada ({v['id']})" if v["status"] == "reembolsada" else f"venceu em {fmt(a['vence'])} ({v['id']}, comprada em {fmt(v['data'])})"
            acoes.append(_acao("remover", 1, a["email_com"], aluno=a["email_com"], venda=v["id"],
                               titulo=f"Remover {a['email_com']} do grupo", motivo=f"Ainda tem acesso, mas a compra {porque}."))

    for m in membros_livres():
        acoes.append(_acao("revisar", 2, norm_email(m["email"]), aluno=m["email"],
                           titulo=f"Revisar {m['email']}: sem venda encontrada",
                           motivo=f"Está no grupo {', '.join(m['grupos'])}, mas nenhuma venda nas 3 plataformas explica o acesso. Pode ser bolsa, cortesia, outro e-mail ou acesso indevido."))

    acoes.sort(key=lambda x: x["prioridade"])

    def conta(*tipos: str) -> int:
        return sum(1 for a in acoes if a["tipo"] in tipos)

    resumo = {
        "semAcesso": conta("liberar", "liberar_bloqueado", "vincular_email"),
        "acessoIndevido": conta("remover", "revisar"),
        "ofertasSemCadastro": conta("cadastrar_oferta"),
        "emRisco": conta("risco"),
        "total": len(acoes),
        "saudaveis": sum(1 for a in alunos if a["deve"] and a["membro"]),
    }
    return {"acoes": acoes, "resumo": resumo}


def apply_action(state: dict, acao: dict, extra: dict | None = None) -> dict:
    """Simula o efeito de uma ação sobre o estado (a integração real chamaria a API das ferramentas)."""
    extra = extra or {}
    s = {**state, "membros": [dict(m, grupos=list(m["grupos"])) for m in state["membros"]],
         "ofertas": [dict(o) for o in state["ofertas"]], "vinculos": dict(state.get("vinculos", {}))}
    t = acao["tipo"]
    if t == "liberar":
        s["membros"].append({"email": acao["aluno"], "grupos": [acao["grupo"]], "nivel": "Básico", "ultimo": "recém-liberado"})
    elif t in ("remover", "revisar"):
        s["membros"] = [m for m in s["membros"] if norm_email(m["email"]) != norm_email(acao["aluno"])]
    elif t == "vincular_email":
        s["vinculos"][acao["aluno"]] = norm_email(acao["emailComunidade"])
    elif t == "mover":
        for m in s["membros"]:
            if norm_email(m["email"]) == norm_email(acao["aluno"]):
                m["grupos"].append(acao["grupo"])
    elif t == "cadastrar_oferta":
        s["ofertas"].append({"oferta": acao["oferta"], "preco": extra.get("preco") or "—",
                             "grupo": extra.get("grupo") or "Alunos", "meses": int(extra.get("meses") or 12)})
    return s


# ---------- Ficha do aluno ----------

def find_student(state: dict, q: str, cfg: dict | None = None) -> dict | None:
    q = (q or "").strip().lower()
    if not q:
        return None
    qphone = re.sub(r"\D", "", q)
    r = reconcile(state, cfg)
    alunos = _alunos_de(state, cfg)
    def casa(x: dict) -> bool:
        usuario = x["email"].split("@")[0]
        nome = (x["venda"].get("nome") or "").lower()
        return (x["email"] == q or x["email_com"] == q or usuario == q
                or re.split(r"[._]", usuario)[0] == q            # "gabi" casa com "gabi.costa"
                or (nome and (nome.split()[0] == q or q in nome))
                or (len(qphone) >= 8 and norm_phone(x["venda"].get("telefone")).endswith(qphone)))

    a = next((x for x in alunos if casa(x)), None)
    membro = a["membro"] if a else next((m for m in state["membros"] if norm_email(m["email"]) == q), None)
    if not a and not membro:
        return None
    email = a["email"] if a else norm_email(membro["email"])
    pend = [x for x in r["acoes"] if email in (norm_email(x.get("aluno")), norm_email(x.get("emailComunidade")))
            or (a and email in [norm_email(e) for e in x.get("alunos", [])])]
    fila = next((f for f in state["fila"] if norm_email(f["email"]) == email), None)
    tipos = {p["tipo"] for p in pend}
    if tipos & {"liberar_bloqueado", "cadastrar_oferta"}:
        situacao = "sem_acesso_oferta"
    elif "liberar" in tipos:
        situacao = "sem_acesso"
    elif "vincular_email" in tipos:
        situacao = "email_diferente"
    elif "remover" in tipos:
        situacao = "reembolsado" if a and a["venda"]["status"] == "reembolsada" else "vencido"
    elif "revisar" in tipos:
        situacao = "sem_venda"
    else:
        situacao = "ok"
    return {"email": email, "venda": a["venda"] if a else None, "oferta": a["oferta"] if a else None,
            "vence": a["vence"] if a else "", "membro": membro, "fila": fila, "pendencias": pend, "situacao": situacao}


def _alunos_de(state: dict, cfg: dict | None) -> list[dict]:
    """Reaproveita a mesma lógica de reconcile, devolvendo a lista de alunos."""
    c = {**DEFAULTS, **(cfg or {})}
    oferta_por_chave = {offer_key(o["oferta"]): o for o in state["ofertas"]}
    membro_por_email = {norm_email(m["email"]): m for m in state["membros"]}
    vinculos = state.get("vinculos", {})
    out = []
    for v in state["vendas"]:
        email = norm_email(v["email"])
        oferta = oferta_por_chave.get(offer_key(v["oferta"]))
        vence = add_months(v["data"], oferta["meses"]) if oferta else ""
        ec = vinculos.get(email, email)
        out.append({"venda": v, "email": email, "oferta": oferta, "vence": vence, "membro": membro_por_email.get(ec), "email_com": ec})
    return out


# ---------- Respostas e nível ----------

def template_reply(ficha: dict, pergunta: str) -> str:
    nome = ficha["venda"]["nome"].split(" ")[0] if ficha.get("venda") and ficha["venda"].get("nome") else ""
    oi = f"Oi{', ' + nome if nome else ''}! "
    p = (pergunta or "").lower()
    if re.search(r"nível|nivel|avalia", p):
        nv = ficha["membro"]["nivel"] if ficha.get("membro") else "Básico"
        f = ficha.get("fila")
        if f and f["status"] == "aguardando":
            return oi + f"Hoje você está no nível {nv}. Seu pedido de avaliação de {fmt(f['pediu'])} está na fila. Enquanto isso, você pode fazer o teste rápido de nível pelo link da comunidade e já mudar de turma."
        return oi + f"Hoje você está no nível {nv}. Se sentir que as aulas estão fáceis ou difíceis, faça o teste rápido de nível pelo link da comunidade."
    s = ficha["situacao"]
    if s in ("sem_acesso_oferta", "sem_acesso"):
        return oi + f"Encontrei sua compra {ficha['venda']['id']} e ela está aprovada. Encaminhei seu caso para a equipe de acesso; você recebe o link do grupo por e-mail assim que for liberado. Desculpe a demora!"
    if s == "email_diferente":
        alvo = next(x for x in ficha["pendencias"] if x["tipo"] == "vincular_email")["emailComunidade"]
        return oi + f"Sua compra {ficha['venda']['id']} está aprovada. Vi que você entrou na comunidade com outro e-mail. Pode me confirmar se {alvo} é seu? Assim eu uno as duas contas."
    if s == "reembolsado":
        return oi + f"Vi aqui que a compra {ficha['venda']['id']} foi reembolsada, por isso o acesso à comunidade foi encerrado. Se quiser voltar, posso te enviar as condições atuais."
    if s == "vencido":
        return oi + f"Seu programa começou em {fmt(ficha['venda']['data'])} e o período de 12 meses terminou em {fmt(ficha['vence'])}. Posso te mandar as opções de renovação?"
    if s == "sem_venda":
        return oi + "Não encontrei uma compra no seu e-mail. Pode me enviar o comprovante ou o e-mail usado no pagamento? Assim eu verifico rapidinho."
    grupos = ", ".join(ficha["membro"]["grupos"]) if ficha.get("membro") else "Alunos"
    nivel = ficha["membro"]["nivel"] if ficha.get("membro") else "Básico"
    return oi + f"Está tudo certo com o seu acesso: você está no grupo {grupos}, nível {nivel}. Em que mais posso ajudar?"


def heuristic_level(texto: str) -> dict:
    t = (texto or "").lower()
    if not t:
        return {"nivel": "Básico", "confianca": 0.3, "motivo": "Sem autoavaliação."}
    if re.search(r"morei|fluente|trabalho em ingl|reuni|apresent", t):
        return {"nivel": "Intermediário", "confianca": 0.6, "motivo": "Usa ou já usou o inglês no dia a dia."}
    if re.search(r"sem legenda|entendo|leio|e-?mail|trabalho", t):
        return {"nivel": "Intermediário", "confianca": 0.5, "motivo": "Boa compreensão ou uso escrito; a fala precisa ser confirmada."}
    if re.search(r"b[aá]sico|vergonha|come[cç]ando|zero", t):
        return {"nivel": "Básico", "confianca": 0.6, "motivo": "Descreve nível inicial."}
    return {"nivel": "Básico", "confianca": 0.3, "motivo": "Não foi possível concluir pela descrição."}


def stamp() -> str:
    return datetime.now(timezone(timedelta(hours=-3))).strftime("%H:%M")


# ---------- Juiz da resposta (checagem determinística; o juiz LLM entraria aqui com o mesmo retorno) ----------

_CLAIM = re.compile(r"j[aá] (liberei|removi|cancelei|reembolsei|pedi|ativei|mudei)", re.I)


def judge_reply(ficha: dict, texto: str) -> dict:
    """Confere a resposta contra a ficha: datas, IDs de venda e ações que o texto diz ter feito.
    Devolve {"ok", "problemas"}. Reprovada = não envia; vai para a atendente com o motivo."""
    problemas = []
    venda = ficha.get("venda") or {}
    permitidas = {fmt(venda["data"])} if venda.get("data") else set()
    if ficha.get("vence"):
        permitidas.add(fmt(ficha["vence"]))
    for d in re.findall(r"\d{2}/\d{2}/\d{4}", texto):
        if d not in permitidas:
            problemas.append(f"data {d} não está na ficha")
    for vid in re.findall(r"\bV\d{3}\b", texto):
        if vid != venda.get("id"):
            problemas.append(f"compra {vid} não é a deste aluno")
    if _CLAIM.search(texto):
        problemas.append("texto diz que uma ação foi feita, mas o chat não executa ações")
    return {"ok": not problemas, "problemas": problemas}
