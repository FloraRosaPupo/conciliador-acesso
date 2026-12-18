import os

# Os testes nunca dependem do modelo local: o LLM fica desligado, salvo quando um teste o simula.
os.environ["LLM_PROVIDER"] = "nenhum"
os.environ["DATA_REFERENCIA"] = "2026-12-03"
os.environ["CONCILIADOR_PRECALCULAR"] = "0"  # sem threads de pré-cálculo a cada TestClient

import pytest
from fastapi.testclient import TestClient

from app import db

# Anexo E · plataforma A, venda aprovada (e-mail com espaço no final, como no enunciado)
AVISO_A_ANEXO = {
    "event": "PURCHASE_APPROVED",
    "data": {
        "transaction": "V005",
        "approved_at": "2026-11-23T14:02:11-03:00",
        "product": {"offer_name": "Oferta Janeiro"},
        "buyer": {"name": "Elisa Rocha", "email": "Elisa.Rocha@exemplo.com ", "phone": "+5541999990005"},
    },
}
# Anexo E · plataforma B, reembolso
AVISO_B_ANEXO = {
    "tipo": "reembolso",
    "id_venda": "V010",
    "data_evento": "28/11/2026 10:15",
    "oferta": "Programa Anual",
    "cliente": {"nome": "Julia Ramos", "email": "julia.ramos@exemplo.com", "telefone": "41999990010"},
}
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
