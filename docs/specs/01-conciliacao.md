# Spec 01: Conciliação de acesso

## Objetivo
Garantir que quem pagou tenha acesso à comunidade, e quem não tem mais direito perca o acesso, sem trabalho manual de conferência. Acesso é o principal motivo de suporte (31% de 1.300 conversas/mês ≈ 400).

## Requisitos funcionais
Dados de exemplo: anexos A (vendas), B (ofertas), C (membros), D (fila de nível) e E (avisos) do enunciado. Data de referência 03/12/2026.

- **RF-C0** Os dados vêm dos anexos do desafio **sem alteração**: `data/anexos/` guarda os CSVs A a D com os cabeçalhos da página e os dois avisos do anexo E em JSON; o banco é semeado a partir desses arquivos. "nunca" e "—" viram ausência de valor; as aspas da autoavaliação são removidas.
- **RF-C1** Normalizar e-mail (minúsculas, sem espaços), telefone (+55 para 10 ou 11 dígitos) e data (AAAA-MM-DD, aceitando ISO com fuso e `dd/mm/aaaa hh:mm`).
- **RF-C2** Reconhecer automaticamente os avisos do anexo E: plataforma A (`event`, `data.transaction`, `data.approved_at`, `data.product.offer_name`, `data.buyer`) e B (`tipo`, `id_venda`, `data_evento`, `oferta`, `cliente`). A plataforma C não tem exemplo: formato desconhecido retorna `evento = None`.
- **RF-C2b** Oferta é comparada com a planilha pelo nome, sem caixa, acento ou espaço extra. A planilha define o grupo da comunidade e a duração.
- **RF-C2c** Membro presente mas fora do grupo da oferta ("estou no grupo errado") gera `liberar` que adiciona o grupo.
- **RF-C3** Aplicar aviso de forma idempotente: mesmo `id_venda` atualiza, não duplica. Reembolso não altera a data da compra.
- **RF-C4** Vencimento = data da compra + 12 meses, com ajuste de dia (29/02 → 28/02).
- **RF-C5** Cruzar vendas × planilha de ofertas × comunidade e gerar ações: `cadastrar_oferta`, `liberar`, `liberar_bloqueado`, `remover`, `vincular_email`, `revisar`, `risco`. Cada ação tem `id = tipo:chave`, título, motivo e evidência.
- **RF-C6** Sugerir vínculo de e-mail quando a similaridade entre o e-mail da compra e um membro sem venda for ≥ 0,8.
- **RF-C7** Risco de abandono (só para quem tem compra vigente): sem acesso há mais de 10 dias, ou nunca acessou após 5 dias da entrada (sem data de entrada, conta a data da compra). Motivo: quem falta às aulas ao vivo no primeiro mês raramente renova.
- **RF-C8** Duplicidade: duas compras aprovadas e vigentes do mesmo e-mail em até 30 dias geram `revisar`.
- **RF-C9** O servidor recalcula as ações antes de aplicar; `revisar` e `risco` nunca são aplicadas (403); `liberar_bloqueado` exige a oferta cadastrada (409); ação não confirmada pela regra retorna 409; toda tentativa vai para a auditoria.
- **RF-C9b** O efeito de cada ação no banco (grupo, duração, criar membro ou só adicionar grupo) é decidido pela regra (`rules.efeito_da_acao`); a API só executa. Oferta nova entra com o grupo padrão "Alunos" e 12 meses; o preço fica para a equipe confirmar.
- **RF-C11** Escala: a conciliação de um cenário do tamanho da SpeakJourney (4.200 alunos) roda em menos de 5 s em CPU e acha exatamente as anomalias plantadas (`scripts/escala.py`, dados gerados). A busca de e-mail parecido descarta, por um limite superior barato, os pares que não têm como chegar a 0,8, sem mudar o resultado.
- **RF-C12** Concorrência: o mesmo aviso chegando várias vezes ao mesmo tempo grava uma venda só (`id_venda` é chave primária, com `ON CONFLICT`).
- **RF-C10** Aviso em formato desconhecido vai ao modelo (se disponível); a regra valida o esquema e confere cada valor contra o aviso original. Sem modelo: 422 com sugestão do plano B por padrões.

## Critérios de aceite
| CA | Descrição |
|---|---|
| CA-C0 | Os dados carregados são idênticos aos anexos A a E da página do desafio (conferidos linha a linha em 18/12/2026), com os mesmos cabeçalhos. |
| CA-C1 | E-mail, telefone e data normalizados conforme RF-C1; telefone ambíguo vira `None`. |
| CA-C2 | Avisos A e B do anexo E viram o mesmo `Evento` (e-mail "Elisa.Rocha@exemplo.com " normalizado); formato C retorna `evento = None`. |
| CA-C8 | Oferta comparada sem caixa/acento; membro fora do grupo da oferta gera `liberar` com o grupo. |
| CA-C3 | Mesmo aviso duas vezes: 1 venda; reembolso atualiza status e mantém a data. |
| CA-C4 | Vencimento com ajuste de dia. |
| CA-C5 | Anexos A, B e C em 03/12/2026 geram exatamente 11 ações: cadastrar "Oferta Janeiro"; liberar bloqueados V005, V006, V008; vincular V007 (gabi.costa → gabi.costa.trabalho); remover Carla e Julia (reembolsadas) e Leo (venceu em 10/11/2026); revisar Marcos (sem venda); risco Bruno (12 dias sem acesso) e Diego (nunca acessou). |
| CA-C6 | Reembolsado com outra compra vigente não é removido; vencido sem membro não gera ação. |
| CA-C7 | Limites de risco: 10 dias não é risco, 11 é; entrou há 5 dias não é risco, 6 é. |
| CA-A1 | `revisar` e `risco` → 403. |
| CA-A2 | `liberar_bloqueado` → 409 até cadastrar a oferta; depois → 200. |
| CA-A3 | Ação inexistente ou já aplicada → 409. |
| CA-A4 | Auditoria registra aplicadas e recusadas. |
| CA-A5 | Efeito por regra: cadastrar oferta usa "Alunos" e 12 meses; liberar membro existente só adiciona o grupo; liberar quem não é membro cria o membro com a data de hoje; tipo só de leitura não tem efeito; toda operação usada existe no banco. |
| CA-W1 | Webhook A/B grava pela regra, de forma idempotente. |
| CA-W2 | Formato desconhecido sem modelo → 422 com sugestão do plano B, sem gravar. |
| CA-W3 | Tradução do modelo com valor que não existe no aviso → 422, sem gravar. |
| CA-W4 | `/api/avisos/mapear` não grava. |
| CA-W5 | 10 envios simultâneos do mesmo aviso → 1 venda, nenhum erro. |
| CA-E1 | 4.200 alunos gerados com 1% de cada anomalia: as ações por tipo são exatamente as plantadas, em menos de 5 s. O corte barato da similaridade nunca descarta um par com similaridade ≥ 0,8. |

## Fora de escopo
Integração real com as plataformas A, B, C e com a comunidade; autenticação de webhook (assinatura HMAC); remoção automática sem pessoa.

## Metas de produção (hipóteses)
- Pagante sem acesso por mais de 1 hora: zero.
- Reembolsado/vencido com acesso por mais de 24 horas: zero.
- Conversas de acesso no suporte: de ~400/mês para menos de 100/mês em 3 meses (medir antes e depois).
