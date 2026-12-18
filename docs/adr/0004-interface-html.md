# ADR 0004: Interface em HTML servida pela API, sem Flutter

**Status:** aceita · **Data:** 2026-12-18

## Contexto
A candidata trabalha principalmente com Flutter, mas o desafio tem limite de tempo e o foco é a regra e a IA, não a interface.

## Decisão
Um único `front/index.html` (HTML, CSS e JavaScript puros) servido pelo próprio FastAPI em `/`, consumindo a API.

## Consequências
+ Uma porta, um comando para rodar, zero build.
+ A interface só mostra o que a API decide: nenhuma regra no front.
− Sem componentização nem testes de widget; verificação visual com Playwright.
