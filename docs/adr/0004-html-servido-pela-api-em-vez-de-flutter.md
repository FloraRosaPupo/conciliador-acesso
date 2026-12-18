# ADR 0004: interface em HTML servida pela API, sem Flutter

Status: aceita

## Contexto
O prazo do protótipo é curto. Flutter exigiria build, dependências e um segundo projeto para manter.

## Decisão
A interface é um HTML único, servido pelo próprio FastAPI, que consome a API.

## Consequências
- Um único processo para rodar.
- Sem app nativo: a interface é para desktop e não foi testada em celular.
