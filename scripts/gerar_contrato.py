"""Gera docs/contrato/openapi.json a partir da aplicação. Rodar sempre que a API mudar."""
import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from app.main import app  # noqa: E402

destino = os.path.join(os.path.dirname(__file__), "..", "docs", "contrato", "openapi.json")
os.makedirs(os.path.dirname(destino), exist_ok=True)
with open(destino, "w", encoding="utf-8") as f:
    json.dump(app.openapi(), f, ensure_ascii=False, indent=2)
print("contrato gerado:", os.path.normpath(destino))
