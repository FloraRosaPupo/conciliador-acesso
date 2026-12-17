"""Persistência em SQLite. Tabelas reais, sem estado guardado em JSON.

O banco começa com os dados fictícios do enunciado (fixtures) e é a fonte da
verdade para as regras. Em produção, o mesmo esquema vai para PostgreSQL.
"""
from __future__ import annotations

import sqlite3
from pathlib import Path

DB_PATH = Path(__file__).resolve().parent.parent / "data.db"

SCHEMA = """
CREATE TABLE IF NOT EXISTS vendas (
  id TEXT PRIMARY KEY, data TEXT NOT NULL, email TEXT NOT NULL, plataforma TEXT NOT NULL,
  oferta TEXT NOT NULL, status TEXT NOT NULL, telefone TEXT DEFAULT '', nome TEXT DEFAULT ''
);
CREATE TABLE IF NOT EXISTS ofertas (
  oferta TEXT PRIMARY KEY, preco TEXT, grupo TEXT NOT NULL, meses INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS membros (
  email TEXT PRIMARY KEY, grupos TEXT NOT NULL, nivel TEXT NOT NULL, ultimo TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS fila_nivel (
  email TEXT PRIMARY KEY, pediu TEXT, auto TEXT, status TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS vinculos (
  email_compra TEXT PRIMARY KEY, email_comunidade TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS auditoria (
  id INTEGER PRIMARY KEY AUTOINCREMENT, hora TEXT NOT NULL, acao TEXT NOT NULL,
  texto TEXT NOT NULL, origem TEXT NOT NULL
);
"""

VENDAS = [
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
OFERTAS = [
    ("Programa Anual", "R$ 1.497 à vista", "Alunos", 12),
    ("Programa Anual 12x", "12x de R$ 124,75", "Alunos", 12),
]
MEMBROS = [
    ("ana.souza@exemplo.com", "Alunos", "Básico", "2026-12-01"),
    ("bruno.lima@exemplo.com", "Alunos", "Básico", "2026-11-21"),
    ("carla.mendes@exemplo.com", "Alunos", "Básico", "2026-11-22"),
    ("diego.alves@exemplo.com", "Alunos", "Básico", "nunca"),
    ("gabi.costa.trabalho@exemplo.com", "Alunos", "Básico", "2026-11-30"),
    ("igor.santos@exemplo.com", "Alunos", "Básico", "2026-11-29"),
    ("julia.ramos@exemplo.com", "Alunos", "Básico", "2026-11-26"),
    ("karen.dias@exemplo.com", "Alunos", "Intermediário", "2026-12-02"),
    ("leo.martins@exemplo.com", "Alunos", "Avançado", "2026-11-28"),
    ("marcos.vieira@exemplo.com", "Alunos", "Básico", "2026-10-15"),
]
FILA = [
    ("bruno.lima@exemplo.com", "2026-11-10", "Entendo séries sem legenda, travo para falar", "aguardando"),
    ("igor.santos@exemplo.com", "2026-11-12", "Uso inglês no trabalho por e-mail", "aguardando"),
    ("ana.souza@exemplo.com", "2026-11-18", "Sei o básico, tenho vergonha de falar", "aguardando"),
    ("diego.alves@exemplo.com", "", "", "nunca pediu"),
    ("karen.dias@exemplo.com", "2026-10-01", "Morei 6 meses fora", "avaliada: Intermediário"),
]


def connect(path: Path | str | None = None) -> sqlite3.Connection:
    # Lê DB_PATH na hora da chamada (não no import), para que testes possam trocar o arquivo.
    conn = sqlite3.connect(str(path or DB_PATH), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init(conn: sqlite3.Connection, seed: bool = True) -> None:
    conn.executescript(SCHEMA)
    if seed and conn.execute("SELECT COUNT(*) FROM vendas").fetchone()[0] == 0:
        conn.executemany("INSERT INTO vendas (id,data,email,plataforma,oferta,status) VALUES (?,?,?,?,?,?)", VENDAS)
        conn.executemany("INSERT INTO ofertas (oferta,preco,grupo,meses) VALUES (?,?,?,?)", OFERTAS)
        conn.executemany("INSERT INTO membros (email,grupos,nivel,ultimo) VALUES (?,?,?,?)", MEMBROS)
        conn.executemany("INSERT INTO fila_nivel (email,pediu,auto,status) VALUES (?,?,?,?)", FILA)
        conn.commit()


def load_state(conn: sqlite3.Connection) -> dict:
    """Lê o estado inteiro no formato que as regras usam."""
    vendas = [dict(r) for r in conn.execute("SELECT * FROM vendas ORDER BY data, id")]
    ofertas = [dict(r) for r in conn.execute("SELECT * FROM ofertas")]
    membros = []
    for r in conn.execute("SELECT * FROM membros"):
        d = dict(r)
        d["grupos"] = [g for g in d.pop("grupos").split(";") if g]
        membros.append(d)
    fila = [dict(r) for r in conn.execute("SELECT email,pediu,auto,status FROM fila_nivel")]
    vinculos = {r["email_compra"]: r["email_comunidade"] for r in conn.execute("SELECT * FROM vinculos")}
    return {"vendas": vendas, "ofertas": ofertas, "membros": membros, "fila": fila, "vinculos": vinculos}


def save_membros(conn: sqlite3.Connection, membros: list[dict]) -> None:
    conn.execute("DELETE FROM membros")
    conn.executemany("INSERT INTO membros (email,grupos,nivel,ultimo) VALUES (?,?,?,?)",
                     [(m["email"], ";".join(m["grupos"]), m["nivel"], m["ultimo"]) for m in membros])


def save_vendas(conn: sqlite3.Connection, vendas: list[dict]) -> None:
    cols = ("id", "data", "email", "plataforma", "oferta", "status", "telefone", "nome")
    conn.execute("DELETE FROM vendas")
    conn.executemany(f"INSERT INTO vendas ({','.join(cols)}) VALUES ({','.join('?' * len(cols))})",
                     [tuple(v.get(c, "") for c in cols) for v in vendas])


def save_ofertas(conn: sqlite3.Connection, ofertas: list[dict]) -> None:
    conn.execute("DELETE FROM ofertas")
    conn.executemany("INSERT INTO ofertas (oferta,preco,grupo,meses) VALUES (?,?,?,?)",
                     [(o["oferta"], o["preco"], o["grupo"], o["meses"]) for o in ofertas])


def save_vinculos(conn: sqlite3.Connection, vinculos: dict[str, str]) -> None:
    conn.execute("DELETE FROM vinculos")
    conn.executemany("INSERT INTO vinculos (email_compra,email_comunidade) VALUES (?,?)", list(vinculos.items()))


def audit(conn: sqlite3.Connection, hora: str, acao: str, texto: str, origem: str) -> None:
    conn.execute("INSERT INTO auditoria (hora,acao,texto,origem) VALUES (?,?,?,?)", (hora, acao, texto, origem))
