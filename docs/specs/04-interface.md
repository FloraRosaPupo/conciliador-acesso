# Spec 04: Interface

## Objetivo
Uma pessoa da operação, sem conhecimento técnico, entende o que fazer e vê a IA trabalhando, no notebook, no monitor grande e no celular.

## Requisitos funcionais
- **RF-I1** A interface é um arquivo só (`front/index.html`), servido em `/`, sem build (ADR 0004).
- **RF-I2** Navegação por seções com `#` na URL (`#visao`, `#avisos`, ...): trocar o `#` troca a seção, sem recarregar.
- **RF-I3** A interface é servida com `Cache-Control: no-cache`: depois de uma correção, o navegador não mostra a versão antiga.
- **RF-I4** Escala com a tela: medidas em `rem` com fonte base fluida (16 px no celular e no notebook, até 20 px no monitor grande); nenhuma fonte abaixo de 12 px.
- **RF-I5** Tela pequena (≤ 820 px): menu recolhido atrás de um botão (☰) com o nome da seção atual; abre a mesma lista vertical do desktop. Sem rolagem lateral.
- **RF-I6** A tela de avaliação mostra as quedas para o plano B como contagem, com o motivo ao passar o mouse.
- **RF-I7** A tela "Como funciona" lista as 6 frentes de IA, cada uma com o estado real (regra, IA local, ideia).
- **RF-I8** "Recomeçar cenário" volta os dados aos anexos do desafio.

## Critérios de aceite
| CA | Descrição |
|---|---|
| CA-I1 | `/` devolve a interface; o JavaScript escuta `hashchange` para trocar de seção. |
| CA-I2 | `/` responde com `Cache-Control: no-cache`. |
| CA-I3 | Fonte base fluida com `clamp(16px, ...)`; nenhum `font-size` abaixo de 12 px. |
| CA-I4 | Existe o botão de menu (`#btn-menu`) e a regra que abre a lista (`.lateral.menu-aberto nav`). |
| CA-I5 | `quedas_plano_b` (lista de `{id, motivo}`) é contada pelo tamanho da lista, nunca impressa como objeto. |
| CA-I6 | `/api/frentes` lista 6 frentes. |
| CA-I7 | `/api/reset` volta às 11 ações dos anexos. |
| CA-I8 | Ponta a ponta (servidor real + Chromium, job próprio na CI): em 390 e 1366 px, as 7 seções abrem trocando o `#`, sem erro de JavaScript, sem resposta 5xx, sem "[object Object]", "undefined" ou "NaN" na tela e sem rolagem lateral. |
| CA-I9 | Ponta a ponta: Elisa é recusada (mensagem de erro no cartão), a "Oferta Janeiro" é cadastrada, a ação vira `liberar:V005`, é aplicada, e a auditoria mostra a recusa e a aplicação. Os indicadores do topo mostram 4, 3, 1 e 2. |

## Verificação manual
Conferido também em 900 e 1920 px, à mão: nenhum texto cortado e nenhuma fonte abaixo de 12 px. "Texto cortado" (reticências, sobreposição) não é verificado automaticamente.

## Fora de escopo
Acessibilidade auditada (leitor de tela, contraste medido); internacionalização.
