# ADR 0002: sem busca vetorial para dados do aluno

Status: aceita

## Contexto
Os dados do aluno mudam (status de pagamento, vencimento, acesso). A resposta precisa ser exata. Busca vetorial retorna trechos parecidos, não registros exatos.

## Decisão
Dados do aluno são consultados por SQL. Busca vetorial fica reservada para a base de conhecimento do curso, se ela existir.

## Consequências
- Consulta exata e auditável.
- Não há custo nem manutenção de índice vetorial agora.
