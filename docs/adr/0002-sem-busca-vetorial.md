# ADR 0002: Sem busca vetorial para dados do aluno

**Status:** aceita · **Data:** 2026-12-18

## Contexto
Seria possível indexar fichas de alunos em um banco vetorial (RAG) para o modelo consultar.

## Decisão
Dados do aluno são consultados por SQL exato (e-mail, telefone, ID da compra). Nada de embeddings para fichas.

## Motivo
Os dados mudam a cada aviso de pagamento (índice ficaria desatualizado), a pergunta é exata ("qual o status da compra B-2002?") e uma busca por similaridade pode trazer o aluno errado, o que é um problema de LGPD.

## Consequências
+ Resposta exata, sempre atual, sem custo de indexação.
− Busca semântica (ex.: base de conhecimento de dúvidas frequentes) fica para outra frente, se for medida a necessidade.
