"""Os dados do protótipo são os anexos do desafio, sem alteração.

Os valores abaixo foram conferidos linha a linha contra a página do desafio (18/12/2026).
Se alguém editar data/anexos/*.csv, este teste falha.
"""

import json

from app import db

ESPERADO_VENDAS = [
    ("V001", "2026-11-20", "ana.souza@exemplo.com", "A", "Programa Anual", "aprovada"),
    ("V002", "2026-11-20", "bruno.lima@exemplo.com", "B", "Programa Anual 12x", "aprovada"),
    ("V003", "2026-11-21", "carla.mendes@exemplo.com", "A", "Programa Anual", "reembolsada"),
    ("V004", "2026-11-22", "diego.alves@exemplo.com", "C", "Programa Anual", "aprovada"),
    ("V005", "2026-11-23", "elisa.rocha@exemplo.com", "A", "Oferta Janeiro", "aprovada"),
    ("V006", "2026-11-23", "fabio.nunes@exemplo.com", "B", "Oferta Janeiro", "aprovada"),
    ("V007", "2026-11-24", "gabi.costa@exemplo.com", "A", "Programa Anual 12x", "aprovada"),
    ("V008", "2026-11-24", "helena.prado@exemplo.com", "C", "Oferta Janeiro", "aprovada"),
    ("V009", "2026-11-25", "igor.santos@exemplo.com", "A", "Programa Anual", "aprovada"),
    ("V010", "2026-11-25", "julia.ramos@exemplo.com", "B", "Programa Anual", "reembolsada"),
    ("V011", "2026-11-26", "karen.dias@exemplo.com", "A", "Programa Anual 12x", "aprovada"),
    ("V012", "2025-11-10", "leo.martins@exemplo.com", "A", "Programa Anual", "aprovada"),
]
ESPERADO_OFERTAS = [
    ("Programa Anual", "R$ 1.497 à vista", "Alunos", 12),
    ("Programa Anual 12x", "12x de R$ 124,75", "Alunos", 12),
]
ESPERADO_MEMBROS = [
    ("ana.souza@exemplo.com", "Alunos", "Básico", "2026-12-01"),
    ("bruno.lima@exemplo.com", "Alunos", "Básico", "2026-11-21"),
    ("carla.mendes@exemplo.com", "Alunos", "Básico", "2026-11-22"),
    ("diego.alves@exemplo.com", "Alunos", "Básico", None),
    ("gabi.costa.trabalho@exemplo.com", "Alunos", "Básico", "2026-11-30"),
    ("igor.santos@exemplo.com", "Alunos", "Básico", "2026-11-29"),
    ("julia.ramos@exemplo.com", "Alunos", "Básico", "2026-11-26"),
    ("karen.dias@exemplo.com", "Alunos", "Intermediário", "2026-12-02"),
    ("leo.martins@exemplo.com", "Alunos", "Avançado", "2026-11-28"),
    ("marcos.vieira@exemplo.com", "Alunos", "Básico", "2026-10-15"),
]
ESPERADO_FILA = [
    ("bruno.lima@exemplo.com", "2026-11-10", "Entendo séries sem legenda, travo para falar", "aguardando"),
    ("igor.santos@exemplo.com", "2026-11-12", "Uso inglês no trabalho por e-mail", "aguardando"),
    ("ana.souza@exemplo.com", "2026-11-18", "Sei o básico, tenho vergonha de falar", "aguardando"),
    ("diego.alves@exemplo.com", None, None, "nunca pediu"),
    ("karen.dias@exemplo.com", "2026-10-01", "Morei 6 meses fora", "avaliada: Intermediário"),
]


def test_anexo_a_vendas_igual_ao_desafio():
    assert db.VENDAS == ESPERADO_VENDAS


def test_anexo_b_ofertas_igual_ao_desafio():
    assert db.OFERTAS == ESPERADO_OFERTAS


def test_anexo_c_membros_igual_ao_desafio():
    assert db.MEMBROS == ESPERADO_MEMBROS


def test_anexo_d_fila_igual_ao_desafio():
    assert db.FILA_NIVEL == ESPERADO_FILA


def test_cabecalhos_dos_csv_iguais_aos_do_desafio():
    cabecalhos = {
        "A_vendas.csv": "id_venda,data,email_compra,plataforma,oferta,status",
        "B_ofertas.csv": "oferta,preço,grupo na comunidade,duração do acesso",
        "C_membros.csv": "email,grupos,nível,último acesso",
        "D_fila_nivel.csv": "email,pediu avaliação em,autoavaliação do aluno,status",
    }
    for arquivo, cab in cabecalhos.items():
        assert (db.ANEXOS / arquivo).read_text(encoding="utf-8").splitlines()[0] == cab


def test_anexo_e_avisos_sao_os_do_desafio():
    a = json.loads((db.ANEXOS / "E_plataforma_A_venda_aprovada.json").read_text(encoding="utf-8"))
    b = json.loads((db.ANEXOS / "E_plataforma_B_reembolso.json").read_text(encoding="utf-8"))
    assert a["data"]["transaction"] == "V005" and a["data"]["buyer"]["email"] == "Elisa.Rocha@exemplo.com "
    assert b["id_venda"] == "V010" and b["data_evento"] == "28/11/2026 10:15"
