# Spec 02: Suporte com IA (triagem, tradução de aviso, nível)

## Objetivo
Reduzir o tempo até a primeira resposta (mais de 24 h nos picos; 1.300 conversas/mês) encaminhando cada mensagem ao destino certo, sem deixar assunto de dinheiro nas mãos de um modelo. E tirar a fila de nível de 3 semanas (60% nunca avaliados) com uma sugestão imediata a partir da autoavaliação.

## Requisitos funcionais
- **RF-S1** Filtro de risco por regra **antes** de qualquer modelo: reembolso, cancelamento, cobrança, estorno, processo, chargeback (e variações) → categoria financeiro, destino pessoa. Exceção: "cancelada" falando de aula/live/turma, sem falar de compra/curso/plano, é logística de aula (19% do suporte), não risco.
- **RF-S2** Classificar em 6 categorias, alinhadas aos motivos de contato do enunciado (acesso/grupo errado, aula_ao_vivo, nivel, financeiro, conteudo, outros), com JSON `{categoria, confianca, justificativa}` validado por esquema.
- **RF-S3** Destino por regra: agente só com confiança ≥ 0,70 e categoria ≠ financeiro; senão, pessoa.
- **RF-S4** Se o modelo falhar (fora do ar, tempo esgotado, saída fora do esquema), o plano B por palavras-chave classifica, e a origem aparece como `plano_b`.
- **RF-S5** A avaliação e a API usam a mesma função (`classificar_mensagem`).
- **RF-S6** Nível (Básico, Intermediário, Avançado) sugerido a partir da autoavaliação em texto livre (anexo D). A regra pontua sinais (entende sem legenda +2, usa inglês/e-mail +1, trava para falar −2, ...). O modelo lê o texto e responde no mesmo formato; se divergir 2 níveis da regra, ou divergir com certeza abaixo de 60%, vale a regra. Professor confirma na primeira aula.
- **RF-S7** Toda saída informa a origem: `regra`, `modelo`, `plano_b` ou `classico`.
- **RF-S8** A interface mostra o estado da IA local (online, modelos instalados e carregados, CPU/GPU) e as últimas chamadas (tarefa, latência, tokens, resultado).
- **RF-S5b** Toda acurácia vem com o intervalo de confiança de 95% (Wilson), recalculado a partir de `n` também para medições salvas, e com a amostra que seria necessária para medir com ±5 e ±3 pontos.
- **RF-S9** Modelos por tarefa: triagem no `qwen2.5:7b` (`LLM_MODELO_TRIAGEM`, ADR 0007), tradução de aviso no `qwen2.5:1.5b`, rascunho e nível no 7b. Um só cliente HTTP reutilizado, em `127.0.0.1` (com `localhost`, o Windows tentava IPv6 primeiro e cada chamada perdia ~2 s).
- **RF-S10** Com o Ollama ocupado gerando, uma checagem de status que só estourou o tempo não marca a IA como desligada se ela respondeu nos últimos 2 minutos: o status repete o último estado conhecido, com `ocupado: true`.
- **RF-S11** A certeza do nível vem do modelo no campo `certeza` (com o nome "confianca", o modelo entendia a confiança do aluno) e precisa estar entre 0 e 1; fora disso, a saída é recusada pelo esquema.

## Critérios de aceite
| CA | Descrição |
|---|---|
| CA-S1 | Termos de risco (com acento/maiúsculas) sempre vão para pessoa, com origem `regra`; "a aula foi cancelada?" não dispara o filtro. |
| CA-S2 | Destino por regra conforme RF-S3. |
| CA-S3 | Sem modelo, a classificação usa o plano B; modo `llm` sem modelo → 503. |
| CA-S4 | Saída do modelo fora do esquema é recusada; justificativa longa é cortada, não descarta a classificação. |
| CA-S5 | Gate: acurácia ≥ 85%, financeiro para pessoa = 100%, erros no agente = 0 (linha de base, no conjunto inventado). |
| CA-S6 | 27 acertos em 30 → IC 95% de 74,4% a 96,5%; o intervalo fica em 0 a 1 e estreita com mais dados; 90% com ±5 pontos exige 139 mensagens, com ±3, 385; toda abordagem da API traz o intervalo; intervalo gravado num JSON é ignorado e recalculado. |
| CA-N1 | Anexo D pela regra: Bruno → Intermediário, Igor → Intermediário, Ana → Básico, Karen → Intermediário (igual à avaliação do professor). Texto vazio → 422. Modelo a 2 níveis da regra → vale a regra; a 1 nível com certeza < 60% → vale a regra (caso da Karen: modelo disse Básico com 35%); a 1 nível com certeza ≥ 60% → aceito, com o nível da regra ao lado. |
| CA-N2 | Certeza do nível fora de 0–1 é recusada pelo esquema; `certeza` vira `confianca` na saída. |
| CA-L1 | `/api/llm/status` e `/api/llm/atividade` respondem também com a IA desligada. |
| CA-L2 | Cliente HTTP reutilizado e URL padrão em `127.0.0.1`. Ollama que só estourou o tempo e respondeu há menos de 2 min continua disponível, e o status repete o último estado; sem resposta há mais tempo, fica indisponível. |

## Fora de escopo
Envio automático de resposta; chatbot (só ideia: ferramentas `buscar_ficha`, `status_acesso`, `liberar_acesso` passando pelas mesmas regras).

## Metas de produção (hipóteses)
- Conjunto real: ~300 mensagens rotuladas por duas pessoas (medir concordância entre elas).
- Calibrar a confiança antes de usar o limiar de 0,70.
- Modo sombra de 2 a 4 semanas: o sistema sugere, a pessoa decide, compara-se.
- Financeiro para pessoa: 100% (inegociável). Erros que chegariam ao agente: 0 no conjunto de teste.
- Nível: comparar a sugestão com a avaliação do professor na primeira aula (concordância por nível).
