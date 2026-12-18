"""API do conciliador de acesso. O servidor recalcula tudo pela regra antes de agir."""

from __future__ import annotations

import os
import threading
from contextlib import asynccontextmanager
from functools import lru_cache
from pathlib import Path
from typing import Any, Literal

from fastapi import Body, FastAPI, HTTPException, Query
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from app import avaliacao, db, llm, rules

FRONT = Path(__file__).resolve().parent.parent / "front" / "index.html"


@asynccontextmanager
async def ciclo_de_vida(_: FastAPI):
    db.init()
    # carrega o modelo local em segundo plano: a primeira pergunta não paga o carregamento
    threading.Thread(target=llm.aquecer, daemon=True).start()
    # métricas offline (leave-one-out leva ~9 s): calcula antes de alguém abrir a tela
    if os.environ.get("CONCILIADOR_PRECALCULAR", "1") != "0":  # os testes desligam
        threading.Thread(target=_metricas_offline, daemon=True).start()
    yield


app = FastAPI(
    title="Conciliador de acesso",
    version="0.2.0",
    description="Protótipo: vendas x planilha de ofertas x comunidade. O LLM lê, a regra decide.",
    lifespan=ciclo_de_vida,
)


# ---------------------------------------------------------------------------
# Modelos de entrada
# ---------------------------------------------------------------------------

class AplicarEntrada(BaseModel):
    id: str = Field(examples=["liberar_bloqueado:V005"])


class FichaResposta(BaseModel):
    email: str
    mensagem: str = Field(min_length=1, max_length=2000)


class JuizEntrada(BaseModel):
    email: str
    texto: str = Field(min_length=1, max_length=4000)


class ClassificarEntrada(BaseModel):
    texto: str = Field(min_length=1, max_length=2000)
    modo: Literal["auto", "palavras", "classico", "llm"] = "auto"


class NivelEntrada(BaseModel):
    texto: str = Field(examples=["Entendo séries sem legenda, travo para falar"], max_length=1000)
    modo: Literal["regra", "llm"] = "llm"


# ---------------------------------------------------------------------------
# Painel e ações
# ---------------------------------------------------------------------------

def _estado() -> tuple[dict, list[dict]]:
    d = db.load()
    return d, rules.conciliar(d["ofertas"], d["vendas"], d["membros"], db.data_referencia())


@app.get("/api/painel")
def painel() -> dict:
    _, acoes = _estado()
    return {"hoje": db.data_referencia(), "acoes": acoes, "resumo": rules.resumo(acoes), "llm": llm.estado()}


def _recusar(acao_id: str, status: int, motivo: str) -> None:
    db.registrar(acao_id.split(":", 1)[0], acao_id, "recusada", {"status": status, "motivo": motivo})
    raise HTTPException(status_code=status, detail=motivo)


@app.post("/api/acoes/aplicar")
def aplicar_acao(entrada: AplicarEntrada) -> dict:
    acao_id = entrada.id.strip()
    tipo, _, chave = acao_id.partition(":")
    if tipo in rules.TIPOS_SO_LEITURA:
        _recusar(acao_id, 403, f"Ações do tipo '{tipo}' são só para leitura: uma pessoa decide fora do sistema.")

    d, acoes = _estado()
    por_id = {a["id"]: a for a in acoes}

    if tipo == "liberar_bloqueado":
        venda = next((v for v in d["vendas"] if v["id_venda"] == chave), None)
        if venda is None:
            _recusar(acao_id, 409, "Venda não encontrada.")
        if rules.chave_oferta(venda["oferta"]) not in {rules.chave_oferta(o["codigo"]) for o in d["ofertas"]}:
            _recusar(acao_id, 409, f"Cadastre a oferta \"{venda['oferta']}\" antes de liberar este aluno.")
        acao = por_id.get(f"liberar:{chave}") or por_id.get(f"vincular_email:{chave}")
        if acao is None:
            _recusar(acao_id, 409, "A regra não confirma mais esta liberação.")
    else:
        acao = por_id.get(acao_id)
        if acao is None:
            _recusar(acao_id, 409, "Ação não confirmada pela regra (já aplicada, inexistente ou dados mudaram).")

    ev, hoje = acao["evidencia"], db.data_referencia()
    if acao["tipo"] == "cadastrar_oferta":
        # grupo e duração padrão da escola; preço fica para a equipe confirmar
        db.cadastrar_oferta(chave, None, "Alunos", 12)
    elif acao["tipo"] == "liberar":
        venda = next(v for v in d["vendas"] if v["id_venda"] == ev["id_venda"])
        if ev.get("membro"):
            db.adicionar_grupo(ev["membro"], ev["grupo"])
        else:
            db.adicionar_membro(venda["email"], venda.get("nome"), hoje, ev.get("grupo") or "Alunos")
    elif acao["tipo"] == "remover":
        db.remover_membro(ev["membro"])
    elif acao["tipo"] == "vincular_email":
        db.vincular_email(ev["membro"], ev["email"])

    db.registrar(acao["tipo"], acao_id, "aplicada", {"motivo": acao["motivo"], "evidencia": ev})
    return {"ok": True, "aplicada": acao, "origem": "regra", "painel": painel()}


# ---------------------------------------------------------------------------
# Avisos das plataformas
# ---------------------------------------------------------------------------

def _gravar_evento(evento: dict, via: str, origem: str) -> dict:
    d = db.load()
    vendas, resultado = rules.aplicar_evento(d["vendas"], evento, db.data_referencia())
    db.salvar_vendas([v for v in vendas if v["id_venda"] == evento["id_venda"]])
    db.registrar("webhook", evento["id_venda"], resultado, {"via": via, "origem": origem, "status": evento["status"]})
    return {"resultado": resultado, "evento": evento, "via": via, "origem": origem}


@app.post("/api/webhooks")
def receber_aviso(payload: Any = Body(...), plataforma: str = Query("C", pattern="^[ABC]$")) -> dict:
    r = rules.parse_aviso(payload)
    if r["evento"]:
        return _gravar_evento(r["evento"], r["via"], "regra")
    if r["via"]:  # formato conhecido, mas com dado inválido
        db.registrar("webhook", None, "recusado", {"via": r["via"], "erros": r["erros"]})
        raise HTTPException(422, {"motivo": "Aviso em formato conhecido com dados inválidos.", "erros": r["erros"]})

    if not llm.disponivel():
        db.registrar("webhook", None, "recusado", {"motivo": "formato desconhecido, modelo indisponível"})
        raise HTTPException(422, {
            "motivo": "Formato desconhecido e modelo indisponível. Confira a sugestão do plano B.",
            "sugestao_plano_b": rules.mapear_por_padroes(payload, plataforma),
        })
    try:
        bruto, meta = llm.traduzir_aviso(payload)
    except llm.LLMIndisponivel as exc:
        raise HTTPException(422, {"motivo": f"Modelo falhou: {exc}",
                                  "sugestao_plano_b": rules.mapear_por_padroes(payload, plataforma)}) from exc
    evento, erros = rules.validar_evento({**bruto, "plataforma": plataforma})
    if evento:
        erros = rules.conferir_com_original(evento.model_dump(), payload)
    if erros:
        db.registrar("webhook", bruto.get("id_venda"), "recusado", {"origem": "modelo", "erros": erros})
        raise HTTPException(422, {"motivo": "A regra recusou a tradução do modelo.", "erros": erros,
                                  "proposta_do_modelo": bruto, "meta": meta})
    saida = _gravar_evento(evento.model_dump(), plataforma, "modelo")
    return {**saida, "meta": meta, "proposta_do_modelo": bruto}


@app.post("/api/avisos/mapear")
def mapear_aviso(payload: Any = Body(...), plataforma: str = Query("C", pattern="^[ABC]$")) -> dict:
    """Plano B por padrões. Não grava nada."""
    conhecido = rules.parse_aviso(payload)
    if conhecido["via"]:
        return {**conhecido, "origem": "regra", "mapa_campos": None}
    return rules.mapear_por_padroes(payload, plataforma)


# ---------------------------------------------------------------------------
# Ficha do aluno, resposta e juiz
# ---------------------------------------------------------------------------

def _ficha(email: str) -> dict:
    d, acoes = _estado()
    email = rules.normalizar_email(email) or ""
    ficha = rules.montar_ficha(email, d["vendas"], d["membros"], acoes, db.data_referencia())
    if not ficha["vendas"] and not ficha["membro"]:
        raise HTTPException(404, "Aluno não encontrado.")
    return ficha


def _acoes_feitas(ficha: dict) -> list[str]:
    chaves = {ficha["email"]} | {v["id_venda"] for v in ficha["vendas"]}
    if ficha["membro"]:
        chaves.add(ficha["membro"]["email"])
    return db.acoes_feitas_para(chaves)


@app.get("/api/alunos")
def buscar_alunos(q: str = Query(..., min_length=2)) -> dict:
    d, acoes = _estado()
    emails = rules.buscar_emails(q, d["vendas"], d["membros"])
    hoje = db.data_referencia()
    return {"q": q, "resultados": [rules.montar_ficha(e, d["vendas"], d["membros"], acoes, hoje) for e in emails]}


@app.post("/api/ficha/resposta")
def sugerir_resposta(entrada: FichaResposta) -> dict:
    ficha = _ficha(entrada.email)
    cls = avaliacao.classificar_mensagem(entrada.mensagem, "auto")
    base = {"classificacao": cls, "aprovacao_humana": True, "contexto_enviado": rules.contexto_minimo(ficha)}
    if cls["termo_risco"] or cls["categoria"] == "financeiro":
        return {**base, "resposta": None, "origem": "regra",
                "encaminhar": "pessoa", "motivo": "Assunto financeiro ou de risco: uma pessoa responde."}

    feitas = _acoes_feitas(ficha)
    juiz_modelo = None
    if llm.disponivel():
        try:
            texto, meta = llm.redigir(rules.contexto_minimo(ficha), entrada.mensagem)
            j = rules.juiz(texto, ficha, feitas)
            if j["aprovado"]:
                return {**base, "resposta": texto, "origem": "modelo", "juiz": j, "meta": meta}
            juiz_modelo = {"rascunho": texto, "juiz": j, "meta": meta}
        except llm.LLMIndisponivel as exc:
            juiz_modelo = {"erro": str(exc)}

    texto = rules.resposta_padrao(ficha, cls["categoria"])
    return {**base, "resposta": texto, "origem": "plano_b", "juiz": rules.juiz(texto, ficha, feitas),
            "rascunho_recusado": juiz_modelo}


@app.post("/api/juiz")
def julgar(entrada: JuizEntrada) -> dict:
    ficha = _ficha(entrada.email)
    return rules.juiz(entrada.texto, ficha, _acoes_feitas(ficha))


# ---------------------------------------------------------------------------
# Suporte
# ---------------------------------------------------------------------------

@app.post("/api/suporte/classificar")
def classificar(entrada: ClassificarEntrada) -> dict:
    try:
        return avaliacao.classificar_mensagem(entrada.texto, entrada.modo)
    except llm.LLMIndisponivel as exc:
        raise HTTPException(503, f"Modelo indisponível: {exc}") from exc


@app.get("/api/suporte/caixa")
def caixa(modo: Literal["auto", "palavras", "classico", "nenhum"] = "auto") -> dict:
    """modo=nenhum devolve só as mensagens (a interface classifica uma a uma, ao vivo)."""
    if modo == "nenhum":
        return {"modo": modo, "itens": db.caixa()}
    itens = [{**m, "classificacao": avaliacao.classificar_mensagem(m["texto"], modo)} for m in db.caixa()]
    return {"modo": modo, "itens": itens}


# ---------------------------------------------------------------------------
# Nível
# ---------------------------------------------------------------------------

def _sugerir_nivel(texto: str, modo: str) -> dict:
    try:
        regra = rules.sugerir_nivel_regra(texto)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    if modo == "regra":
        return regra
    if not llm.disponivel():
        return {**regra, "origem": "plano_b", "aviso": "Modelo indisponível: usando a regra."}
    try:
        sug, meta = llm.sugerir_nivel(texto)
    except llm.LLMIndisponivel as exc:
        return {**regra, "origem": "plano_b", "aviso": f"Modelo falhou ({exc}); usando a regra."}
    distancia = abs(rules.NIVEIS.index(sug["nivel"]) - rules.NIVEIS.index(regra["nivel"]))
    if distancia > 1:
        return {**regra, "origem": "plano_b", "proposta_do_modelo": sug, "meta": meta,
                "aviso": f"Modelo sugeriu {sug['nivel']}, longe demais da regra ({regra['nivel']}): mantida a regra."}
    return {**sug, "origem": "modelo", "revisao": regra["revisao"], "nivel_pela_regra": regra["nivel"], "meta": meta}


@app.post("/api/niveis/sugerir")
def sugerir_nivel(entrada: NivelEntrada) -> dict:
    return _sugerir_nivel(entrada.texto, entrada.modo)


@app.get("/api/niveis/fila")
def fila_nivel() -> dict:
    """Anexo D com a sugestão da regra (instantânea). O modelo é chamado item a item pela interface."""
    d = db.load()
    nivel_atual = {m["email"]: m.get("nivel") for m in d["membros"]}
    itens = []
    for f in db.fila_nivel():
        sug = rules.sugerir_nivel_regra(f["autoavaliacao"]) if f["autoavaliacao"] else None
        itens.append({**f, "nivel_atual": nivel_atual.get(f["email"]), "sugestao_regra": sug})
    return {"itens": itens}


# ---------------------------------------------------------------------------
# IA local: status e atividade
# ---------------------------------------------------------------------------

@app.get("/api/llm/status")
def llm_status() -> dict:
    return llm.status_detalhado()


@app.get("/api/llm/atividade")
def llm_atividade() -> dict:
    return {"chamadas": list(llm.ATIVIDADE)}


# ---------------------------------------------------------------------------
# Métricas, frentes de IA, auditoria
# ---------------------------------------------------------------------------

@lru_cache(maxsize=1)
def _metricas_offline() -> dict:
    return {"palavras": avaliacao.avaliar("palavras"), "classico": avaliacao.avaliar("classico")}


@app.get("/api/metricas")
def metricas() -> dict:
    m = _metricas_offline()
    return {
        "aviso": "Conjunto de 30 mensagens INVENTADAS, rotuladas por uma pessoa. Números servem para testar o fluxo, não para prometer resultado.",
        "metas": avaliacao.METAS,
        "abordagens": {
            "palavras": {**m["palavras"], "falhas_meta": avaliacao.checar_metas(m["palavras"])},
            "classico": {**m["classico"], "falhas_meta": avaliacao.checar_metas(m["classico"])},
            **avaliacao.resultados_llm_salvos(),
        },
    }


@app.get("/api/frentes")
def frentes() -> dict:
    ativo = llm.disponivel()
    return {"llm": llm.estado(), "frentes": [
        {"chave": "risco", "nome": "Filtro de risco", "estado": "Implementado em código", "origem": "regra",
         "detalhe": "Reembolso, cancelamento da compra, cobrança, estorno, processo e chargeback vão para uma pessoa antes de qualquer modelo."},
        {"chave": "classificar", "nome": "Triagem do suporte", "estado": "Modelo, com plano B por palavras-chave",
         "origem": "modelo" if ativo else "plano_b",
         "detalhe": "6 categorias com confiança. Agente só com confiança ≥ 70% e fora do financeiro."},
        {"chave": "traduzir", "nome": "Aviso em formato novo", "estado": "Modelo, validado pela regra",
         "origem": "modelo" if ativo else "plano_b",
         "detalhe": "A plataforma C não tem formato conhecido: o modelo traduz e a regra confere cada valor no aviso original."},
        {"chave": "nivel", "nome": "Nível pela autoavaliação", "estado": "Modelo lê o texto; regra confere",
         "origem": "modelo" if ativo else "plano_b",
         "detalhe": "60% nunca foram avaliados. O modelo sugere Básico/Intermediário/Avançado; se divergir 2 níveis da regra, vale a regra; professor confirma."},
        {"chave": "redigir", "nome": "Rascunho de resposta + juiz", "estado": "Modelo redige; juiz por regra",
         "origem": "modelo" if ativo else "plano_b",
         "detalhe": "Só os campos necessários vão ao modelo. O juiz reprova data inventada, compra de outro aluno e \"já liberei\" sem registro."},
        {"chave": "chatbot", "nome": "Atendente automático", "estado": "Apenas ideia", "origem": None,
         "detalhe": "Ferramentas buscar_ficha, status_acesso e liberar_acesso, passando pelas mesmas regras e pela aprovação humana."},
    ]}


@app.get("/api/auditoria")
def ver_auditoria(limite: int = Query(100, ge=1, le=1000)) -> dict:
    return {"registros": db.auditoria(limite)}


@app.post("/api/reset")
def resetar() -> dict:
    db.reset()
    return {"ok": True, "painel": painel()}


# ---------------------------------------------------------------------------
# Interface
# ---------------------------------------------------------------------------

@app.get("/", include_in_schema=False)
def index() -> FileResponse:
    # no-cache: o navegador sempre confere a versão; sem isso, a tela antiga continuava aberta depois de uma correção
    return FileResponse(FRONT, headers={"Cache-Control": "no-cache"})
