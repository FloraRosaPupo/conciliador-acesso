# ADR 0005: Ajuste fino adiado

**Status:** aceita · **Data:** 2026-12-18

## Decisão
Não fazer ajuste fino (fine-tuning) de modelo agora.

## Gatilho para rever
Haver um conjunto real rotulado (~300 mensagens, duas pessoas) **e** uma categoria abaixo da meta por dois ciclos de avaliação seguidos, mesmo depois de ajustar prompt e palavras-chave.

## Motivo
Sem dados reais rotulados, não há como treinar nem saber se o ajuste melhorou algo. O conjunto atual tem 30 mensagens inventadas.
