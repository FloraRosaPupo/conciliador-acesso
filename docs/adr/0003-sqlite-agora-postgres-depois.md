# ADR 0003: SQLite no protótipo, PostgreSQL em produção

Status: aceita

## Contexto
O protótipo precisa rodar sem infraestrutura, dentro de um prazo curto.

## Decisão
SQLite no protótipo, com o acesso concentrado em `app/db.py`. PostgreSQL em produção, com a mesma camada de regras.

## Consequências
- Roda com um comando, sem servidor de banco.
- Sem concorrência real nem autenticação: limitação declarada.
