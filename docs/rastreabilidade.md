# Rastreabilidade: critério de aceite → teste

Cada critério de aceite das especificações aponta para o teste que o verifica. Critérios medidos pelo avaliador de CI aparecem como `scripts/avaliar.py`.

## Conciliação (`specs/conciliacao.md`)
| CA | Verificado por |
|---|---|
| CA-1 ID inexistente retorna 409 | `tests/test_api.py::test_ca_api_1_acao_inexistente_retorna_409` |
| CA-2 liberar oferta sem cadastro retorna 409 | `tests/test_api.py::test_ca_api_2_liberar_oferta_sem_cadastro_e_bloqueado` |
| CA-3 revisão ou risco retorna 403 | `tests/test_api.py::test_ca_api_3_revisao_humana_nao_e_aplicada` |
| CA-4 cadastrar oferta libera os bloqueados | `tests/test_api.py::test_ca_api_4_cadastrar_oferta_libera_os_bloqueados` |
| CA-5 webhook repetido não duplica | `tests/test_api.py::test_ca_api_7_webhook_repetido_nao_duplica_venda` |
| CA-6 formato desconhecido sem IA retorna 422 | `tests/test_api.py::test_ca_api_8_formato_desconhecido_sem_llm_vai_para_revisao` |
| CA-7 normalização e formatos A/B | `tests/test_rules.py::test_email_normalizado_e_parecido`, `tests/test_rules.py::test_webhook_formato_a_e_b` |
| CA-8 reembolsado não vira acesso | `tests/test_rules.py::test_reembolso_nao_vira_acesso` |
| CA-9 cenário do enunciado gera 11 ações | `tests/test_rules.py::test_resultado_do_cenario` |
| CA-10 reembolsado com acesso vira remoção | `tests/test_rules.py::test_nao_libera_quem_tem_reembolso` |

## Suporte com IA (`specs/suporte-ia.md`)
| CA | Verificado por |
|---|---|
| CA-1 risco vai para pessoa sem modelo | `tests/test_api.py::test_ca_suporte_1_risco_vai_para_pessoa_sem_modelo` |
| CA-2 sem chave, origem é plano B | `tests/test_api.py::test_ca_suporte_2_sem_chave_a_origem_e_plano_b` |
| CA-3 recall de financeiro indo para pessoa = 100% | `scripts/avaliar.py` (CI) |
| CA-4 nenhum erro chega ao agente | `scripts/avaliar.py` (CI) |
| CA-5 acurácia ≥ 85% | `scripts/avaliar.py` (CI) |

## Juiz e ficha (`specs/juiz-e-ficha.md`)
| CA | Verificado por |
|---|---|
| CA-1 busca por primeiro nome | `tests/test_api.py::test_busca_por_primeiro_nome` |
| CA-2 data fora da ficha é reprovada | `tests/test_api.py::test_ca_api_6_resposta_com_data_fora_da_ficha_e_reprovada` |
| CA-3 "já liberei" é reprovado | `tests/test_api.py::test_ca_api_5_resposta_com_acao_nao_executada_e_reprovada` |
| CA-4 resposta modelo passa no juiz | `tests/test_api.py::test_resposta_modelo_passa_no_juiz` |

Critérios de produção (metas com LLM, calibração e concordância com a atendente) ainda não têm teste, porque dependem de dados reais.
