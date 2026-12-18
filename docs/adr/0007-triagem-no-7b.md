# ADR 0007: triagem do suporte no qwen2.5:7b

**Status:** aceita · **Data:** 2026-12-18 · **Atualiza:** ADR 0006 (que usava o 1.5b na triagem)

## Contexto
As 30 mensagens rotuladas (inventadas) foram medidas nos dois modelos, nesta máquina, só CPU (`scripts/avaliar.py --llm`):

| Modelo | Acurácia | Erros no agente | Automação | Latência média | Gate |
|---|---|---|---|---|---|
| qwen2.5:1.5b | 66,7% | 0 | 0% | ~8 s | não passa |
| qwen2.5:7b | 90,0% | 0 | 77% | ~20 s | passa |

O 1.5b devolvia confiança 0,5 em quase tudo: nada chegava ao agente. Seguro, mas sem valor; a tela de triagem mostrava "0 para o agente".

## Decisão
- Triagem usa o 7b por padrão, com variável própria: `LLM_MODELO_TRIAGEM` (padrão `qwen2.5:7b`).
- Tradução de aviso continua no 1.5b (`LLM_MODELO_RAPIDO`): a regra confere cada valor no aviso original, então a precisão do modelo pesa menos ali.
- O aquecimento ao subir o servidor carrega os dois modelos.
- Filtro de risco, limiar de 70% e financeiro sempre para pessoa não mudam: são regra (ADR 0001).

## Motivo
+ É o único modelo medido que passa no gate; os 3 erros dele foram para "financeiro", que a regra manda para uma pessoa.
+ Viável sem GPU: 1.300 conversas/mês ≈ 43 por dia × ~20 s ≈ 15 min de CPU por dia, em lote (estimativa).
− ~2,5× mais lento que o 1.5b; na interface, a triagem das 8 mensagens leva alguns minutos.
− Uma resposta com confiança acima de 1 foi recusada pelo esquema e caiu no plano B (a guarda funcionou).

## Quando rever
- Se a latência importar mais que a automação (atendimento ao vivo): voltar ao 1.5b com `LLM_MODELO_TRIAGEM=qwen2.5:1.5b`.
- Com mensagens reais (~300 rotuladas por duas pessoas): medir de novo antes de confiar nos 77%.
- Em produção: comparar com a API da Anthropic no mesmo conjunto (ADR 0006).
