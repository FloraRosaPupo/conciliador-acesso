import json
import os

# Os testes nunca dependem do modelo local: o LLM fica desligado, salvo quando um teste o simula.
os.environ["LLM_PROVIDER"] = "nenhum"
os.environ["DATA_REFERENCIA"] = "2026-12-03"
os.environ["CONCILIADOR_PRECALCULAR"] = "0"  # sem threads de pré-cálculo a cada TestClient

import pytest
from fastapi.testclient import TestClient

from app import db

# Anexo E, lido dos arquivos do desafio (data/anexos): plataforma A, venda aprovada (e-mail com espaço
# no final, como no enunciado), e plataforma B, reembolso.
AVISO_A_ANEXO = json.loads((db.ANEXOS / "E_plataforma_A_venda_aprovada.json").read_text(encoding="utf-8"))
AVISO_B_ANEXO = json.loads((db.ANEXOS / "E_plataforma_B_reembolso.json").read_text(encoding="utf-8"))
# Venda nova no formato A (para testar criação e idempotência)
AVISO_A_NOVO = {
    "event": "PURCHASE_APPROVED",
    "data": {
        "transaction": "V013",
        "approved_at": "2026-12-02T09:30:00-03:00",
        "product": {"offer_name": "Programa Anual"},
        "buyer": {"name": "Lucas Pereira", "email": "  Lucas.Pereira@EXEMPLO.com ", "phone": "(41) 99111-2233"},
    },
}
# Plataforma C: o enunciado não traz exemplo. Formato INVENTADO para testar o caminho "formato novo".
AVISO_C = {
    "pedido": "V014",
    "situacao": "PAGO",
    "produto": "Programa Anual",
    "quando": "2026/12/02",
    "total": "1.497,00",
    "comprador": {"nome": "Rafael Torres", "email": "Rafael.Torres@exemplo.com ", "celular": "41 99777-1234"},
}


@pytest.fixture
def banco(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "DB_PATH", str(tmp_path / "teste.sqlite"))
    db.init()
    return db


@pytest.fixture
def cliente(banco):
    from app.main import app

    with TestClient(app) as c:
        yield c
