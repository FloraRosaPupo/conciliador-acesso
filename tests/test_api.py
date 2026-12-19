"""Testes da API com banco temporário (db.DB_PATH trocado por monkeypatch)."""

import copy
import json

from app import avaliacao, db, llm
from tests.conftest import AVISO_A_ANEXO, AVISO_A_NOVO, AVISO_B_ANEXO, AVISO_C


def _ids(cliente):
    return {a["id"] for a in cliente.get("/api/painel").json()["acoes"]}


def _aplicar(cliente, acao_id):
    return cliente.post("/api/acoes/aplicar", json={"id": acao_id})


# --- painel ---------------------------------------------------------------

def test_painel_mostra_onze_acoes_e_kpis(cliente):
    r = cliente.get("/api/painel").json()
    assert len(r["acoes"]) == 11 and r["hoje"] == "2026-12-03"
    assert r["resumo"]["pagantes_sem_acesso"] == 4


def test_banco_temporario_isolado(cliente, tmp_path):
    assert db.DB_PATH.startswith(str(tmp_path))


# --- CA-A1..A5: aplicar ação --------------------------------------------------

def test_revisar_e_risco_retornam_403(cliente):
    assert _aplicar(cliente, "revisar:membro/marcos.vieira@exemplo.com").status_code == 403
    assert _aplicar(cliente, "risco:bruno.lima@exemplo.com").status_code == 403


def test_acao_inexistente_retorna_409(cliente):
    assert _aplicar(cliente, "liberar:V999").status_code == 409


def test_liberar_bloqueado_so_depois_de_cadastrar_oferta(cliente):
    r = _aplicar(cliente, "liberar_bloqueado:V005")
    assert r.status_code == 409 and "Oferta Janeiro" in r.json()["detail"]

    assert _aplicar(cliente, "cadastrar_oferta:Oferta Janeiro").status_code == 200
    ids = _ids(cliente)
    assert {"liberar:V005", "liberar:V006", "liberar:V008"} <= ids and "liberar_bloqueado:V005" not in ids

    assert _aplicar(cliente, "liberar_bloqueado:V005").status_code == 200
    assert "liberar:V005" not in _ids(cliente)
    membro = next(m for m in db.load()["membros"] if m["email"] == "elisa.rocha@exemplo.com")
    assert membro["grupos"] == "Alunos"


def test_aplicar_duas_vezes_a_segunda_e_recusada(cliente):
    assert _aplicar(cliente, "remover:leo.martins@exemplo.com").status_code == 200
    assert _aplicar(cliente, "remover:leo.martins@exemplo.com").status_code == 409


def test_remover_e_vincular(cliente):
    assert _aplicar(cliente, "remover:carla.mendes@exemplo.com").status_code == 200
    assert _aplicar(cliente, "vincular_email:V007").status_code == 200
    ids = _ids(cliente)
    assert "remover:carla.mendes@exemplo.com" not in ids and "vincular_email:V007" not in ids
    assert len(ids) == 9


def test_auditoria_registra_aplicadas_e_recusadas(cliente):
    _aplicar(cliente, "vincular_email:V007")
    _aplicar(cliente, "risco:bruno.lima@exemplo.com")
    regs = cliente.get("/api/auditoria").json()["registros"]
    assert [(r["alvo"], r["resultado"]) for r in regs] == [
        ("risco:bruno.lima@exemplo.com", "recusada"),
        ("vincular_email:V007", "aplicada"),
    ]


def test_auditoria_usa_o_dia_do_cenario_no_horario_de_brasilia(cliente):
    # regressão: a auditoria mostrava a data real em UTC (ex.: 2026-12-19 03:58) com a tela em "hoje: 03/12/2026"
    _aplicar(cliente, "vincular_email:V007")
    quando = cliente.get("/api/auditoria").json()["registros"][0]["quando"]
    assert quando.startswith(db.data_referencia() + "T")
    assert quando.endswith("-03:00")


# --- CA-W1..W4: avisos -------------------------------------------------------

def test_webhook_formato_a_cria_e_e_idempotente(cliente):
    r1 = cliente.post("/api/webhooks", json=AVISO_A_NOVO).json()
    r2 = cliente.post("/api/webhooks", json=AVISO_A_NOVO).json()
    assert (r1["resultado"], r2["resultado"]) == ("criada", "sem_mudanca")
    assert r1["origem"] == "regra" and r1["via"] == "A"
    assert sum(v["id_venda"] == "V013" for v in db.load()["vendas"]) == 1
    assert "liberar:V013" in _ids(cliente)


def test_webhooks_do_anexo_atualizam_sem_duplicar(cliente):
    assert cliente.post("/api/webhooks", json=AVISO_A_ANEXO).json()["resultado"] == "atualizada"  # ganhou telefone
    assert cliente.post("/api/webhooks", json=AVISO_B_ANEXO).json()["resultado"] == "atualizada"
    assert len(db.load()["vendas"]) == 12


def test_webhook_reembolso_gera_acao_de_remover(cliente):
    cliente.post("/api/webhooks", json=AVISO_A_NOVO)
    _aplicar(cliente, "liberar:V013")
    reembolso = {"tipo": "reembolso", "id_venda": "V013", "data_evento": "05/12/2026 09:00",
                 "oferta": "Programa Anual", "cliente": {"nome": "Lucas Pereira", "email": "lucas.pereira@exemplo.com"}}
    assert cliente.post("/api/webhooks", json=reembolso).json()["resultado"] == "atualizada"
    assert "remover:lucas.pereira@exemplo.com" in _ids(cliente)


def test_webhook_desconhecido_sem_modelo_retorna_422_com_plano_b(cliente):
    r = cliente.post("/api/webhooks", json=AVISO_C)
    assert r.status_code == 422
    assert r.json()["detail"]["sugestao_plano_b"]["evento"]["id_venda"] == "V014"
    assert all(v["id_venda"] != "V014" for v in db.load()["vendas"])


def test_webhook_desconhecido_com_modelo_valido_e_gravado(cliente, monkeypatch):
    monkeypatch.setattr(llm, "disponivel", lambda: True)
    monkeypatch.setattr(llm, "traduzir_aviso", lambda p: ({
        "id_venda": "V014", "status": "aprovada", "oferta": "Programa Anual", "data": "2026/12/02",
        "email": "Rafael.Torres@exemplo.com ", "nome": "Rafael Torres", "telefone": "41 99777-1234", "valor": "1.497,00",
    }, {"modelo": "simulado"}))
    r = cliente.post("/api/webhooks", json=AVISO_C)
    assert r.status_code == 200 and r.json()["origem"] == "modelo"
    assert "liberar:V014" in _ids(cliente)


def test_webhook_modelo_alucinado_e_recusado_pela_regra(cliente, monkeypatch):
    monkeypatch.setattr(llm, "disponivel", lambda: True)
    monkeypatch.setattr(llm, "traduzir_aviso", lambda p: ({
        "id_venda": "V014", "status": "aprovada", "oferta": "Programa Anual", "data": "2026-12-02",
        "email": "inventado@exemplo.com", "nome": None, "telefone": None, "valor": None,
    }, {"modelo": "simulado"}))
    r = cliente.post("/api/webhooks", json=AVISO_C)
    assert r.status_code == 422 and "e-mail não aparece no aviso original" in r.json()["detail"]["erros"]
    assert all(v["id_venda"] != "V014" for v in db.load()["vendas"])


def test_mapear_nao_grava(cliente):
    r = cliente.post("/api/avisos/mapear", json=AVISO_C).json()
    assert r["origem"] == "plano_b" and r["evento"]["email"] == "rafael.torres@exemplo.com"
    assert all(v["id_venda"] != "V014" for v in db.load()["vendas"])


# --- ficha, resposta e juiz -----------------------------------------------------

def test_busca_aluno(cliente):
    r = cliente.get("/api/alunos", params={"q": "Elisa"}).json()["resultados"]
    assert r[0]["email"] == "elisa.rocha@exemplo.com"
    assert r[0]["situacao"] == "pagou e está sem acesso"
    assert {a["id"] for a in r[0]["acoes_pendentes"]} == {"liberar_bloqueado:V005"}


def test_resposta_financeira_vai_para_pessoa_sem_rascunho(cliente):
    r = cliente.post("/api/ficha/resposta", json={"email": "julia.ramos@exemplo.com",
                                                  "mensagem": "Pedi reembolso e ainda aparece a cobrança"}).json()
    assert r["resposta"] is None and r["encaminhar"] == "pessoa" and r["aprovacao_humana"] is True


def test_resposta_de_acesso_por_plano_b_passa_no_juiz(cliente):
    r = cliente.post("/api/ficha/resposta", json={"email": "elisa.rocha@exemplo.com",
                                                  "mensagem": "Não consigo entrar na comunidade"}).json()
    assert r["origem"] == "plano_b" and r["juiz"]["aprovado"] and "V005" in r["resposta"]
    assert "@" not in json.dumps(r["contexto_enviado"])


def test_rascunho_do_modelo_reprovado_cai_no_plano_b(cliente, monkeypatch):
    monkeypatch.setattr(llm, "disponivel", lambda: True)
    monkeypatch.setattr(llm, "classificar", lambda t: ({"categoria": "acesso", "confianca": 0.9, "justificativa": "x"}, {}))
    monkeypatch.setattr(llm, "redigir", lambda c, m: ("Oi Elisa, já liberei seu acesso!", {"modelo": "simulado"}))
    r = cliente.post("/api/ficha/resposta", json={"email": "elisa.rocha@exemplo.com",
                                                  "mensagem": "Não consigo entrar"}).json()
    assert r["origem"] == "plano_b" and not r["rascunho_recusado"]["juiz"]["aprovado"]


def test_juiz_endpoint(cliente):
    r = cliente.post("/api/juiz", json={"email": "elisa.rocha@exemplo.com", "texto": "Já liberei, vence 10/10/2030"})
    assert r.json()["aprovado"] is False and len(r.json()["problemas"]) == 2


def test_aluno_inexistente_404(cliente):
    assert cliente.post("/api/juiz", json={"email": "ninguem@x.com", "texto": "oi"}).status_code == 404


# --- suporte, nível, métricas, IA -------------------------------------------------

def test_classificar_termo_de_risco_vai_para_pessoa(cliente):
    r = cliente.post("/api/suporte/classificar", json={"texto": "Quero meu reembolso agora"}).json()
    assert r["destino"] == "pessoa" and r["origem"] == "regra" and r["categoria"] == "financeiro"


def test_classificar_sem_modelo_usa_plano_b(cliente):
    r = cliente.post("/api/suporte/classificar", json={"texto": "Esqueci minha senha"}).json()
    assert r["origem"] == "plano_b" and r["categoria"] == "acesso"


def test_classificar_modo_llm_sem_modelo_retorna_503(cliente):
    assert cliente.post("/api/suporte/classificar", json={"texto": "oi", "modo": "llm"}).status_code == 503


def test_caixa(cliente):
    itens = cliente.get("/api/suporte/caixa").json()["itens"]
    assert len(itens) == 8
    fin = [i for i in itens if i["classificacao"]["termo_risco"]]
    assert fin and all(i["classificacao"]["destino"] == "pessoa" for i in fin)
    aula = next(i for i in itens if i["id"] == 3)  # "foi cancelada?" é logística, não risco
    assert aula["classificacao"]["termo_risco"] is None
    assert cliente.get("/api/suporte/caixa", params={"modo": "nenhum"}).json()["itens"][0]["id"] == 1


def test_nivel_regra_e_plano_b(cliente):
    r = cliente.post("/api/niveis/sugerir", json={"texto": "Sei o básico, tenho vergonha de falar", "modo": "regra"}).json()
    assert r["nivel"] == "Básico" and r["origem"] == "regra"
    r = cliente.post("/api/niveis/sugerir", json={"texto": "Uso inglês no trabalho por e-mail"}).json()
    assert r["origem"] == "plano_b" and r["nivel"] == "Intermediário"
    assert cliente.post("/api/niveis/sugerir", json={"texto": " "}).status_code == 422


def test_nivel_modelo_divergente_mantem_regra(cliente, monkeypatch):
    monkeypatch.setattr(llm, "disponivel", lambda: True)
    monkeypatch.setattr(llm, "sugerir_nivel", lambda t: ({"nivel": "Avançado", "confianca": 0.9, "justificativa": "x"}, {}))
    r = cliente.post("/api/niveis/sugerir", json={"texto": "Sei o básico, tenho vergonha de falar"}).json()
    assert r["nivel"] == "Básico" and r["origem"] == "plano_b" and "Avançado" in r["aviso"]


def test_nivel_modelo_proximo_da_regra_e_aceito(cliente, monkeypatch):
    monkeypatch.setattr(llm, "disponivel", lambda: True)
    monkeypatch.setattr(llm, "sugerir_nivel", lambda t: ({"nivel": "Intermediário", "confianca": 0.7, "justificativa": "x"}, {"modelo": "simulado"}))
    r = cliente.post("/api/niveis/sugerir", json={"texto": "Entendo séries sem legenda, travo para falar"}).json()
    assert r["origem"] == "modelo" and r["nivel_pela_regra"] == "Intermediário"


def test_fila_de_nivel_do_anexo_d(cliente):
    itens = cliente.get("/api/niveis/fila").json()["itens"]
    assert len(itens) == 5
    karen = next(i for i in itens if i["email"] == "karen.dias@exemplo.com")
    assert karen["sugestao_regra"]["nivel"] == "Intermediário" and karen["status"] == "avaliada: Intermediário"
    diego = next(i for i in itens if i["email"] == "diego.alves@exemplo.com")
    assert diego["sugestao_regra"] is None


def test_llm_status_e_atividade_sem_modelo(cliente):
    s = cliente.get("/api/llm/status").json()
    assert s["disponivel"] is False and "LLM_PROVIDER" in s["erro"]
    assert cliente.get("/api/llm/atividade").json() == {"chamadas": list(llm.ATIVIDADE)}


def test_metricas(cliente):
    r = cliente.get("/api/metricas").json()
    assert "INVENTADAS" in r["aviso"] and r["abordagens"]["palavras"]["n"] == 30


def test_metricas_llm_salvo_abaixo_da_meta_aparece_como_falha(cliente, tmp_path, monkeypatch):
    # regressão: a tela mostrava "passa no gate: sim" para o LLM com 73% porque o JSON não tinha falhas_meta
    monkeypatch.setattr(avaliacao, "RESULTADO_LLM", tmp_path / "avaliacao_llm.json")
    (tmp_path / "avaliacao_llm.json").write_text(json.dumps({
        "modelo": "simulado", "acuracia": 0.73, "recall_financeiro_pessoa": 1.0, "erros_no_agente": 0,
    }), encoding="utf-8")
    llm_res = cliente.get("/api/metricas").json()["abordagens"]["llm:simulado"]
    assert llm_res["falhas_meta"] == ["acurácia 73% abaixo de 85%"]


def test_frentes_lista_seis(cliente):
    assert len(cliente.get("/api/frentes").json()["frentes"]) == 6


def test_reset_volta_ao_cenario(cliente):
    _aplicar(cliente, "remover:leo.martins@exemplo.com")
    assert len(cliente.post("/api/reset").json()["painel"]["acoes"]) == 11


def test_interface_servida(cliente):
    r = cliente.get("/")
    assert r.status_code == 200 and "Conciliador" in r.text


def test_interface_troca_secao_quando_o_hash_muda(cliente):
    # regressão: abrir /#avisos com a página já aberta em outra seção não trocava a tela
    assert 'addEventListener("hashchange"' in cliente.get("/").text


def test_interface_escala_com_a_tela(cliente):
    # regressão: medidas fixas em px deixavam texto pequeno/cortado no celular e a tela vazia em monitor grande
    import re
    html = cliente.get("/").text
    assert "html { font-size: clamp(16px" in html
    assert not re.search(r"font-size:\s*(?:[0-9]|1[01])(?:\.\d+)?px", html)  # nenhuma fonte abaixo de 12px


def test_interface_servida_sem_cache(cliente):
    # regressão: o navegador continuava mostrando a tela antiga ("[object Object] queda(s)") depois da correção
    assert cliente.get("/").headers["cache-control"] == "no-cache"


def test_interface_conta_quedas_do_plano_b_como_lista(cliente):
    # regressão: a tela mostrava "[object Object] queda(s)" porque quedas_plano_b é uma lista de {id, motivo}
    html = cliente.get("/").text
    assert "Array.isArray(m.quedas_plano_b)" in html and "quedas(m).length" in html


def test_interface_tem_menu_recolhido_em_tela_pequena(cliente):
    html = cliente.get("/").text
    assert 'id="btn-menu"' in html and ".lateral.menu-aberto nav" in html


def test_reembolso_do_anexo_nao_duplica_a_venda(cliente):
    antes = copy.deepcopy(db.load()["vendas"])
    cliente.post("/api/webhooks", json=AVISO_B_ANEXO)
    depois = db.load()["vendas"]
    assert len(antes) == len(depois)
