# Especificação: conciliação de acesso

## Objetivo
Garantir que todo aluno com compra aprovada tenha acesso à oferta contratada, e que nenhum aluno com reembolso ou compra fora do prazo continue com acesso. Sem IA nesta etapa.

## Requisitos
- **RF-1** Padronizar e-mail (minúsculas, sem espaços), telefone (com +55) e data (AAAA-MM-DD) antes de qualquer comparação.
- **RF-2** Aceitar os formatos de aviso A e B. Formato desconhecido não é gravado.
- **RF-3** Aplicar um mesmo aviso mais de uma vez sem duplicar a venda.
- **RF-4** Calcular o vencimento a partir da data da compra e da duração do programa (12 meses, com ajuste de dia).
- **RF-5** Gerar uma ação por caso: cadastrar oferta, liberar, liberar com oferta não cadastrada, remover, vincular e-mail, revisar, risco.
- **RF-6** Ações de revisão e de risco nunca são aplicadas automaticamente.

## Critérios de aceite
- **CA-1** Ação com ID inexistente retorna 409. (`test_ca_api_1`)
- **CA-2** Liberar aluno cuja oferta não está cadastrada retorna 409. (`test_ca_api_2`)
- **CA-3** Ação de revisão ou de risco retorna 403. (`test_ca_api_3`)
- **CA-4** Cadastrar a oferta faz os alunos bloqueados deixarem de aparecer como bloqueados. (`test_ca_api_4`)
- **CA-5** Webhook repetido não duplica a venda. (`test_ca_api_7`)
- **CA-6** Formato desconhecido, sem IA, retorna 422 e não é gravado. (`test_ca_api_8`)
- **CA-7** Normalização de e-mail, telefone e formato A/B. (`test_email_normalizado_e_parecido`, `test_webhook_formato_a_e_b`)
- **CA-8** Reembolsado não vira acesso. (`test_reembolso_nao_vira_acesso`)
- **CA-9** Cenário do enunciado gera 11 ações. (`test_resultado_do_cenario`)
- **CA-10** Reembolsado com acesso aparece como remoção, nunca como liberação. (`test_nao_libera_quem_tem_reembolso`)

## Fora de escopo
Envio de mensagens, integração real com as plataformas, autenticação.
