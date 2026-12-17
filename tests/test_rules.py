"""Testes das regras de conciliação com os dados de exemplo do enunciado (fictícios)."""
import sqlite3

import pytest

from app import db, rules

CFG = {"hoje": "2026-12-03", "diasSemAcesso": 10, "diasNuncaAcessou": 5, "limiarEmail": 0.8}


@pytest.fixture()
def st():
    conn = sqlite3.connect(":memory:")
    conn.row_factory = sqlite3.Row
    db.init(conn, seed=True)
    return db.load_state(conn)


def test_resultado_do_cenario(st):
    res = rules.reconcile(st, CFG)
    assert len(res["acoes"]) == 11
    r = res["resumo"]
    assert r["ofertasSemCadastro"] == 1
    assert r["emRisco"] == 2


def test_nao_libera_quem_tem_reembolso(st):
    res = rules.reconcile(st, CFG)
    ids = {a["id"] for a in res["acoes"]}
    # Carla e Julia reembolsadas continuam com acesso: a ação tem que ser remover
    remover = [a for a in res["acoes"] if a["tipo"] == "remover"]
    assert len(remover) >= 2
    assert not any(a["tipo"] == "liberar" and "reembols" in a.get("motivo", "") for a in res["acoes"])
    assert ids


def test_email_normalizado_e_parecido():
    assert rules.norm_email("  Gabi.Souza@Mail.com ") == "gabi.souza@mail.com"
    assert rules.email_similarity("gabi.souza@mail.com", "gabi_souza@mail.com") >= 0.8


def test_webhook_formato_a_e_b():
    a = rules.parse_webhook({"data": {"transaction": "T1", "event": "approved", "approved_at": "03/12/2026",
                                      "buyer": {"email": " ELISA@X.COM ", "name": "Elisa"}}, "event": "approved"})
    assert a["evento"] is not None and a["evento"]["email"] == "elisa@x.com"
    b = rules.parse_webhook({"tipo": "aprovada", "id_venda": "V9", "data_evento": "03/12/2026",
                             "cliente": {"email": "x@y.com", "nome": "X", "telefone": "11 99999-0000"},
                             "oferta": "Janeiro"})
    assert b["evento"] is not None and b["evento"]["telefone"].startswith("+55")


def test_formato_desconhecido_retorna_none():
    assert rules.parse_webhook({"coisa": "estranha"})["evento"] is None


def test_evento_idempotente(st):
    ev = rules.parse_webhook({"tipo": "aprovada", "id_venda": "NOVA1", "data_evento": "2026-12-01",
                              "cliente": {"email": "nova@x.com", "nome": "N", "telefone": ""},
                              "oferta": "Janeiro"})["evento"]
    vendas1, efeito1 = rules.apply_event(st["vendas"], ev)
    vendas2, efeito2 = rules.apply_event(vendas1, ev)
    assert efeito1 == "nova" and efeito2 == "atualizada"
    assert len(vendas2) == len(vendas1)  # não duplica a venda


def test_reembolso_nao_vira_acesso(st):
    assert rules._status_from("reembolsado pelo cliente") == "reembolsada"
    assert rules._status_from("approved") == "aprovada"
