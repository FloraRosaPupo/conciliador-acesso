# ADR 0001: O LLM lê, a regra decide

**Status:** aceita · **Data:** 2026-12-18

## Contexto
Quem tem direito a acesso, vencimento, reembolso e duplicidade são decisões com efeito financeiro e jurídico. Um modelo de linguagem erra de forma imprevisível e não é auditável linha a linha.

## Decisão
- Toda decisão com efeito (liberar, remover, destino da mensagem) é regra em código, com teste.
- O modelo só entra onde há texto livre ou formato imprevisível: classificar mensagem, traduzir aviso novo, sugerir nível, redigir rascunho.
- Toda saída do modelo passa por esquema (Pydantic) e pelas regras antes de ter efeito; se falhar, há plano B por regra.
- Termos de risco vão para uma pessoa antes de qualquer modelo.

## Consequências
+ Comportamento previsível, testável e explicável para quem não é técnico.
+ O sistema funciona com o modelo desligado (a CI roda assim).
− Regras precisam de manutenção quando surge um caso novo (ex.: novo tipo de evento de plataforma).
