# Conciliador de acesso (protótipo)

Protótipo do desafio de produto SpeakJourney. Backend em Python (FastAPI + SQLite) com as regras de negócio, e um front HTML servido pelo próprio backend. Dados fictícios do enunciado.

## Como rodar

```bash
cd backend
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
pytest -q                       # 7 testes das regras
uvicorn app.main:app --reload   # abre http://localhost:8000
```

Opcional: `export ANTHROPIC_API_KEY=...` liga a IA nos dois pontos com texto livre (classificação de mensagens e tradução de formato novo de aviso). Sem a chave, tudo continua funcionando com regras, e o que seria da IA vai para revisão humana.

## Estrutura

- `app/rules.py`: regras puras (normalização, parse dos avisos A e B, conciliação, ficha, resposta de modelo fixo). Não depende de banco nem de IA.
- `app/db.py`: SQLite, schema e dados de exemplo.
- `app/llm.py`: chamadas opcionais ao LLM. Termos de risco (reembolso, cancelamento) nunca passam por ele.
- `app/main.py`: API. Ações só são aplicadas se o servidor recalcular e confirmar; ações de revisão e risco são recusadas; liberação de oferta não cadastrada é bloqueada.
- `front/index.html`: interface que consome a API.
- `tests/test_rules.py`: testes das regras com o cenário do enunciado.

## Endpoints principais

- `GET /api/painel`: ações e resumo do dia.
- `POST /api/acoes/aplicar`: aplica uma ação confirmada pelas regras.
- `POST /api/webhooks`: recebe aviso de plataforma A ou B; formato desconhecido vai para o LLM (se houver) e depois para a validação.
- `POST /api/avisos/mapear`: plano B por padrões, sem gravar.
- `GET /api/alunos?q=`: ficha única do aluno.
- `POST /api/ficha/resposta`: resposta sugerida, marcada para revisão antes de enviar.
- `POST /api/niveis/sugerir`: sugestão de nível com confiança.
- `POST /api/suporte/classificar`: classificação de mensagem; risco vai direto para humano.
- `POST /api/reset`: volta aos dados do enunciado.

## Limitações conhecidas

- SQLite e sem autenticação: é protótipo, não produção. Produção usaria PostgreSQL e webhooks reais.
- A sugestão de nível hoje usa regras simples; o LLM entraria no mesmo formato de saída.
- Não há avaliação com conjunto rotulado ainda. As métricas de precisão e recall são o próximo passo do plano.
