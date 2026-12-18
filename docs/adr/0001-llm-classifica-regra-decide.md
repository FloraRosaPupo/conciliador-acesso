# ADR 0001: o LLM classifica texto, a regra decide

Status: aceita

## Contexto
O acesso do aluno depende de datas, valores e status exatos. Um erro de acesso ou de remoção tem custo direto. Por outro lado, mensagens de suporte são texto livre, e palavras-chave não pegam bem frases fora do padrão.

## Decisão
- O LLM classifica mensagens (categoria e confiança) e traduz formato desconhecido de aviso.
- Acesso, vencimento, reembolso e duplicidade são regras em código, testadas.
- Termos de risco vão para pessoa antes de qualquer modelo.

## Consequências
- Erro do modelo não libera nem remove acesso.
- Precisa de regras e testes além do modelo.
- O modelo fica substituível: a interface não depende dele.
