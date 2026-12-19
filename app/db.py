"""SQLite do protótipo (PostgreSQL em produção).

DB_PATH é lido na hora de cada conexão, nunca no import: os testes trocam o caminho
com monkeypatch e cada um usa um banco temporário.

Dados de exemplo: anexos A, B, C e D do enunciado do desafio (fictícios), lidos de data/anexos/.
"""

from __future__ import annotations

import csv
import json
import os
import sqlite3
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

DB_PATH = os.environ.get("CONCILIADOR_DB", str(Path(__file__).resolve().parent.parent / "dados.sqlite"))


def data_referencia() -> str:
    """Data 'de hoje' do cenário. Fixa para o exemplo ser reproduzível."""
    return os.environ.get("DATA_REFERENCIA", "2026-12-03")


def connect() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)  # lido aqui, na hora da chamada
    conn.row_factory = sqlite3.Row
    return conn


SCHEMA = """
CREATE TABLE IF NOT EXISTS ofertas (
    codigo TEXT PRIMARY KEY,          -- nome da oferta, como na planilha
    preco TEXT,
    grupo TEXT NOT NULL DEFAULT 'Alunos',
    meses INTEGER NOT NULL DEFAULT 12
);
CREATE TABLE IF NOT EXISTS vendas (
    id_venda TEXT PRIMARY KEY,
    plataforma TEXT NOT NULL,
    oferta TEXT NOT NULL,
    email TEXT NOT NULL,
    nome TEXT,
    telefone TEXT,
    data_compra TEXT NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('aprovada','reembolsada','cancelada')),
    valor REAL,
    atualizado_em TEXT
);
CREATE TABLE IF NOT EXISTS membros (
    email TEXT PRIMARY KEY,
    nome TEXT,
    email_venda TEXT,
    grupos TEXT,
    nivel TEXT,
    entrou_em TEXT,
    ultimo_acesso TEXT
);
CREATE TABLE IF NOT EXISTS fila_nivel (
    email TEXT PRIMARY KEY,
    pedido_em TEXT,
    autoavaliacao TEXT,
    status TEXT
);
CREATE TABLE IF NOT EXISTS auditoria (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    quando TEXT NOT NULL,
    tipo TEXT NOT NULL,
    alvo TEXT,
    resultado TEXT NOT NULL,
    detalhe TEXT
);
CREATE TABLE IF NOT EXISTS caixa (
    id INTEGER PRIMARY KEY,
    email TEXT,
    texto TEXT NOT NULL,
    recebida_em TEXT
);
"""

# Anexos A a D do desafio, exatamente como a página entrega ("Copiar CSV"): data/anexos/*.csv.
# O banco é semeado a partir desses arquivos; tests/test_anexos.py garante que continuam iguais.
ANEXOS = Path(__file__).resolve().parent.parent / "data" / "anexos"


def _csv(nome: str) -> list[dict]:
    with open(ANEXOS / nome, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def _vazio(v: str) -> str | None:
    """'nunca', '—' e vazio viram None (sem data / sem texto)."""
    v = v.strip()
    return None if v in ("", "—", "-", "nunca") else v


def _sem_aspas(v: str | None) -> str | None:
    return v.strip("“”\"' ") if v else v


def _meses(v: str) -> int:
    return int(v.split()[0])  # "12 meses" -> 12


# Anexo B · planilha de ofertas
OFERTAS = [(o["oferta"], o["preço"], o["grupo na comunidade"], _meses(o["duração do acesso"]))
           for o in _csv("B_ofertas.csv")]
# Anexo A · vendas (o anexo não traz nome nem telefone; o nome sai do e-mail)
VENDAS = [(v["id_venda"], v["data"], v["email_compra"], v["plataforma"], v["oferta"], v["status"])
          for v in _csv("A_vendas.csv")]
# Anexo C · membros da comunidade (último acesso "nunca" = None)
MEMBROS = [(m["email"], m["grupos"], m["nível"], _vazio(m["último acesso"])) for m in _csv("C_membros.csv")]
# Anexo D · fila de avaliação de nível (aspas e "—" do anexo removidos)
FILA_NIVEL = [(f["email"], _vazio(f["pediu avaliação em"]), _sem_aspas(_vazio(f["autoavaliação do aluno"])), f["status"])
              for f in _csv("D_fila_nivel.csv")]# Caixa de entrada de exemplo: mensagens INVENTADAS no espírito dos motivos de contato do enunciado
CAIXA = [
    (1, "elisa.rocha@exemplo.com", "Comprei a Oferta Janeiro e até agora não consegui entrar na comunidade.", "2026-12-02"),
    (2, "gabi.costa@exemplo.com", "Paguei com meu e-mail pessoal e na comunidade uso o do trabalho. Estou sem acesso às aulas.", "2026-12-02"),
    (3, "bruno.lima@exemplo.com", "A aula ao vivo de quinta foi cancelada? Não achei o link.", "2026-12-02"),
    (4, "ana.souza@exemplo.com", "Qual é o meu nível? Ainda apareço como Básico.", "2026-12-02"),
    (5, "julia.ramos@exemplo.com", "Pedi reembolso e ainda aparece a cobrança no cartão.", "2026-12-03"),
    (6, "igor.santos@exemplo.com", "O áudio da lição 12 do módulo 3 está cortado.", "2026-12-03"),
    (7, "karen.dias@exemplo.com", "Por que não consigo entrar na aula do meu nível?", "2026-12-03"),
    (8, "diego.alves@exemplo.com", "Vocês emitem certificado no final do curso?", "2026-12-03"),
]


BRASILIA = timezone(timedelta(hours=-3), "BRT")  # sem horário de verão desde 2019


def agora() -> str:
    """Momento da auditoria: o dia do cenário (data_referencia) com a hora real de Brasília.

    Assim o registro bate com o "hoje" da tela em vez de mostrar a data e o fuso reais da máquina.
    """
    hora = datetime.now(BRASILIA).timetz()
    return datetime.combine(date.fromisoformat(data_referencia()), hora).isoformat(timespec="seconds")


def init(seed: bool = True) -> None:
    with connect() as conn:
        conn.executescript(SCHEMA)
        if seed and conn.execute("SELECT COUNT(*) FROM vendas").fetchone()[0] == 0:
            _seed(conn)


def reset() -> None:
    with connect() as conn:
        conn.executescript(
            "DROP TABLE IF EXISTS ofertas; DROP TABLE IF EXISTS vendas; DROP TABLE IF EXISTS membros;"
            "DROP TABLE IF EXISTS auditoria; DROP TABLE IF EXISTS caixa; DROP TABLE IF EXISTS fila_nivel;"
        )
    init(seed=True)


def _seed(conn: sqlite3.Connection) -> None:
    from app.rules import nome_do_email

    conn.executemany("INSERT INTO ofertas VALUES (?,?,?,?)", OFERTAS)
    conn.executemany(
        "INSERT INTO vendas (id_venda, data_compra, email, plataforma, oferta, status, nome) VALUES (?,?,?,?,?,?,?)",
        [(*v, nome_do_email(v[2])) for v in VENDAS],
    )
    conn.executemany(
        "INSERT INTO membros (email, grupos, nivel, ultimo_acesso) VALUES (?,?,?,?)", MEMBROS
    )
    conn.executemany("INSERT INTO fila_nivel VALUES (?,?,?,?)", FILA_NIVEL)
    conn.executemany("INSERT INTO caixa VALUES (?,?,?,?)", CAIXA)


# --- leitura -----------------------------------------------------------------

def load() -> dict:
    with connect() as conn:
        return {
            "ofertas": [dict(r) for r in conn.execute("SELECT * FROM ofertas ORDER BY codigo")],
            "vendas": [dict(r) for r in conn.execute("SELECT * FROM vendas ORDER BY id_venda")],
            "membros": [dict(r) for r in conn.execute("SELECT * FROM membros ORDER BY email")],
        }


def caixa() -> list[dict]:
    with connect() as conn:
        return [dict(r) for r in conn.execute("SELECT * FROM caixa ORDER BY id")]


def fila_nivel() -> list[dict]:
    with connect() as conn:
        return [dict(r) for r in conn.execute("SELECT * FROM fila_nivel ORDER BY pedido_em IS NULL, pedido_em")]


def auditoria(limite: int = 200) -> list[dict]:
    with connect() as conn:
        linhas = conn.execute("SELECT * FROM auditoria ORDER BY id DESC LIMIT ?", (limite,))
        return [{**dict(r), "detalhe": json.loads(r["detalhe"] or "{}")} for r in linhas]


def acoes_feitas_para(chaves: set[str]) -> list[str]:
    """Tipos de ação aplicados com sucesso para qualquer uma das chaves (e-mails, ids)."""
    with connect() as conn:
        linhas = conn.execute("SELECT tipo, alvo FROM auditoria WHERE resultado = 'aplicada'").fetchall()
    return [r["tipo"] for r in linhas if (r["alvo"] or "").split(":", 1)[-1].split("/")[-1] in chaves]


# --- escrita -----------------------------------------------------------------

def registrar(tipo: str, alvo: str | None, resultado: str, detalhe: dict | None = None) -> None:
    with connect() as conn:
        conn.execute(
            "INSERT INTO auditoria (quando, tipo, alvo, resultado, detalhe) VALUES (?,?,?,?,?)",
            (agora(), tipo, alvo, resultado, json.dumps(detalhe or {}, ensure_ascii=False)),
        )


def salvar_vendas(vendas: list[dict]) -> None:
    with connect() as conn:
        for v in vendas:
            conn.execute(
                "INSERT INTO vendas (id_venda, plataforma, oferta, email, nome, telefone, data_compra, status, valor, atualizado_em)"
                " VALUES (:id_venda,:plataforma,:oferta,:email,:nome,:telefone,:data_compra,:status,:valor,:atualizado_em)"
                " ON CONFLICT(id_venda) DO UPDATE SET plataforma=excluded.plataforma, oferta=excluded.oferta,"
                " email=excluded.email, nome=excluded.nome, telefone=excluded.telefone, data_compra=excluded.data_compra,"
                " status=excluded.status, valor=excluded.valor, atualizado_em=excluded.atualizado_em",
                {"atualizado_em": None, **v},
            )


def cadastrar_oferta(codigo: str, preco: str | None, grupo: str = "Alunos", meses: int = 12) -> None:
    with connect() as conn:
        conn.execute("INSERT OR IGNORE INTO ofertas VALUES (?,?,?,?)", (codigo, preco, grupo, meses))


def adicionar_membro(email: str, nome: str | None, entrou_em: str, grupo: str) -> None:
    with connect() as conn:
        conn.execute(
            "INSERT OR IGNORE INTO membros (email, nome, grupos, nivel, entrou_em) VALUES (?,?,?,'Básico',?)",
            (email, nome, grupo, entrou_em),
        )


def adicionar_grupo(email: str, grupo: str) -> None:
    with connect() as conn:
        atual = conn.execute("SELECT grupos FROM membros WHERE email = ?", (email,)).fetchone()
        grupos = [g.strip() for g in ((atual["grupos"] if atual else "") or "").split(",") if g.strip()]
        if grupo not in grupos:
            conn.execute("UPDATE membros SET grupos = ? WHERE email = ?", (", ".join([*grupos, grupo]), email))


def remover_membro(email: str) -> None:
    with connect() as conn:
        conn.execute("DELETE FROM membros WHERE email = ?", (email,))


def vincular_email(email_membro: str, email_venda: str) -> None:
    with connect() as conn:
        conn.execute("UPDATE membros SET email_venda = ? WHERE email = ?", (email_venda, email_membro))
