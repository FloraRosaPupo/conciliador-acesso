# Documentação do conciliador de acesso

Abordagem: especificação antes do código, com critérios de aceite ligados a testes.

- `specs/`: especificações por funcionalidade, com requisitos (RF) e critérios de aceite (CA).
- `adr/`: decisões de arquitetura, com contexto, decisão e consequências.
- `contrato/openapi.json`: contrato da API, gerado a partir do código (`python scripts/gerar_contrato.py`).
- `rastreabilidade.md`: tabela que liga cada CA ao teste que o verifica.

Regra: quando um comportamento muda, a especificação muda primeiro, depois o teste e o código.

- `entrega/`: relato de processo (planejamento, escolha da trilha, alternativas de IA descartadas) e mapa de 1 página do desafio de produto.
