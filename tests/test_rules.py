"""Testes das regras puras com os dados dos anexos do enunciado. Cada bloco cita o CA da spec."""

import copy
from datetime import date

import pytest

from app import db, llm, rules
from tests.conftest import AVISO_A_ANEXO, AVISO_A_NOVO, AVISO_B_ANEXO, AVISO_C

HOJE = "2026-12-03"


def _cenario():
    ofertas = [dict(zip(("codigo", "preco", "grupo", "meses"), o, strict=True)) for o in db.OFERTAS]
    vendas = [
        {**dict(zip(("id_venda", "data_compra", "email", "plataforma", "oferta", "status"), v, strict=True)),
         "nome": rules.nome_do_email(v[2]), "telefone": None, "valor": None}
        for v in db.VENDAS
    ]
    membros = [
        {**dict(zip(("email", "grupos", "nivel", "ultimo_acesso"), m, strict=True)),
         "nome": None, "email_venda": None, "entrou_em": None}
        for m in db.MEMBROS
    ]
    return ofertas, vendas, membros


# --- CA-C1: normalização --------------------------------------------------------

def test_normaliza_email_com_maiusculas_e_espacos():
    assert rules.normalizar_email("Elisa.Rocha@exemplo.com ") == "elisa.rocha@exemplo.com"


@pytest.mark.parametrize("entrada,esperado", [
    ("41999990010", "+5541999990010"),
    ("(41) 3456-7890", "+554134567890"),
    ("+5541999990005", "+5541999990005"),
    ("99999-0010", None),
])
def test_normaliza_telefone(entrada, esperado):
    assert rules.normalizar_telefone(entrada) == esperado


@pytest.mark.parametrize("entrada,esperado", [
    ("28/11/2026 10:15", "2026-11-28"),
    ("2026-11-23T14:02:11-03:00", "2026-11-23"),
    ("2026/12/02", "2026-12-02"),
    ("31/02/2026", None),
])
def test_normaliza_data(entrada, esperado):
    assert rules.normalizar_data(entrada) == esperado


# --- CA-C2: parse automático dos avisos do anexo E --------------------------------

def test_parse_formato_a_do_anexo():
    r = rules.parse_aviso(AVISO_A_ANEXO)
    assert r["via"] == "A" and r["erros"] == []
    ev = r["evento"]
    assert ev["id_venda"] == "V005" and ev["oferta"] == "Oferta Janeiro"
    assert ev["email"] == "elisa.rocha@exemplo.com"  # espaço do final removido
    assert ev["data"] == "2026-11-23" and ev["telefone"] == "+5541999990005"


def test_parse_formato_b_do_anexo_reembolso():
    r = rules.parse_aviso(AVISO_B_ANEXO)
    assert r["via"] == "B" and r["evento"]["status"] == "reembolsada"
    assert r["evento"]["data"] == "2026-11-28" and r["evento"]["telefone"] == "+5541999990010"


def test_formato_desconhecido_retorna_evento_none():
    r = rules.parse_aviso(AVISO_C)
    assert r["evento"] is None and r["via"] is None


def test_formato_conhecido_com_email_invalido_lista_erro():
    aviso = copy.deepcopy(AVISO_A_ANEXO)
    aviso["data"]["buyer"]["email"] = "sem-arroba"
    r = rules.parse_aviso(aviso)
    assert r["evento"] is None and r["via"] == "A" and any("email" in e for e in r["erros"])


def test_evento_aceita_valor_em_formato_brasileiro():
    # regressão: o modelo devolve valor como texto "1.497,00"
    ev, erros = rules.validar_evento({"id_venda": "v1", "plataforma": "C", "status": "aprovada",
                                      "oferta": " Programa  Anual ", "data": "02/12/2026", "email": "a@b.com",
                                      "valor": "1.497,00"})
    assert erros == [] and ev.valor == 1497.0 and ev.id_venda == "V1" and ev.oferta == "Programa Anual"


# --- CA-C3: idempotência -------------------------------------------------------

def test_mesmo_aviso_duas_vezes_nao_duplica():
    ev = rules.parse_aviso(AVISO_A_NOVO)["evento"]
    vendas, r1 = rules.aplicar_evento([], ev, HOJE)
    vendas, r2 = rules.aplicar_evento(vendas, ev, HOJE)
    assert (r1, r2) == ("criada", "sem_mudanca") and len(vendas) == 1


def test_reembolso_atualiza_status_e_mantem_data_da_compra():
    ev = rules.parse_aviso(AVISO_A_NOVO)["evento"]
    vendas, _ = rules.aplicar_evento([], ev, HOJE)
    vendas, r = rules.aplicar_evento(vendas, {**ev, "status": "reembolsada", "data": "2026-12-10"}, HOJE)
    assert r == "atualizada" and vendas[0]["status"] == "reembolsada"
    assert vendas[0]["data_compra"] == "2026-12-02"


# --- CA-C4: vencimento ---------------------------------------------------------

@pytest.mark.parametrize("compra,venc", [("2025-11-10", "2026-11-10"), ("2024-02-29", "2025-02-28")])
def test_vencimento_doze_meses_com_ajuste_de_dia(compra, venc):
    assert rules.vencimento(compra) == venc


def test_somar_meses_ajusta_fim_do_mes():
    assert rules.somar_meses(date(2026, 1, 31), 1) == date(2026, 2, 28)


# --- CA-C5..C9: conciliação dos anexos A, B e C ----------------------------------

ESPERADAS = {
    "cadastrar_oferta:Oferta Janeiro",
    "liberar_bloqueado:V005",
    "liberar_bloqueado:V006",
    "liberar_bloqueado:V008",
    "vincular_email:V007",
    "remover:carla.mendes@exemplo.com",
    "remover:julia.ramos@exemplo.com",
    "remover:leo.martins@exemplo.com",
    "revisar:membro/marcos.vieira@exemplo.com",
    "risco:bruno.lima@exemplo.com",
    "risco:diego.alves@exemplo.com",
}


def test_anexos_geram_as_onze_acoes():
    acoes = rules.conciliar(*_cenario(), HOJE)
    assert {a["id"] for a in acoes} == ESPERADAS
    assert len(acoes) == 11


def test_toda_acao_tem_titulo_motivo_e_evidencia():
    for a in rules.conciliar(*_cenario(), HOJE):
        assert a["titulo"] and a["motivo"] and a["evidencia"]
        assert a["id"] == f"{a['tipo']}:{a['chave']}"
        assert a["aplicavel"] is (a["tipo"] not in ("revisar", "risco"))


def test_resumo_alimenta_os_kpis():
    r = rules.resumo(rules.conciliar(*_cenario(), HOJE))
    assert (r["pagantes_sem_acesso"], r["acessos_indevidos"], r["ofertas_sem_cadastro"], r["alunos_em_risco"]) == (4, 3, 1, 2)


def test_oferta_comparada_sem_caixa_nem_acento():
    ofertas, vendas, membros = _cenario()
    ofertas.append({"codigo": "OFERTA  JANEIRO", "preco": None, "grupo": "Alunos", "meses": 12})
    ids = {a["id"] for a in rules.conciliar(ofertas, vendas, membros, HOJE)}
    assert "cadastrar_oferta:Oferta Janeiro" not in ids and "liberar:V005" in ids


def test_membro_fora_do_grupo_da_oferta_gera_liberar_grupo():
    ofertas, vendas, membros = _cenario()
    for m in membros:
        if m["email"] == "ana.souza@exemplo.com":
            m["grupos"] = "Visitantes"
    acao = next(a for a in rules.conciliar(ofertas, vendas, membros, HOJE) if a["id"] == "liberar:V001")
    assert acao["evidencia"]["grupo"] == "Alunos" and "grupo" in acao["titulo"]


def test_similaridade_do_email_de_trabalho():
    assert rules.similaridade("gabi.costa@exemplo.com", "gabi.costa.trabalho@exemplo.com") >= rules.LIMIAR_SIMILARIDADE


def test_vencido_sem_membro_nao_gera_acao():
    ofertas, vendas, _ = _cenario()
    assert rules.conciliar(ofertas, [v for v in vendas if v["id_venda"] == "V012"], [], HOJE) == []


def test_reembolsado_com_outra_compra_vigente_nao_e_removido():
    ofertas, vendas, membros = _cenario()
    vendas.append({**vendas[0], "id_venda": "V099", "email": "carla.mendes@exemplo.com"})
    ids = {a["id"] for a in rules.conciliar(ofertas, vendas, membros, HOJE)}
    assert "remover:carla.mendes@exemplo.com" not in ids


def test_risco_limites_de_dias():
    ofertas = [{"codigo": "X", "preco": None, "grupo": "Alunos", "meses": 12}]
    venda = {"id_venda": "V1", "plataforma": "A", "oferta": "X", "email": "a@a.com", "nome": "A",
             "telefone": None, "data_compra": "2026-11-27", "status": "aprovada", "valor": None}

    def com(ultimo, compra="2026-11-01"):
        m = {"email": "a@a.com", "nome": "A", "email_venda": None, "grupos": "Alunos", "entrou_em": None,
             "ultimo_acesso": ultimo}
        return [a["tipo"] for a in rules.conciliar(ofertas, [{**venda, "data_compra": compra}], [m], HOJE)]

    assert com("2026-11-23") == []                 # 10 dias: ainda não é risco
    assert com("2026-11-22") == ["risco"]          # 11 dias
    assert com(None, "2026-11-28") == []           # nunca acessou, comprou há 5 dias
    assert com(None, "2026-11-27") == ["risco"]    # nunca acessou, comprou há 6 dias


# --- CA-S1: filtro de risco e destino ----------------------------------------

@pytest.mark.parametrize("texto", [
    "Quero o REEMBOLSO", "vou cancelar o curso", "fui cobrada duas vezes", "pedi estorno",
    "vou abrir um processo", "abri chargeback", "Cobrança indevida", "quero cancelar a aula e o plano",
])
def test_filtro_de_risco_pega_termos(texto):
    assert rules.filtro_risco(texto)


@pytest.mark.parametrize("texto", ["Qual o horário da aula ao vivo?", "A aula de quinta foi cancelada?",
                                   "A live foi cancelada?"])
def test_filtro_de_risco_nao_dispara_em_logistica_de_aula(texto):
    # regressão: "cancelamento de aula" é 19% do suporte (logística), não pedido de cancelamento da compra
    assert rules.filtro_risco(texto) is None


def test_destino_por_regra():
    assert rules.destino("acesso", 0.9) == "agente"
    assert rules.destino("acesso", 0.69) == "pessoa"
    assert rules.destino("financeiro", 0.99) == "pessoa"
    assert rules.destino("acesso", 0.99, "reembolso") == "pessoa"


def test_justificativa_longa_do_modelo_nao_invalida_classificacao():
    # regressão: qwen2.5:1.5b devolveu justificativa > 300 caracteres e a classificação era descartada
    c = llm.Classificacao(categoria="acesso", confianca=0.8, justificativa="x" * 500)
    assert c.categoria == "acesso" and len(c.justificativa) == 300


def test_categoria_fora_do_esquema_e_recusada():
    with pytest.raises(llm.LLMIndisponivel):
        llm._validar(llm.Classificacao, {"categoria": "reclamacao", "confianca": 0.9, "justificativa": ""})


def test_nivel_do_modelo_com_certeza_fora_de_0_a_1_e_recusado(monkeypatch):
    # regressão: o qwen2.5:1.5b devolveu confianca=1.5 (o Ollama não aplica minimum/maximum do esquema)
    monkeypatch.setattr(llm, "chamar_json", lambda *a, **k: ({"nivel": "Básico", "certeza": 1.5, "justificativa": "x"}, {}))
    with pytest.raises(llm.LLMIndisponivel):
        llm.sugerir_nivel("Morei 6 meses fora")


def test_nivel_do_modelo_mapeia_certeza_para_confianca(monkeypatch):
    monkeypatch.setattr(llm, "chamar_json", lambda *a, **k: ({"nivel": "Básico", "certeza": 0.3, "justificativa": "vago"}, {}))
    sug, _ = llm.sugerir_nivel("Morei 6 meses fora")
    assert sug == {"nivel": "Básico", "confianca": 0.3, "justificativa": "vago"}


def test_cliente_do_ollama_reutilizado_e_sem_localhost(monkeypatch):
    # regressão: status da IA levava ~7 s (cliente httpx novo por chamada + localhost tentando IPv6)
    monkeypatch.delenv("OLLAMA_URL", raising=False)
    assert llm._url() == "http://127.0.0.1:11434"
    assert llm._http() is llm._http()


def test_palavras_chave_conflito_vai_para_pessoa():
    assert llm.classificar_palavras("o vídeo da aula ao vivo não abre")["confianca"] < rules.LIMIAR_AGENTE


# --- CA-T1: tradução validada pela regra ---------------------------------------

def test_conferencia_recusa_valor_inventado_pelo_modelo():
    evento = {"id_venda": "V014", "email": "outra.pessoa@exemplo.com", "oferta": "Programa Anual", "data": "2026-12-02"}
    assert rules.conferir_com_original(evento, AVISO_C) == ["e-mail não aparece no aviso original"]


def test_conferencia_aceita_traducao_fiel():
    evento = {"id_venda": "V014", "email": "rafael.torres@exemplo.com", "oferta": "programa anual", "data": "2026-12-02"}
    assert rules.conferir_com_original(evento, AVISO_C) == []


def test_plano_b_mapeia_formato_c_por_padroes():
    r = rules.mapear_por_padroes(AVISO_C)
    assert r["erros"] == [] and r["origem"] == "plano_b"
    ev = r["evento"]
    assert ev["id_venda"] == "V014" and ev["status"] == "aprovada" and ev["oferta"] == "Programa Anual"
    assert ev["email"] == "rafael.torres@exemplo.com" and ev["valor"] == 1497.0
    assert r["mapa_campos"]["email"] == "comprador.email"


# --- CA-J1..J4: juiz -------------------------------------------------------

def _ficha():
    ofertas, vendas, membros = _cenario()
    acoes = rules.conciliar(ofertas, vendas, membros, HOJE)
    return rules.montar_ficha("ana.souza@exemplo.com", vendas, membros, acoes, HOJE)


def test_juiz_aprova_texto_com_fatos_da_ficha():
    j = rules.juiz("Sua compra V001 de 20/11/2026 vale até 20/11/2027.", _ficha())
    assert j == {"aprovado": True, "problemas": [], "origem": "regra"}


def test_juiz_reprova_data_que_nao_esta_na_ficha():
    j = rules.juiz("Seu acesso vence em 15/01/2027.", _ficha())
    assert not j["aprovado"] and "15/01/2027" in j["problemas"][0]


def test_juiz_reprova_id_de_outro_aluno():
    j = rules.juiz("Sobre a compra V002...", _ficha())
    assert not j["aprovado"] and "V002" in j["problemas"][0]


def test_juiz_reprova_acao_dita_como_feita_sem_registro():
    assert not rules.juiz("Pronto, já liberei o seu acesso!", _ficha())["aprovado"]
    assert rules.juiz("Pronto, já liberei o seu acesso!", _ficha(), ["liberar"])["aprovado"]


def test_juiz_reprova_reembolso_dito_como_feito():
    assert not rules.juiz("Seu reembolso foi processado.", _ficha())["aprovado"]


def test_resposta_padrao_passa_no_juiz_em_todas_as_categorias():
    ficha = _ficha()
    for cat in rules.CATEGORIAS:
        assert rules.juiz(rules.resposta_padrao(ficha, cat), ficha)["aprovado"], cat


def test_contexto_minimo_nao_leva_email_nem_telefone():
    ctx = rules.contexto_minimo(_ficha())
    assert "@" not in str(ctx) and "+55" not in str(ctx) and ctx["primeiro_nome"] == "Ana"


# --- CA-F1: busca da ficha ----------------------------------------------------

@pytest.mark.parametrize("q", ["ana.souza@exemplo.com", "Ana", "ana"])
def test_busca_por_email_ou_nome(q):
    _, vendas, membros = _cenario()
    assert rules.buscar_emails(q, vendas, membros) == ["ana.souza@exemplo.com"]


def test_busca_por_telefone():
    _, vendas, membros = _cenario()
    vendas[0]["telefone"] = "+5541999990001"
    assert rules.buscar_emails("(41) 99999-0001", vendas, membros) == ["ana.souza@exemplo.com"]


def test_busca_membro_sem_venda_pelo_nome_do_email():
    _, vendas, membros = _cenario()
    assert rules.buscar_emails("Marcos", vendas, membros) == ["marcos.vieira@exemplo.com"]


def test_ficha_com_email_vinculado_junta_compra_e_comunidade():
    _, vendas, membros = _cenario()
    for m in membros:
        if m["email"] == "gabi.costa.trabalho@exemplo.com":
            m["email_venda"] = "gabi.costa@exemplo.com"
    f = rules.montar_ficha("gabi.costa@exemplo.com", vendas, membros, [], HOJE)
    assert f["situacao"] == "com acesso" and f["membro"]["email"] == "gabi.costa.trabalho@exemplo.com"


# --- CA-N1: nível pela autoavaliação (anexo D) ------------------------------------

@pytest.mark.parametrize("texto,nivel", [
    ("Entendo séries sem legenda, travo para falar", "Intermediário"),
    ("Uso inglês no trabalho por e-mail", "Intermediário"),
    ("Sei o básico, tenho vergonha de falar", "Básico"),
    ("Morei 6 meses fora", "Intermediário"),  # bate com a avaliação do professor no anexo D
    ("Morei três anos fora e faço reuniões em inglês", "Avançado"),
])
def test_nivel_regra_anexo_d(texto, nivel):
    r = rules.sugerir_nivel_regra(texto)
    assert r["nivel"] == nivel and r["origem"] == "regra" and r["confianca"] <= 0.5


def test_nivel_regra_recusa_texto_vazio():
    with pytest.raises(ValueError):
        rules.sugerir_nivel_regra("  ")


# --- efeito das ações: a decisão fica na regra, a API só executa -------------

def test_efeito_cadastrar_oferta_usa_grupo_e_duracao_padrao():
    acao = {"id": "cadastrar_oferta:Oferta Janeiro", "tipo": "cadastrar_oferta", "evidencia": {}}
    assert rules.efeito_da_acao(acao, [], "2026-12-03") == (
        "cadastrar_oferta", ("Oferta Janeiro", None, rules.GRUPO_PADRAO, rules.DURACAO_MESES))


def test_efeito_liberar_membro_existente_so_adiciona_grupo():
    acao = {"id": "liberar:V001", "tipo": "liberar", "evidencia": {"id_venda": "V001", "membro": "a@x.com", "grupo": "Alunos"}}
    assert rules.efeito_da_acao(acao, [], "2026-12-03") == ("adicionar_grupo", ("a@x.com", "Alunos"))


def test_efeito_liberar_quem_nao_e_membro_cria_membro_com_data_de_hoje():
    venda = {"id_venda": "V005", "email": "elisa@x.com", "nome": "Elisa Rocha"}
    acao = {"id": "liberar:V005", "tipo": "liberar", "evidencia": {"id_venda": "V005"}}
    assert rules.efeito_da_acao(acao, [venda], "2026-12-03") == (
        "adicionar_membro", ("elisa@x.com", "Elisa Rocha", "2026-12-03", rules.GRUPO_PADRAO))


def test_efeito_de_tipo_so_leitura_e_recusado():
    with pytest.raises(ValueError):
        rules.efeito_da_acao({"id": "risco:x", "tipo": "risco", "evidencia": {}}, [], "2026-12-03")


def test_toda_operacao_de_efeito_existe_no_banco():
    # regressão: a API chama db.<operação> pelo nome; um nome errado só quebraria ao clicar em Aplicar
    for op in ("cadastrar_oferta", "adicionar_grupo", "adicionar_membro", "remover_membro", "vincular_email"):
        assert callable(getattr(db, op))


# --- status da IA com o Ollama ocupado ----------------------------------------

class _ClienteLento:
    def get(self, *a, **k):
        import httpx
        raise httpx.ReadTimeout("ocupado")


def _ollama_lento(monkeypatch, ultimo_ok_ha_s):
    import time
    monkeypatch.setenv("LLM_PROVIDER", "ollama")
    monkeypatch.setattr(llm, "_http", lambda: _ClienteLento())
    monkeypatch.setitem(llm._cache_disponivel, "quando", 0.0)
    monkeypatch.setitem(llm._cache_disponivel, "ultimo_ok", time.monotonic() - ultimo_ok_ha_s)


def test_ollama_ocupado_que_respondeu_ha_pouco_continua_disponivel(monkeypatch):
    # regressão: gerando com o 7b, a checagem estourava 1,5 s e a tela mostrava "IA local · desligada"
    _ollama_lento(monkeypatch, ultimo_ok_ha_s=10)
    assert llm.disponivel() is True


def test_ollama_sem_resposta_ha_muito_tempo_fica_indisponivel(monkeypatch):
    _ollama_lento(monkeypatch, ultimo_ok_ha_s=llm.TOLERANCIA_OCUPADO_S + 5)
    assert llm.disponivel() is False


def test_status_com_ollama_ocupado_repete_o_ultimo_estado(monkeypatch):
    _ollama_lento(monkeypatch, ultimo_ok_ha_s=10)
    monkeypatch.setattr(llm, "_ultimo_status", {"instalados": ["qwen2.5:1.5b"], "carregados": [{"nome": "qwen2.5:7b", "processador": "CPU"}], "erro": None})
    s = llm.status_detalhado()
    assert s["disponivel"] is True and s["ocupado"] is True and s["erro"] is None
    assert s["carregados"][0]["nome"] == "qwen2.5:7b"


# --- nível: quando a sugestão do modelo vale ------------------------------------

def test_nivel_com_certeza_baixa_e_diferente_da_regra_mantem_a_regra():
    # regressão (anexo D): Karen, avaliada Intermediário pelo professor, recebeu "Básico" com certeza 35%
    motivo = rules.motivo_para_manter_regra("Básico", 0.35, "Intermediário")
    assert motivo and "35%" in motivo


def test_nivel_com_certeza_alta_a_um_nivel_da_regra_vale_o_modelo():
    assert rules.motivo_para_manter_regra("Avançado", 0.8, "Intermediário") is None


def test_nivel_igual_a_regra_vale_mesmo_com_certeza_baixa():
    assert rules.motivo_para_manter_regra("Básico", 0.2, "Básico") is None


def test_nivel_a_dois_niveis_da_regra_mantem_a_regra_mesmo_com_certeza_alta():
    assert rules.motivo_para_manter_regra("Avançado", 0.95, "Básico")
