# ADR 0005: ajuste fino adiado

Status: aceita

## Contexto
Ajuste fino exige um conjunto grande de exemplos rotulados. Hoje não há dados reais rotulados.

## Decisão
Começar pelo prompt e pela avaliação. Reavaliar o ajuste fino quando houver meses de produção, milhares de mensagens rotuladas e uma categoria abaixo da meta por dois ciclos seguidos.

## Consequências
- Sem custo de treino nem de manutenção de modelo próprio agora.
- A decisão depende de medição, não de intuição.
