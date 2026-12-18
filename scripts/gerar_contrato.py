"""Gera docs/contrato/openapi.json a partir da própria API (fonte única da verdade)."""

import json
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))

from app.main import app  # noqa: E402

destino = RAIZ / "docs" / "contrato" / "openapi.json"
destino.parent.mkdir(parents=True, exist_ok=True)
destino.write_text(json.dumps(app.openapi(), ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
print(f"Contrato gerado: {destino} ({len(app.openapi()['paths'])} rotas)")
