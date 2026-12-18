# conciliador-acesso

Protótipo do desafio de produto (vaga Analista de Tech e IA): conciliação de acesso de alunos + IA de suporte. Princípio: **o LLM lê, a regra decide**.

## Stack
Python 3.12+ (local: 3.13 em `.venv`), FastAPI, Pydantic v2, SQLite, httpx, scikit-learn. IA local via Ollama (`qwen2.5:1.5b`, `qwen2.5:7b`). Interface: `front/index.html` servido em `/`.

## Comandos (iguais aos da CI)
```powershell
.venv\Scripts\ruff.exe check app tests scripts
.venv\Scripts\python.exe -m pytest -q
.venv\Scripts\python.exe scripts\avaliar.py          # gate (sem modelo)
.venv\Scripts\python.exe scripts\avaliar.py --llm    # mede o modelo local, salva docs/entrega/avaliacao_llm.json
.venv\Scripts\python.exe scripts\gerar_contrato.py   # rodar sempre que mudar a API
.venv\Scripts\python.exe -m uvicorn app.main:app --port 8000
```

## Regras do repositório
- Decisão com efeito (acesso, vencimento, reembolso, destino) só em `app/rules.py`, com teste. O modelo nunca decide.
- Saída de modelo sempre validada por esquema + regra; sempre com plano B.
- Testes não dependem do Ollama (`LLM_PROVIDER=nenhum` no conftest); modelo é simulado com monkeypatch.
- Todo CA novo entra em `docs/rastreabilidade.md`.
- Números de avaliação vêm do script, nunca escritos à mão. Dados de avaliação são inventados: dizer isso sempre.
- PowerShell 5.1 grava UTF-8 com BOM: crie arquivos de configuração com a ferramenta Write, não com Set-Content.
