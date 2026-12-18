"""API do conciliador. As regras ficam em rules.py; o LLM (llm.py) só classifica
texto livre e traduz formatos desconhecidos. A UI não decide nada sozinha.
"""
from __future__ import annotations

import pathlib
import sqlite3
from typing import Any

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from . import avaliacao, db, llm, rules

ROOT = pathlib.Path(__file__).resolve().parent.parent
FRONT = ROOT / "front"
CFG = {"hoje": "2026-12-03"}  # o resto vem dos DEFAULTS de rules.py (chaves snake_case)

app = FastAPI(title="Conciliador de acesso (protótipo)")


def _conn() -> sqlite3.Connection:
    conn = db.connect()
    db.init(conn, seed=True)
    return conn


def _state(conn: sqlite3.Connection) -> dict[str, Any]:
    return db.load_state(conn)


class Webhook(BaseModel):
    plataforma: str
    corpo: dict[str, Any]


class Aplicar(BaseModel):
    acao_id: str
    extra: dict[str, Any] = {}  # ex.: preço, grupo e meses ao cadastrar uma oferta


class Mensagem(BaseModel):
    texto: str


class Pergunta(BaseModel):
    ficha_id: str | None = None
    pergunta: str = ""


@app.get("/api/health")
def health() -> dict[str, Any]:
    return {"ok": True, "llm": llm.available()}


@app.get("/api/painel")
def painel() -> dict[str, Any]:
    conn = _conn()
    try:
        st = _state(conn)
        res = rules.reconcile(st, CFG)
        return {"hoje": CFG["hoje"], **res, "llm": llm.available()}
    finally:
        conn.close()


@app.post("/api/webhooks")
def webhook(body: Webhook) -> dict[str, Any]:
    conn = _conn()
    try:
        st = _state(conn)
        res = rules.parse_webhook(body.corpo)
        origem = "regra"
        if res["evento"] is None:
            # Formato desconhecido: o LLM traduz para o formato B; a regra valida depois.
            traduzido = llm.translate_webhook(body.corpo) if llm.available() else None
            if traduzido is None:
                raise HTTPException(422, "formato não reconhecido; sem LLM, vai para revisão humana")
            res = rules.parse_webhook(traduzido)
            origem = "llm_traduziu"
            if res["evento"] is None or res["erros"]:
                raise HTTPException(422, "tradução inválida; vai para revisão humana")
        if res["erros"]:
            raise HTTPException(422, f"aviso incompleto: {', '.join(res['erros'])}")
        evento = res["evento"]
        st["vendas"], efeito = rules.apply_event(st["vendas"], evento)
        db.save_vendas(conn, st["vendas"])
        db.audit(conn, rules.stamp(), "webhook", f"{evento['plataforma']}: {evento['id_venda']} ({efeito})", origem)
        conn.commit()
        return {"efeito": efeito, "evento": evento, "via": res["via"], "origem": origem}
    finally:
        conn.close()


@app.post("/api/acoes/aplicar")
def aplicar(body: Aplicar) -> dict[str, Any]:
    """O servidor recalcula as ações e só aplica a que as regras ainda confirmam."""
    conn = _conn()
    try:
        st = _state(conn)
        res = rules.reconcile(st, CFG)
        acao = next((a for a in res["acoes"] if a["id"] == body.acao_id), None)
        if acao is None:
            raise HTTPException(409, "ação não existe mais (já aplicada ou o cenário mudou)")
        tipo = acao["tipo"]
        if tipo in ("revisar", "risco"):
            raise HTTPException(403, "exige revisão humana; esta ação não é aplicada automaticamente")
        if tipo == "liberar_bloqueado":
            # Guardrail: só libera depois que a oferta estiver cadastrada (a ação cadastrar_oferta vem antes).
            raise HTTPException(409, "cadastre a oferta antes de liberar este aluno")
        novo = rules.apply_action(st, acao, body.extra)
        db.save_membros(conn, novo["membros"])
        db.save_ofertas(conn, novo["ofertas"])
        db.save_vinculos(conn, novo["vinculos"])
        db.audit(conn, rules.stamp(), acao["tipo"], acao.get("texto", ""), "humano_aprovou")
        conn.commit()
        return {"ok": True, "aplicada": acao}
    finally:
        conn.close()


@app.get("/api/alunos")
def alunos(q: str = "") -> dict[str, Any]:
    conn = _conn()
    try:
        st = _state(conn)
        ficha = rules.find_student(st, q, CFG) if q else None
        if ficha is None:
            raise HTTPException(404, "aluno não encontrado")
        return {"ficha": ficha}
    finally:
        conn.close()


@app.post("/api/suporte/classificar")
def classificar(body: Mensagem) -> dict[str, Any]:
    """Regra antes do LLM: termos de risco vão direto para humano."""
    if llm.RISCO.search(body.texto):
        return {"categoria": "financeiro", "confianca": 1.0, "destino": "humano", "origem": "regra_risco"}
    r = llm.classify_message(body.texto) if llm.available() else None
    if r is None:
        return {"categoria": "outros", "confianca": 0.0, "destino": "humano", "origem": "sem_llm"}
    destino = "humano" if r["categoria"] == "financeiro" or r["confianca"] < 0.7 else "agente"
    return {**r, "destino": destino, "origem": "llm"}


class Aviso(BaseModel):
    corpo: dict[str, Any]


class Resposta(BaseModel):
    email: str
    pergunta: str = ""


@app.post("/api/avisos/mapear")
def mapear(body: Aviso) -> dict[str, Any]:
    """Plano B sem IA: procura campos pelo conteúdo. Não grava nada; a pessoa confirma."""
    return {"mapeado": rules.heuristic_map(body.corpo), "origem": "plano_b_padroes"}


class Juiz(BaseModel):
    email: str
    texto: str


@app.post("/api/juiz")
def juiz(body: Juiz) -> dict[str, Any]:
    """Testa uma resposta qualquer contra a ficha do aluno (a atendente cola o texto)."""
    conn = _conn()
    try:
        ficha = rules.find_student(_state(conn), body.email, CFG)
        if ficha is None:
            raise HTTPException(404, "aluno não encontrado")
        return {"juiz": rules.judge_reply(ficha, body.texto), "compra": (ficha.get("venda") or {}).get("id")}
    finally:
        conn.close()


@app.post("/api/niveis/sugerir")
def niveis() -> dict[str, Any]:
    conn = _conn()
    try:
        st = _state(conn)
        itens = []
        for f in st["fila"]:
            s = rules.heuristic_level(f.get("auto", ""))
            itens.append({"email": f["email"], "autoavaliacao": f.get("auto", ""), "status": f.get("status", ""),
                          **s, "proximo": "mudar de turma" if s["confianca"] >= 0.7 else "professor avalia"})
        return {"itens": itens, "origem": "regra (plano B; o LLM entraria aqui)"}
    finally:
        conn.close()


@app.post("/api/ficha/resposta")
def resposta(body: Resposta) -> dict[str, Any]:
    conn = _conn()
    try:
        ficha = rules.find_student(_state(conn), body.email, CFG)
        if ficha is None:
            raise HTTPException(404, "aluno não encontrado")
        texto = rules.template_reply(ficha, body.pergunta)
        juiz = rules.judge_reply(ficha, texto)
        return {"texto": texto, "origem": "modelo fixo a partir da ficha", "juiz": juiz,
                "revisar_antes_de_enviar": True}
    finally:
        conn.close()


@app.post("/api/reset")
def reset() -> dict[str, Any]:
    """Volta ao cenário dos dados do enunciado (só para a demonstração)."""
    if db.DB_PATH.exists():
        db.DB_PATH.unlink()
    conn = _conn()
    conn.close()
    return {"ok": True}


@app.get("/api/suporte/caixa")
def caixa() -> dict[str, Any]:
    """Caixa de entrada de exemplo. Com LLM: classificação do modelo. Sem: plano B por palavras."""
    itens = []
    for texto in llm.CAIXA_EXEMPLO:
        if llm.RISCO.search(texto):
            r = {"categoria": "financeiro", "confianca": 1.0, "motivo": "termo de risco: vai para humano", "origem": "regra_risco"}
        else:
            r = (llm.classify_message(texto) if llm.available() else None) or llm.classify_fallback(texto)
            r.setdefault("origem", "llm")
        destino = "humano" if r["categoria"] == "financeiro" or r["confianca"] < 0.7 else "agente"
        itens.append({"mensagem": texto, **r, "destino": destino})
    return {"itens": itens, "llm": llm.available()}


@app.get("/api/metricas")
def metricas() -> dict[str, Any]:
    return avaliacao.avaliar()


@app.get("/api/auditoria")
def auditoria() -> dict[str, Any]:
    conn = _conn()
    try:
        rows = conn.execute("SELECT hora, acao, texto, origem FROM auditoria ORDER BY id DESC LIMIT 50").fetchall()
        return {"itens": [dict(r) for r in rows]}
    finally:
        conn.close()


if FRONT.exists():
    app.mount("/static", StaticFiles(directory=FRONT), name="static")

    @app.get("/")
    def index() -> FileResponse:
        return FileResponse(FRONT / "index.html")
