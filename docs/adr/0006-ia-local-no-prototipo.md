# ADR 0006: IA local (Ollama) no protótipo, API da Anthropic como caminho de produção

**Status:** aceita · **Data:** 2026-12-18

## Contexto
O enunciado sugeria a API da Anthropic (Haiku para classificar e traduzir, Sonnet para redigir), opcional por chave. Para o desafio, a decisão foi rodar o modelo localmente.

## Decisão
- Protótipo: Ollama local com `qwen2.5:1.5b` (classificar, traduzir aviso) e `qwen2.5:7b` (redigir, sugerir nível), saída presa a JSON Schema (`format` do `/api/chat`) e validada de novo pelo Pydantic, porque o Ollama não aplica `minimum`/`maximum`.
- Nível foi para o 7b depois do teste: o 1.5b respondia "Intermediário" para qualquer texto.
- **Atualizada pela ADR 0007:** a triagem também foi para o 7b, depois da medição (o 1.5b não passou no gate).
- Configurável por variável de ambiente (`LLM_PROVIDER`, `LLM_MODELO_RAPIDO`, `LLM_MODELO_REDACAO`, `OLLAMA_URL`).
- Produção (proposta): API da Anthropic com structured outputs, mesmos esquemas e mesmas validações. Trocar o provedor é mudar `app/llm.py::chamar_json`.

## Motivo
+ Custo marginal zero e nenhum dado de aluno sai da máquina (LGPD mais simples no protótipo).
+ Não depende de chave nem de crédito para quem for avaliar.
− Modelos pequenos locais erram mais e são lentos em CPU (ver métricas medidas em `docs/entrega/`).
− Custo em produção com a API não foi medido, só estimado.
