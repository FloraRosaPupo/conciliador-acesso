# Relato de processo

## Em 5 linhas (o que o formulário pede)
1. **Organização:** li os anexos, escolhi o fluxo de acesso (31% do suporte, causa determinística), escrevi as specs com critérios de aceite antes do código (SDD) e liguei cada critério a um teste.
2. **Tempo:** cerca de 4 h, em 2 dias: 1 h de planejamento (ler o desafio e os anexos, escolher o fluxo, escrever a especificação), 2 h de execução e validação, e 1 h de testes manuais na interface. Coube porque trabalhei com *spec-driven development*: escrevi primeiro a especificação, com critérios de aceite ligados a testes, e o Claude Code implementou a partir dela; eu conferia pelos testes e pela tela, sem revisar linha por linha. Assim sobrou tempo para medir a IA local (1.5b contra 7b) em vez de supor que funcionava.
3. **Ferramentas e IAs:** Claude Code (Claude Opus 5.5) para specs, código, testes e documentação, com revisão minha; Ollama com qwen2.5:1.5b e 7b como IA do produto, rodando local (dados não saem da máquina); Playwright para conferir a interface.
4. **Princípio:** o LLM lê, a regra decide; toda saída de modelo passa por esquema, por regra e tem plano B; medi os modelos em vez de supor.
5. **Com mais tempo:** ~300 mensagens reais rotuladas por duas pessoas, calibrar a confiança, modo sombra de 2 a 4 semanas, medir a API da Anthropic no mesmo conjunto e integrar a plataforma que mais gera bloqueio.

## Como a IA foi usada para construir rápido
- **Spec → código → teste em ciclo curto**: o Claude Code escreveu regras, API e testes a partir das specs; eu defini o problema, as prioridades, as regras de honestidade e a escolha da IA local, e revisei.
- **Os anexos viraram testes**: as 11 ações esperadas, os dois avisos do anexo E e a fila do anexo D são casos de teste (140 testes, sem depender do modelo, mais 4 de ponta a ponta no navegador).
- **A IA do produto foi testada como software**: o mesmo pipeline roda na API e no script de avaliação, com gate na CI.

## O que a medição ensinou (30 mensagens inventadas, mesmo pipeline da API)
Saída de `scripts/avaliar.py --llm` nesta máquina (só CPU):

| Abordagem | Acurácia | Financeiro → pessoa | Erros no agente | Automação | Latência média |
|---|---|---|---|---|---|
| Palavras-chave (gate) | 96,7% | 100% | 0 | 70% | 0,1 ms |
| TF-IDF + reg. logística (leave-one-out) | 33,3% | 100% | 0 | 0% | 1,4 ms |
| qwen2.5:1.5b | 66,7% | 100% | 0 | 0% | ~8 s |
| qwen2.5:7b | 90,0% | 100% | 0 | 77% | ~20 s |

- **O 7b é o primeiro modelo que passa no gate**: acerta 90% e automatiza 77%. Os 3 erros dele foram todos para "financeiro", ou seja, para uma pessoa. Uma resposta com confiança acima de 1 foi barrada pelo esquema e caiu no plano B. O custo é o tempo: ~20 s por mensagem em CPU.

- **Palavras-chave otimistas**: escritas pela mesma pessoa que escreveu e rotulou as mensagens.
- **O 1.5b não calibra a confiança**: com o prompt atual, devolve 0,5 em quase tudo (nada vai ao agente). Com um prompt que explicava melhor o campo, passou a devolver ~0,95 em tudo, inclusive em 3 de 10 erros, o que levaria erros ao agente. Mantive o prompt seguro; o limiar continua sendo regra.
- **Nível**: o 1.5b respondia "Intermediário" para qualquer autoavaliação e chegou a devolver confiança 1,5, porque entendeu "confiança" como a confiança do aluno para falar. O Ollama não aplica `minimum`/`maximum` do esquema, e o Pydantic barrou. Renomeei o campo para "certeza" e passei a tarefa para o 7b, que separou os casos do anexo D (teste manual, não sistemático).
- **Juiz por regra**: aprovou um rascunho do 7b que prometia "liberaremos imediatamente". Pega fato inventado, não promessa vaga.

## Alternativas consideradas
| Decisão | Alternativa descartada | Motivo |
|---|---|---|
| Regra decide acesso/reembolso | LLM decidir com contexto | Erro custa dinheiro e não é auditável |
| Filtro de risco antes do modelo | Confiar na categoria "financeiro" do modelo | Financeiro com pessoa precisa ser 100% |
| IA traduz formato novo + regra confere no original | Um parser por plataforma nova | Formato novo chega sem aviso |
| Juiz determinístico | Juiz por LLM | Sem dados para medir a concordância do juiz-LLM |
| SQL exato para a ficha | Busca vetorial (RAG) | Pergunta exata, dados que mudam a cada aviso |
| IA local no protótipo | API da Anthropic | Custo zero, dados locais, sem chave; em troca, modelos pequenos e lentos em CPU |
| Sem ajuste fino | Fine-tuning | Não há dados reais rotulados |

## Erros encontrados na construção (todos com teste de regressão)
- O modelo devolvia valor como texto ("1.497,00"): a normalização foi para o esquema do evento.
- Justificativa com mais de 300 caracteres descartava a classificação inteira: agora o texto é cortado.
- Na tela de métricas, o LLM com 73% aparecia como "passa no gate": as metas passaram a ser recalculadas.
- "A aula foi cancelada?" caía no filtro de risco: cancelamento de aula é logística (19% do suporte).
- Confiança 1,5 no nível: campo renomeado, e o modelo trocado.
- O status da IA levava ~7 s: um cliente HTTP novo por chamada e `localhost` tentando IPv6 primeiro.
- Abrir `/#avisos` com a página já aberta não trocava a seção.

## Custo por token (estimativa, não medido na API)
Preços conferidos na documentação da Anthropic, por milhão de tokens (entrada / saída): Haiku 5.5 US$ 0,10 / 0,50; Sonnet 5.5 US$ 2 / 10. Com ~250 / ~75 tokens por classificação (medidos no Qwen, ×2 de margem) e 1.300 conversas/mês: Haiku ≈ US$ 0,16/mês, Sonnet ≈ US$ 3,3/mês; rascunhos no Sonnet (~600 / ~200, ×2) ≈ US$ 8/mês.
