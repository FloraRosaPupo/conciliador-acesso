# Especificação: suporte com IA

## Objetivo
Classificar mensagens de suporte em seis categorias e decidir o destino, com regras que limitam o que o modelo pode decidir.

## Requisitos
- **RF-1** Mensagens com termo de risco (reembolso, cancelamento, cobrança, estorno, processo) vão para pessoa antes de qualquer modelo.
- **RF-2** Classificação em uma de seis categorias: acesso, aula, nivel, financeiro, conteudo, outros. Categoria fora da lista é descartada.
- **RF-3** Destino agente só com confiança de 70% ou mais e categoria diferente de financeiro.
- **RF-4** Sem chave da API, o sistema usa o plano B por palavras-chave e marca a origem como tal.
- **RF-5** O modelo não decide acesso. A liberação passa pelas regras de conciliação.

## Critérios de aceite
- **CA-1** Mensagem com termo de risco é classificada como financeiro, com origem `regra_risco`, sem chamada ao modelo.
- **CA-2** Sem chave, a origem é `plano_b_palavras`.
- **CA-3** Recall de financeiro indo para pessoa é 100% no conjunto de avaliação. (`scripts/avaliar.py`, CI)
- **CA-4** Nenhum erro chega ao agente no conjunto de avaliação. (`scripts/avaliar.py`, CI)
- **CA-5** Acurácia de pelo menos 85% no conjunto de avaliação. (`scripts/avaliar.py`, CI)

## Metas de produção (ainda não medidas)
- Recall de financeiro e reembolso perto de 100%, em mensagens reais.
- Calibração: confiança de 70% acerta cerca de 70% das vezes.
- Concordância do juiz por LLM com a atendente antes de envio automático.

## Fora de escopo
Chatbot que conversa com o aluno (ideia, não implementada), ajuste fino, busca vetorial sobre dados do aluno.
