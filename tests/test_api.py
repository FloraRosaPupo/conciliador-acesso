"""Testes da API: guardrails de aplicação e fluxo de cadastro de oferta. Banco temporário."""
import pytest
from fastapi.testclient import TestClient

from app import main


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(main.db, "DB_PATH", tmp_path / "t.db")
    return TestClient(main.app)


def _acoes(client):
    return client.get("/api/painel").json()["acoes"]


def test_ca_api_1_acao_inexistente_retorna_409(client):
    r = client.post("/api/acoes/aplicar", json={"acao_id": "nao:existe@x.com"})
    assert r.status_code == 409


def test_ca_api_2_liberar_oferta_sem_cadastro_e_bloqueado(client):
    bloqueadas = [a for a in _acoes(client) if a["tipo"] == "liberar_bloqueado"]
    assert bloqueadas, "cenário do enunciado deve ter alunos com oferta sem cadastro"
    r = client.post("/api/acoes/aplicar", json={"acao_id": bloqueadas[0]["id"]})
    assert r.status_code == 409


def test_ca_api_3_revisao_humana_nao_e_aplicada(client):
    revisar = [a for a in _acoes(client) if a["tipo"] in ("revisar", "risco")]
    assert revisar, "cenário do enunciado deve ter ao menos uma ação de revisão"
    r = client.post("/api/acoes/aplicar", json={"acao_id": revisar[0]["id"]})
    assert r.status_code == 403


def test_ca_api_4_cadastrar_oferta_libera_os_bloqueados(client):
    oferta = next(a for a in _acoes(client) if a["tipo"] == "cadastrar_oferta")
    r = client.post("/api/acoes/aplicar", json={"acao_id": oferta["id"],
                                                "extra": {"preco": "R$ 1.497", "grupo": "Turma Janeiro", "meses": 12}})
    assert r.status_code == 200
    assert not [a for a in _acoes(client) if a["tipo"] == "liberar_bloqueado"]


def test_ca_api_5_resposta_com_acao_nao_executada_e_reprovada(client):
    r = client.post("/api/juiz", json={"email": "gabi", "texto": "Oi! Já liberei seu acesso ao grupo."})
    assert r.status_code == 200
    assert r.json()["juiz"]["ok"] is False


def test_ca_api_6_resposta_com_data_fora_da_ficha_e_reprovada(client):
    r = client.post("/api/juiz", json={"email": "gabi", "texto": "Sua compra começou em 01/01/2020."})
    assert r.json()["juiz"]["ok"] is False


def test_ca_api_7_webhook_repetido_nao_duplica_venda(client):
    corpo = {"tipo": "aprovada", "id_venda": "NOVA1", "data_evento": "2026-12-10",
             "cliente": {"email": "nova1@x.com", "nome": "N", "telefone": ""}, "oferta": "Janeiro"}
    primeiro = client.post("/api/webhooks", json={"plataforma": "B", "corpo": corpo}).json()
    segundo = client.post("/api/webhooks", json={"plataforma": "B", "corpo": corpo}).json()
    assert primeiro["efeito"] == "nova"
    assert segundo["efeito"] == "atualizada"


def test_ca_api_8_formato_desconhecido_sem_llm_vai_para_revisao(client, monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    r = client.post("/api/webhooks", json={"plataforma": "C", "corpo": {"coisa": "estranha"}})
    assert r.status_code == 422


def test_busca_por_primeiro_nome(client):
    r = client.get("/api/alunos", params={"q": "gabi"})
    assert r.status_code == 200
    assert r.json()["ficha"]["email"].startswith("gabi")


def test_resposta_modelo_passa_no_juiz(client):
    r = client.post("/api/ficha/resposta", json={"email": "gabi", "pergunta": ""})
    assert r.status_code == 200
    assert r.json()["juiz"]["ok"] is True


def test_ca_suporte_1_risco_vai_para_pessoa_sem_modelo(client, monkeypatch):
    from app import llm
    chamado = []
    monkeypatch.setattr(llm, "classify_message", lambda t: chamado.append(t) or None)
    r = client.post("/api/suporte/classificar", json={"texto": "quero reembolso já"}).json()
    assert r["categoria"] == "financeiro" and r["destino"] == "humano"
    assert r["origem"] == "regra_risco"
    assert chamado == []  # nunca chegou ao modelo


def test_ca_suporte_2_sem_chave_a_origem_e_plano_b(client, monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    r = client.post("/api/suporte/classificar", json={"texto": "não consigo entrar no grupo"}).json()
    assert r["origem"] == "plano_b_palavras"
