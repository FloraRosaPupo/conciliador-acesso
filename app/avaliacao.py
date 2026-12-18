"""Pipeline de classificação do suporte e métricas sobre o conjunto rotulado.

A API (/api/suporte/classificar) e o avaliador usam a mesma função `classificar_mensagem`,
então o número medido é o do caminho que roda de verdade.
"""

from __future__ import annotations

import json
import math
import time
from pathlib import Path
from typing import Literal

from app import llm
from app.rules import CATEGORIAS, destino, filtro_risco, sem_acento

RAIZ = Path(__file__).resolve().parent.parent
CONJUNTO = RAIZ / "data" / "mensagens_rotuladas.json"
RESULTADO_LLM = RAIZ / "docs" / "entrega" / "avaliacao_llm.json"

Modo = Literal["auto", "palavras", "classico", "llm"]

# Metas do gate de CI (hipóteses iniciais, não números de produção)
METAS = {"acuracia_min": 0.85, "recall_financeiro_pessoa_min": 1.0, "erros_no_agente_max": 0}


def carregar_conjunto() -> list[dict]:
    return json.loads(CONJUNTO.read_text(encoding="utf-8"))["mensagens"]


# ---------------------------------------------------------------------------
# Classificador clássico: TF-IDF + regressão logística
# ---------------------------------------------------------------------------

def _novo_classico():
    from sklearn.feature_extraction.text import TfidfVectorizer
    from sklearn.linear_model import LogisticRegression
    from sklearn.pipeline import make_pipeline

    return make_pipeline(
        TfidfVectorizer(preprocessor=sem_acento, analyzer="char_wb", ngram_range=(3, 5)),
        LogisticRegression(max_iter=2000),
    )


_classico_cache: dict = {}


def _classico_treinado():
    """Treinado em todo o conjunto (usado pela API). Na avaliação, usa-se leave-one-out."""
    if "modelo" not in _classico_cache:
        dados = carregar_conjunto()
        m = _novo_classico()
        m.fit([d["texto"] for d in dados], [d["categoria"] for d in dados])
        _classico_cache["modelo"] = m
    return _classico_cache["modelo"]


def _prever_classico(modelo, texto: str) -> dict:
    probs = modelo.predict_proba([texto])[0]
    i = probs.argmax()
    return {"categoria": str(modelo.classes_[i]),"confianca": round(float(probs[i]), 3),
            "justificativa": "TF-IDF de caracteres + regressão logística."}


# ---------------------------------------------------------------------------
# Pipeline
# ---------------------------------------------------------------------------

def classificar_mensagem(texto: str, modo: Modo = "auto", _classico=None) -> dict:
    """1) filtro de risco por regra  2) classificador  3) destino por regra."""
    inicio = time.perf_counter()
    termo = filtro_risco(texto)
    meta: dict = {}
    if termo:
        r = {"categoria": "financeiro", "confianca": 1.0,
             "justificativa": f"Termo de risco \"{termo}\": vai para uma pessoa antes de qualquer modelo."}
        origem = "regra"
    elif modo == "palavras":
        r, origem = llm.classificar_palavras(texto), "plano_b"
    elif modo == "classico":
        r, origem = _prever_classico(_classico or _classico_treinado(), texto), "classico"
    else:  # auto ou llm
        try:
            r, meta = llm.classificar(texto)
            origem = "modelo"
        except llm.LLMIndisponivel as exc:
            if modo == "llm":
                raise
            r, origem = llm.classificar_palavras(texto), "plano_b"
            meta = {"motivo_plano_b": str(exc)}
    return {
        **r,
        "destino": destino(r["categoria"], r["confianca"], termo),
        "origem": origem,
        "termo_risco": termo,
        "latencia_ms": meta.get("latencia_ms", round((time.perf_counter() - inicio) * 1000, 2)),
        "meta": meta,
    }


# ---------------------------------------------------------------------------
# Métricas
# ---------------------------------------------------------------------------

Z_95 = 1.96


def intervalo_wilson(acertos: int, n: int, z: float = Z_95) -> tuple[float, float]:
    """Intervalo de confiança de 95% para uma proporção (Wilson: não sai de 0 a 1 e funciona com n pequeno)."""
    if n == 0:
        return (0.0, 1.0)
    p = acertos / n
    centro = (p + z * z / (2 * n)) / (1 + z * z / n)
    meia = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / (1 + z * z / n)
    return (round(max(0.0, centro - meia), 3), round(min(1.0, centro + meia), 3))


def amostra_para_margem(p: float, margem: float, z: float = Z_95) -> int:
    """Quantas mensagens rotuladas seriam precisas para medir a proporção p com ± margem (95%)."""
    return math.ceil(z * z * p * (1 - p) / (margem * margem))


def com_intervalo(res: dict) -> dict:
    """Acrescenta o IC 95% da acurácia. Recalculado a partir de n e acurácia: vale também para medições salvas."""
    n = res.get("n") or 0
    return {**res, "acuracia_ic95": list(intervalo_wilson(round(res["acuracia"] * n), n))}

def metricas(rotulos: list[str], saidas: list[dict]) -> dict:
    n = len(rotulos)
    previstos = [s["categoria"] for s in saidas]
    acertos = sum(r == p for r, p in zip(rotulos, previstos, strict=False))
    matriz = {r: {p: 0 for p in CATEGORIAS} for r in CATEGORIAS}
    for r, p in zip(rotulos, previstos, strict=False):
        matriz[r][p] += 1

    por_categoria = {}
    for c in CATEGORIAS:
        vp = matriz[c][c]
        prev_c = sum(matriz[r][c] for r in CATEGORIAS)
        real_c = sum(matriz[c].values())
        precisao = vp / prev_c if prev_c else 0.0
        recall = vp / real_c if real_c else 0.0
        f1 = 2 * precisao * recall / (precisao + recall) if precisao + recall else 0.0
        por_categoria[c] = {"precisao": round(precisao, 3), "recall": round(recall, 3),
                            "f1": round(f1, 3), "suporte": real_c}

    fin = [s for r, s in zip(rotulos, saidas, strict=False) if r == "financeiro"]
    no_agente = [(r, s) for r, s in zip(rotulos, saidas, strict=False) if s["destino"] == "agente"]
    latencias = [s["latencia_ms"] for s in saidas if s.get("latencia_ms") is not None]
    return {
        "n": n,
        "acuracia": round(acertos / n, 3) if n else 0.0,
        "por_categoria": por_categoria,
        "matriz": matriz,
        "recall_financeiro_pessoa": round(sum(s["destino"] == "pessoa" for s in fin) / len(fin), 3) if fin else 1.0,
        "erros_no_agente": sum(r != s["categoria"] for r, s in no_agente),
        "taxa_automacao": round(len(no_agente) / n, 3) if n else 0.0,
        "latencia_media_ms": round(sum(latencias) / len(latencias), 2) if latencias else None,
    }


def avaliar(modo: Modo, conjunto: list[dict] | None = None) -> dict:
    conjunto = conjunto or carregar_conjunto()
    rotulos = [d["categoria"] for d in conjunto]
    saidas = []
    if modo == "classico":
        # leave-one-out: cada mensagem é prevista por um modelo que não a viu
        for i, d in enumerate(conjunto):
            treino = [x for j, x in enumerate(conjunto) if j != i]
            m = _novo_classico()
            m.fit([x["texto"] for x in treino], [x["categoria"] for x in treino])
            saidas.append(classificar_mensagem(d["texto"], "classico", _classico=m))
    else:
        # modo llm mede o caminho real: se o modelo falhar numa mensagem, ela cai no plano B (e é contada)
        execucao = "auto" if modo == "llm" else modo
        saidas = [classificar_mensagem(d["texto"], execucao) for d in conjunto]
    res = com_intervalo(metricas(rotulos, saidas))
    res["modo"] = modo
    res["origens"] = {o: sum(s["origem"] == o for s in saidas) for o in ("regra", "modelo", "plano_b", "classico")}
    if modo == "llm":
        res["quedas_plano_b"] = [
            {"id": d["id"], "motivo": s["meta"].get("motivo_plano_b")}
            for d, s in zip(conjunto, saidas, strict=True) if s["origem"] == "plano_b"
        ]
    res["erros"] = [
        {"id": d["id"], "texto": d["texto"], "esperado": d["categoria"], "previsto": s["categoria"],
         "confianca": s["confianca"], "destino": s["destino"], "origem": s["origem"]}
        for d, s in zip(conjunto, saidas, strict=False) if d["categoria"] != s["categoria"]
    ]
    tokens_e = [s["meta"].get("tokens_entrada") for s in saidas if s["meta"].get("tokens_entrada")]
    tokens_s = [s["meta"].get("tokens_saida") for s in saidas if s["meta"].get("tokens_saida")]
    if tokens_e:
        res["tokens_medios"] = {"entrada": round(sum(tokens_e) / len(tokens_e)),
                                "saida": round(sum(tokens_s) / len(tokens_s)) if tokens_s else None}
        res["modelo"] = next((s["meta"].get("modelo") for s in saidas if s["meta"].get("modelo")), None)
    return res


def checar_metas(res: dict) -> list[str]:
    falhas = []
    if res["acuracia"] < METAS["acuracia_min"]:
        falhas.append(f"acurácia {res['acuracia']:.0%} abaixo de {METAS['acuracia_min']:.0%}")
    if res["recall_financeiro_pessoa"] < METAS["recall_financeiro_pessoa_min"]:
        falhas.append(f"financeiro para pessoa {res['recall_financeiro_pessoa']:.0%} (meta 100%)")
    if res["erros_no_agente"] > METAS["erros_no_agente_max"]:
        falhas.append(f"{res['erros_no_agente']} erro(s) chegariam ao agente (meta 0)")
    return falhas


def resultados_llm_salvos() -> dict[str, dict]:
    """Medições do modelo local feitas por scripts/avaliar.py --llm (uma por modelo)."""
    saida = {}
    for arquivo in sorted(RESULTADO_LLM.parent.glob("avaliacao_llm*.json")):
        r = com_intervalo(json.loads(arquivo.read_text(encoding="utf-8")))
        r["falhas_meta"] = checar_metas(r)  # recalculado: nunca confiar no que está gravado
        saida[f"llm:{r.get('modelo') or arquivo.stem}"] = r
    return saida
