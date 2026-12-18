# Especificação: juiz da resposta e ficha do aluno

## Objetivo
Dar à atendente uma ficha única do aluno e uma resposta sugerida que só aparece como pronta se passar por conferência contra os dados.

## Requisitos
- **RF-1** A busca aceita e-mail, primeiro nome ou telefone.
- **RF-2** O juiz confere datas, IDs de compra e frases que dizem que uma ação foi feita.
- **RF-3** Resposta reprovada pelo juiz não é apresentada como pronta: a atendente vê o motivo.
- **RF-4** A resposta sugerida não cita ação que o sistema não executou.

## Critérios de aceite
- **CA-1** Busca por primeiro nome encontra o aluno. (`test_busca_por_primeiro_nome`)
- **CA-2** Texto com data fora da ficha é reprovado. (`test_ca_api_6`)
- **CA-3** Texto com "já liberei" é reprovado. (`test_ca_api_5`)
- **CA-4** Resposta modelo gerada a partir da ficha é aprovada pelo juiz. (`test_resposta_modelo_passa_no_juiz`)

## Metas de produção
- Juiz por LLM com concordância medida contra a atendente antes de ser usado.
