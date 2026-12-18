# Mapa de 1 página: conciliador de acesso (desafio de produto)

**Problema que pesa mais.** O acesso é o motivo número 1 do suporte: 31% das 1.300 conversas por mês. São 2 pessoas, com 9 horas até a primeira resposta. A causa está na operação, não no aluno: são três plataformas de pagamento com formatos diferentes, uma planilha de ofertas que não é atualizada, remoções feitas à mão e e-mails que não batem entre compra e comunidade. Resultado: pagantes sem acesso, e reembolsados que ainda entram.

**Prioridade.** (1) Acesso, que é a maior fatia e a mais fácil de medir. (2) Reembolso e remoção, porque o erro custa dinheiro. (3) Triagem do suporte, para liberar as duas pessoas. (4) Nível, que tem fila de 3 semanas, mas não bloqueia o aluno de entrar.

**Solução (o que foi construído).**
- Padronizar os avisos das três plataformas em um formato único. Formato conhecido passa por regra; formato novo vai para a IA, e a regra valida o resultado antes de gravar.
- Conciliar vendas × ofertas × membros e gerar uma lista de ações com motivo e evidência.
- Liberar ou remover só quando a regra confirma. Casos de dúvida vão para uma pessoa.
- Ficha única do aluno, com resposta sugerida que passa por um juiz antes de aparecer como pronta.

**Onde a IA entra, e onde não entra.**
- Entra: tradução de formato novo; classificação de mensagem em seis categorias com confiança; sugestão de nível pela autoavaliação; redação da resposta, conferida por um juiz.
- Não entra: quem tem direito a acesso, vencimento, reembolso e duplicidade. Isso é regra, precisa ser exato e ficar auditável.
- Filtro de risco: reembolso, cancelamento e cobrança vão para pessoa antes de qualquer modelo.

**Arquitetura.** Avisos de A, B e C → padronização → banco de vendas → conciliação → ação segura ou revisão humana. Suporte: filtro de risco → classificação → regra de destino (agente só com confiança de 70% ou mais e fora do financeiro) → juiz → pessoa aprova. Em produção, LangGraph com pausa para revisão humana, Langfuse para observar custo e versão do prompt.

**Avaliação e custo.** Num conjunto de 30 mensagens inventadas e rotuladas por mim, o plano B por palavras-chave teve acurácia de 90%, recall de 100% para financeiro indo para pessoa, zero erros chegando ao agente e 0% de automação. Esses números servem só para mostrar o método. Para números reais, faltam cerca de 300 mensagens reais rotuladas por duas pessoas e a medição do modelo. Custo estimado com Haiku para o volume de suporte: cerca de US$1 por mês. Tudo com o Sonnet: cerca de US$18 por mês. São estimativas.

**Riscos.** Confiança mal calibrada, dados pessoais enviados ao modelo (mandar só o necessário, pela LGPD), e o juiz concordar com a IA mas não com a pessoa. Mitigação: modo sombra de 2 a 4 semanas antes de qualquer envio automático.

**Referências.**
- LangGraph, interrupções (*human-in-the-loop*): a execução pausa, o estado fica salvo e continua quando uma pessoa responde. Base do passo de aprovação humana. (docs.langchain.com, LangGraph interrupts)
- Stripe, relatório de conciliação de repasses: cada repasse é associado ao lote de transações que ele liquida, e o evento `payout.reconciliation_completed` avisa quando isso fecha. Modelo para a conciliação das plataformas. (docs.stripe.com, payout reconciliation)
- Anthropic, saídas estruturadas: a resposta do modelo pode ser limitada a um esquema JSON, e o uso de ferramentas pode ser validado. Base da classificação com saída validada. (platform.claude.com, structured outputs)

**Estado do protótipo.** Backend em Python (FastAPI e SQLite), com regras separadas da interface; 7 testes de regra passando; interface em HTML que consome a API. Roda localmente (`uvicorn app.main:app`). O classificador por IA ainda não foi ligado: falta a chave da API.
