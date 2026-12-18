"""Incerteza da avaliação: com 30 mensagens, a acurácia vem sempre acompanhada do intervalo de confiança."""

import json

import pytest

from app import avaliacao


def test_intervalo_wilson_de_27_em_30():
    # 90% medidos em 30 mensagens: o acerto real pode estar entre ~74% e ~97%
    assert avaliacao.intervalo_wilson(27, 30) == (0.744, 0.965)


def test_intervalo_wilson_nao_sai_de_0_a_1():
    assert avaliacao.intervalo_wilson(30, 30)[1] == 1.0
    assert avaliacao.intervalo_wilson(0, 30)[0] == 0.0
    assert avaliacao.intervalo_wilson(0, 0) == (0.0, 1.0)


def test_intervalo_estreita_com_mais_mensagens():
    lo30, hi30 = avaliacao.intervalo_wilson(27, 30)
    lo300, hi300 = avaliacao.intervalo_wilson(270, 300)
    assert hi300 - lo300 < (hi30 - lo30) / 2


@pytest.mark.parametrize(("margem", "esperado"), [(0.05, 139), (0.03, 385)])
def test_amostra_necessaria_para_medir_90_por_cento(margem, esperado):
    assert avaliacao.amostra_para_margem(0.9, margem) == esperado


def test_toda_abordagem_da_api_traz_o_intervalo(cliente):
    for nome, r in cliente.get("/api/metricas").json()["abordagens"].items():
        lo, hi = r["acuracia_ic95"]
        assert lo <= r["acuracia"] <= hi, nome


def test_medicao_salva_recebe_intervalo_recalculado(tmp_path, monkeypatch):
    monkeypatch.setattr(avaliacao, "RESULTADO_LLM", tmp_path / "avaliacao_llm.json")
    (tmp_path / "avaliacao_llm.json").write_text(json.dumps({
        "modelo": "simulado", "n": 30, "acuracia": 0.9, "recall_financeiro_pessoa": 1.0, "erros_no_agente": 0,
        "acuracia_ic95": [0.89, 0.91],  # gravado errado de propósito: não pode ser usado
    }), encoding="utf-8")
    assert avaliacao.resultados_llm_salvos()["llm:simulado"]["acuracia_ic95"] == [0.744, 0.965]
