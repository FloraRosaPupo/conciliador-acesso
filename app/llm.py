"""Chamadas opcionais ao LLM. Toda resposta é validada; se algo falhar, devolve None
e quem chama usa a regra. Sem ANTHROPIC_API_KEY, o sistema roda só com regras.
"""
from __future__ import annotations

import json
import os
import re
from typing import Any

import httpx

MODEL_FAST = "claude-haiku-5-5"
CATEGORIAS = ["acesso", "aula", "nivel", "financeiro", "conteudo", "outros"]
# Termos de risco nunca passam pelo LLM: vão direto para humano.
RISCO = re.compile(r"reembols|estorn|cancel|cobran|procon|processo|chargeback", re.I)


def available() -> bool:
    return bool(os.environ.get("ANTHROPIC_API_KEY"))


def _ask_json(prompt: str) -> dict | None:
    key = os.environ.get("ANTHROPIC_API_KEY")
    if not key:
        return None
    try:
        r = httpx.post(
            "https://api.anthropic.com/v1/messages",
            headers={"x-api-key": key, "anthropic-version": "2023-06-01", "content-type": "application/json"},
            json={"model": MODEL_FAST, "max_tokens": 400, "messages": [{"role": "user", "content": prompt}]},
            timeout=15,
        )
        r.raise_for_status()
        text = "".join(b.get("text", "") for b in r.json().get("content", []))
        m = re.search(r"\{.*\}", text, re.S)
        return json.loads(m.group(0)) if m else None
    except (httpx.HTTPError, ValueError, KeyError):
        return None


def classify_message(mensagem: str) -> dict | None:
    """Devolve {"categoria", "confianca", "motivo"} ou None. Categoria fora da lista é descartada."""
    v = _ask_json(
        "Classifique a mensagem de um aluno de escola de inglês online em UMA categoria: "
        + ", ".join(CATEGORIAS)
        + ". acesso: pagou e não consegue entrar. aula: link, horário, cancelamento. "
        "nivel: dúvida sobre o próprio nível. financeiro: boleto, parcela, reembolso. "
        "conteudo: dúvida sobre o método ou material. outros: o resto.\n"
        f"Mensagem: {json.dumps(mensagem, ensure_ascii=False)}\n"
        'Responda só com JSON: {"categoria": string, "confianca": número de 0 a 1, "motivo": frase curta}'
    )
    if not v or v.get("categoria") not in CATEGORIAS:
        return None
    try:
        conf = float(v.get("confianca", 0))
    except (TypeError, ValueError):
        return None
    if not 0 <= conf <= 1:
        return None
    return {"categoria": v["categoria"], "confianca": conf, "motivo": str(v.get("motivo", ""))[:160]}


def translate_webhook(raw: Any) -> dict | None:
    """Traduz aviso de formato desconhecido para o formato B (o que as regras já validam).
    Devolve None se a resposta não tiver a forma esperada. Campos faltando ficam vazios
    e a validação das regras manda o caso para revisão humana."""
    v = _ask_json(
        "Converta este aviso de pagamento para o formato abaixo. Não invente valores: use \"\" quando faltar.\n"
        'Formato: {"id_venda": string, "tipo": "aprovada" | "reembolsada" | "", "data_evento": "AAAA-MM-DD", '
        '"cliente": {"email": string, "nome": string, "telefone": string}, "oferta": string}\n'
        f"Aviso: {json.dumps(raw, ensure_ascii=False)}\nResponda só com o JSON."
    )
    if not v or not isinstance(v, dict) or not isinstance(v.get("cliente", {}), dict):
        return None
    cli = v.get("cliente") or {}
    return {
        "id_venda": str(v.get("id_venda", "") or ""),
        "tipo": str(v.get("tipo", "") or ""),
        "data_evento": str(v.get("data_evento", "") or ""),
        "cliente": {k: str(cli.get(k, "") or "") for k in ("email", "nome", "telefone")},
        "oferta": str(v.get("oferta", "") or ""),
    }
