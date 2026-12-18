# ADR 0003: SQLite no protótipo, PostgreSQL em produção

**Status:** aceita · **Data:** 2026-12-18

## Decisão
SQLite no protótipo (zero instalação, banco temporário por teste). PostgreSQL em produção (concorrência de webhooks, backup, permissões).

## Cuidados para a migração
- `db.connect()` lê o caminho na hora da chamada; trocar por uma conexão PostgreSQL fica isolado em `app/db.py`.
- O `ON CONFLICT ... DO UPDATE` usado na gravação idempotente existe nos dois bancos.
- `rules.py` não conhece o banco: não muda.

## Consequências
− SQLite não aguenta muitos webhooks simultâneos; não é para produção.
