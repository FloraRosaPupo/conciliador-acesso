# Spec 03: Ficha do aluno, resposta sugerida e juiz

## Objetivo
Dar à pessoa do suporte, em uma tela, tudo o que ela precisa para responder (compra, vencimento, comunidade, pendências) e um rascunho que não invente fatos.

## Requisitos funcionais
- **RF-F1** Buscar aluno por e-mail, primeiro nome ou telefone (últimos 8 dígitos).
- **RF-F2** A ficha junta compra e comunidade, inclusive quando o e-mail foi vinculado.
- **RF-F3** Resposta sugerida: assunto financeiro/de risco não recebe rascunho (vai para pessoa). Nos demais casos, o modelo redige com **apenas** os campos necessários (primeiro nome, situação, ID e datas da compra, pendências: sem e-mail, telefone ou valor). Sem modelo, ou se o rascunho for reprovado, usa-se o texto padrão da regra.
- **RF-F4** Nenhuma resposta é enviada: toda saída traz `aprovacao_humana: true`.
- **RF-J1** Juiz determinístico: toda data citada precisa estar na ficha.
- **RF-J2** Todo ID de compra citado precisa ser do aluno.
- **RF-J3** Texto que diz que uma ação foi feita (liberei, removi, reembolso processado, cancelei, vinculei) é reprovado se não houver registro dessa ação na auditoria.

## Critérios de aceite
| CA | Descrição |
|---|---|
| CA-F1 | Busca por e-mail, nome e telefone encontra o mesmo aluno. |
| CA-F2 | Ficha com e-mail vinculado aparece "com acesso". |
| CA-F3 | Contexto enviado ao modelo não contém `@` nem `+55`. |
| CA-F4 | Mensagem financeira: `resposta = None`, `encaminhar = pessoa`. |
| CA-F5 | Rascunho do modelo reprovado pelo juiz → cai no plano B, e o rascunho recusado aparece para conferência. |
| CA-J1 | Data fora da ficha reprova. |
| CA-J2 | ID de outro aluno reprova. |
| CA-J3 | "Já liberei" sem registro reprova; com registro aprova. "Reembolso processado" reprova. |
| CA-J4 | O texto padrão da regra passa no juiz em todas as categorias. |
| CA-J5 | Juiz para um aluno que não existe → 404. |

## Fora de escopo
Juiz por LLM (só depois de medir a concordância entre o juiz por regra e uma pessoa em ~100 respostas); envio pelo canal real.

## Metas de produção (hipóteses)
- Rascunhos aprovados pela pessoa sem edição: medir; não há meta antes da linha de base.
- Rascunho com fato inventado que passa no juiz: 0 em amostra auditada semanalmente.
