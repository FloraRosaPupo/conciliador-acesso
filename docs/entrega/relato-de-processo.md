# Relato de processo: desafio de produto

**Escolha da trilha.** Li os dois desafios e comparei o impacto de cada um. Escolhi produto porque o acesso é o motivo de 31% das 1.300 conversas mensais (cerca de 400 por mês), com 9 horas até a primeira resposta. Esse problema tem impacto direto em receita e suporte, e permite pensar em métricas de negócio, não só de técnica.

**Organização.** Separei desde o início o que é regra exata (acesso, vencimento, reembolso), que não pode depender de IA, do que é texto livre (classificação e resposta), onde a IA entra.

**Alternativas de IA consideradas**

| Alternativa | Decisão | Motivo | Impacto |
|---|---|---|---|
| Um modelo grande para tudo | Descartada | Custo alto para tarefa curta e de alto volume | Haiku para classificar e traduzir (cerca de US$1/mês); Sonnet só para redigir (cerca de US$18/mês com tudo nele, estimativa) |
| LLM para classificar mensagens | Adotada | Entende texto livre que palavras-chave não pegam; saída em JSON com categoria e confiança | Custo medido por mensagem; limiar de 70% decide quem vai para o agente |
| Só palavras-chave para classificar | Linha de base, não produto final | Sem custo de tokens, mas erra em frases fora do padrão | Serve de referência: o modelo precisa superá-la para justificar o custo |
| Banco vetorial sobre os dados do aluno | Descartada | Os dados mudam e exigem consulta exata (vencimento, status) | Consulta SQL direta; busca vetorial só para a base do curso, se existir |
| Ajuste fino | Adiada | Sem dados rotulados; manutenção cara | Começar pelo prompt e pela avaliação; reavaliar com critérios objetivos |
| IA decidindo acesso | Descartada | Erro gera acesso indevido ou remoção injusta | Regra decide; IA só lê texto livre; filtro de risco manda reembolso e cobrança para pessoa |
| Chatbot completo agora | Adiado | Escopo e risco fora do prazo | Descrito como ideia, com ferramentas que passam pelas mesmas regras |
| Juiz LLM desde já | Adiado | Precisa concordar com a atendente antes de confiar | Juiz determinístico no protótipo; LLM depois de medir concordância |
| Flutter no front | Descartado | Risco de tempo no limite de 4 horas | Interface em HTML servida pela própria API |
| LangGraph, PostgreSQL e Langfuse já no protótipo | Adiados para produção | Código direto basta para o protótipo | Pausa para revisão humana e observabilidade entram na produção |

**Custo por token.** O LLM é um modelo de linguagem, e a API cobra por token, que é a unidade de texto lida e gerada. O custo sobe com o tamanho da mensagem, da instrução e da resposta. Por isso a classificação usa o modelo menor e a resposta ao aluno usa o intermediário. A medição precisa incluir custo e latência por mensagem, não só acurácia.

**Uso de IA no processo.** Usei o Claude como assistente de engenharia em todas as etapas. Ele ajudou a estruturar o plano de execução, comparar as alternativas da tabela, escrever o backend e o front, criar os testes e checar a interface no navegador. As decisões de escopo e de trilha foram minhas, e cada decisão foi discutida antes de virar código. Os números de custo são estimativas, e os de avaliação saem de código, não de texto gerado. As referências do plano foram escritas de memória no começo; só mantive as três que confirmei nas fontes oficiais.

**Medição.** Num conjunto de 30 mensagens inventadas e rotuladas por mim, o plano B por palavras-chave teve 90% de acurácia, 100% de recall em financeiro indo para pessoa e nenhum erro chegando ao agente. São indicações do método, não resultados. Para números reais, faltam cerca de 300 mensagens reais rotuladas por duas pessoas.

**Tempo.** [PREENCHER: total de horas gastas]. O limite de 4 horas do protótipo foi ultrapassado, e isso está declarado.

**Com mais tempo.** Ligar o modelo, medir a classificação com mensagens reais e comparar com a linha de base, calibrar o juiz contra a atendente, rodar em modo sombra por 2 a 4 semanas antes de qualquer envio automático e conectar os webhooks reais.
