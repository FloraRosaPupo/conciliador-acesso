# Mapa de 1 página: onde cada fluxo quebra e o que fazer

**Princípio.** O LLM lê (texto livre, formato imprevisível); a regra decide (acesso, vencimento, reembolso, destino). Toda saída de IA passa por esquema e por regra e tem plano B.

## Onde quebra, solução, impacto e complexidade
Impacto e complexidade são **estimativas da candidata**, não medidas.

| Fluxo | Onde quebra (enunciado e anexos) | Solução | Impacto | Complexidade |
|---|---|---|---|---|
| **1. Compra → acesso** | Planilha de ofertas manual ("Oferta Janeiro" vendida e fora dela: 3 pagantes bloqueados) · e-mail da compra ≠ da comunidade (Gabi) · reembolsados e vencidos continuam dentro (Carla, Julia, Leo) · relatório semanal manual · avisos em 3 formatos | Conciliador diário vendas × ofertas × comunidade com ações e evidência; uma pessoa aplica; auditoria. Avisos A/B por regra; formato novo traduzido pela IA e conferido no original | **Alto**: 31% do suporte é acesso/grupo errado; erro custa receita (pagante fora) e dinheiro (não pagante dentro) | **Baixa/média**: regra determinística; integrações reais são o custo |
| **2. Suporte** | Respostas prontas; 3 sistemas para consultar; >24 h até a primeira resposta nos picos; aula ao vivo (link/horário/cancelamento) 19% | Ficha única + triagem por IA (filtro de risco antes) + rascunho conferido por juiz + aprovação humana. Depois: atendente com ferramentas (`status_acesso`, `link_da_aula`) | **Alto** depois do fluxo 1 (o que sobra de acesso + 19% de aula são respostas factuais) | **Média**: precisa de dados reais para calibrar a confiança |
| **3. Nível** | Todos entram Básico; fila de 3 semanas; 60% nunca avaliados; turmas misturadas; quem falta às aulas ao vivo nos primeiros 30 dias raramente renova | IA sugere o nível pela autoavaliação no dia da compra; regra confere; professor confirma na primeira aula. Alerta de risco para quem não acessa | **Médio/alto**: ataca renovação, mas o efeito demora a aparecer | **Média**: precisa medir concordância com o professor |

## Ordem de prioridade
1. **Compra → acesso** (prototipado): maior volume, causa determinística e é pré-requisito para os outros (a ficha e o atendente dependem de acesso correto).
2. **Risco de abandono + nível** (prototipado em parte): um alerta barato e a sugestão de nível tiram a fila de 3 semanas.
3. **Triagem e rascunho do suporte** (prototipado): rende mais depois que o fluxo 1 reduzir as conversas de acesso.
4. **Atendente automático**: só depois de 2 a 4 semanas em modo sombra com dados reais.

## Como a IA entra (no protótipo, local e medida)
| Tarefa | Modelo | Guarda | Medido nesta máquina (CPU) |
|---|---|---|---|
| Triagem do suporte | qwen2.5:7b (padrão; o 1.5b também foi medido) | filtro de risco antes; limiar 70% por regra | 1.5b: 66,7%, ~8 s, 0% automação (confiança não calibrada). **7b: 90% (IC 95%: 74–97%, n = 30), ~20 s, 77% automação, 0 erro no agente, passa no gate**; o piso do intervalo fica abaixo da meta de 85%: falta amostra real |
| Aviso em formato novo | qwen2.5:1.5b | esquema + cada valor conferido no aviso original | traduziu o exemplo C em ~16 s, aceito pela regra |
| Rascunho de resposta | qwen2.5:7b | só campos necessários; juiz por regra; pessoa aprova | ~1,5 min por rascunho |
| Nível | qwen2.5:7b | se divergir 2 níveis da regra, ou diverge com certeza < 60%, vale a regra | 30–90 s por aluno; sem avaliação sistemática |

Em produção, a proposta é a API da Anthropic com o mesmo esquema (structured outputs). **Custo estimado, não medido**: ~250 tokens de entrada e ~75 de saída por classificação (medido no Qwen; ×2 de margem pelo tokenizador). Com 1.300 conversas/mês, Haiku 5.5 (US$ 0,10 / 0,50 por milhão) ≈ US$ 0,16/mês; Sonnet 5.5 (US$ 2 / 10) ≈ US$ 3,3/mês. O custo real é o tempo da equipe, não o token.

**Dá para rodar sem GPU? (estimativa: números do desafio × tempos medidos aqui, em CPU)**
- **Triagem:** 1.300 conversas/mês ≈ 43 por dia. A ~20 s cada no 7b ≈ **15 min de computador por dia**, em lote. Hoje a primeira resposta leva 9 h.
- **Nível:** 60% de 4.200 alunos ≈ 2.500 nunca avaliados. A 30–90 s cada ≈ **21 a 63 h de computador, uma única vez**. Pela fila atual, com 2 professores a 20 min por conversa, seriam ≈ 840 h de professor.
- Nos dois casos a IA só sugere: a pessoa (agente, professor) continua decidindo; o ganho é chegar com o caso já lido.

## Referências (conferidas na fonte oficial em 18/12/2026)
- **LangGraph, Interrupts**: pausar um fluxo salvando o estado e retomar com a decisão humana. Adaptado como "toda ação e todo rascunho esperam uma pessoa"; o protótipo faz isso com estado no banco. https://docs.langchain.com/oss/python/langgraph/interrupts
- **Stripe, Payout reconciliation**: conciliar o que o provedor diz contra o que o sistema registrou, transação a transação. Adaptado como vendas × ofertas × comunidade, com uma ação por divergência. https://docs.stripe.com/payouts/reconciliation
- **Anthropic, Structured outputs**: resposta presa a um JSON Schema. Adaptado com o `format` do Ollama no protótipo, e o Pydantic validando depois, porque o Ollama não aplica `minimum`/`maximum`. https://platform.claude.com/docs/en/build-with-claude/structured-outputs
