# Rastreabilidade: critério de aceite → verificação

Cada CA das specs aponta para o teste (`tests/`) ou para o avaliador (`scripts/avaliar.py`) que o verifica.

| CA | Spec | Verificação |
|---|---|---|
| CA-C0 | 01 | `test_anexos.py::test_anexo_a_vendas_igual_ao_desafio`, `test_anexo_b_ofertas_igual_ao_desafio`, `test_anexo_c_membros_igual_ao_desafio`, `test_anexo_d_fila_igual_ao_desafio`, `test_anexo_e_avisos_sao_os_do_desafio`, `test_cabecalhos_dos_csv_iguais_aos_do_desafio` |
| CA-C1 | 01 | `test_rules.py::test_normaliza_email_com_maiusculas_e_espacos`, `test_normaliza_telefone`, `test_normaliza_data` |
| CA-C2 | 01 | `test_parse_formato_a_do_anexo`, `test_parse_formato_b_do_anexo_reembolso`, `test_formato_desconhecido_retorna_evento_none`, `test_formato_conhecido_com_email_invalido_lista_erro`, `test_evento_aceita_valor_em_formato_brasileiro` |
| CA-C3 | 01 | `test_mesmo_aviso_duas_vezes_nao_duplica`, `test_reembolso_atualiza_status_e_mantem_data_da_compra`, `test_api.py::test_webhooks_do_anexo_atualizam_sem_duplicar`, `test_reembolso_do_anexo_nao_duplica_a_venda` |
| CA-C4 | 01 | `test_vencimento_doze_meses_com_ajuste_de_dia`, `test_somar_meses_ajusta_fim_do_mes` |
| CA-C5 | 01 | `test_anexos_geram_as_onze_acoes`, `test_toda_acao_tem_titulo_motivo_e_evidencia`, `test_resumo_alimenta_os_kpis`, `test_similaridade_do_email_de_trabalho`, `test_api.py::test_painel_mostra_onze_acoes_e_kpis` |
| CA-C6 | 01 | `test_vencido_sem_membro_nao_gera_acao`, `test_reembolsado_com_outra_compra_vigente_nao_e_removido` |
| CA-C7 | 01 | `test_risco_limites_de_dias` |
| CA-C8 | 01 | `test_oferta_comparada_sem_caixa_nem_acento`, `test_membro_fora_do_grupo_da_oferta_gera_liberar_grupo` |
| CA-A1 | 01 | `test_api.py::test_revisar_e_risco_retornam_403` |
| CA-A2 | 01 | `test_api.py::test_liberar_bloqueado_so_depois_de_cadastrar_oferta` |
| CA-A3 | 01 | `test_api.py::test_acao_inexistente_retorna_409`, `test_aplicar_duas_vezes_a_segunda_e_recusada`, `test_remover_e_vincular` |
| CA-A4 | 01 | `test_api.py::test_auditoria_registra_aplicadas_e_recusadas`, `test_auditoria_usa_o_dia_do_cenario_no_horario_de_brasilia` |
| CA-A5 | 01 | `test_rules.py::test_efeito_cadastrar_oferta_usa_grupo_e_duracao_padrao`, `test_efeito_liberar_membro_existente_so_adiciona_grupo`, `test_efeito_liberar_quem_nao_e_membro_cria_membro_com_data_de_hoje`, `test_efeito_de_tipo_so_leitura_e_recusado`, `test_toda_operacao_de_efeito_existe_no_banco` |
| CA-W1 | 01 | `test_api.py::test_webhook_formato_a_cria_e_e_idempotente`, `test_webhook_reembolso_gera_acao_de_remover` |
| CA-W2 | 01 | `test_api.py::test_webhook_desconhecido_sem_modelo_retorna_422_com_plano_b`, `test_rules.py::test_plano_b_mapeia_formato_c_por_padroes` |
| CA-W3 | 01 | `test_api.py::test_webhook_modelo_alucinado_e_recusado_pela_regra`, `test_webhook_desconhecido_com_modelo_valido_e_gravado`, `test_rules.py::test_conferencia_recusa_valor_inventado_pelo_modelo`, `test_conferencia_aceita_traducao_fiel` |
| CA-W4 | 01 | `test_api.py::test_mapear_nao_grava` |
| CA-W5 | 01 | `test_escala.py::test_aviso_repetido_ao_mesmo_tempo_grava_uma_venda` |
| CA-E1 | 01 | `test_escala.py::test_cenario_do_tamanho_da_speakjourney_acha_exatamente_as_anomalias_plantadas`, `test_corte_barato_nunca_descarta_um_par_parecido` · `scripts/escala.py` (tempo medido) |
| CA-S1 | 02 | `test_filtro_de_risco_pega_termos`, `test_filtro_de_risco_nao_dispara_em_logistica_de_aula`, `test_api.py::test_classificar_termo_de_risco_vai_para_pessoa`, `test_caixa` |
| CA-S2 | 02 | `test_destino_por_regra`, `test_palavras_chave_conflito_vai_para_pessoa` |
| CA-S3 | 02 | `test_api.py::test_classificar_sem_modelo_usa_plano_b`, `test_classificar_modo_llm_sem_modelo_retorna_503` |
| CA-S4 | 02 | `test_justificativa_longa_do_modelo_nao_invalida_classificacao`, `test_categoria_fora_do_esquema_e_recusada` |
| CA-S5 | 02 | `scripts/avaliar.py` (gate na CI) · `test_api.py::test_metricas`, `test_metricas_llm_salvo_abaixo_da_meta_aparece_como_falha` |
| CA-S6 | 02 | `test_avaliacao.py::test_intervalo_wilson_de_27_em_30`, `test_intervalo_wilson_nao_sai_de_0_a_1`, `test_intervalo_estreita_com_mais_mensagens`, `test_amostra_necessaria_para_medir_90_por_cento`, `test_toda_abordagem_da_api_traz_o_intervalo`, `test_medicao_salva_recebe_intervalo_recalculado` |
| CA-N1 | 02 | `test_nivel_regra_anexo_d`, `test_nivel_regra_recusa_texto_vazio`, `test_api.py::test_nivel_regra_e_plano_b`, `test_nivel_modelo_divergente_mantem_regra`, `test_nivel_modelo_proximo_da_regra_e_aceito`, `test_fila_de_nivel_do_anexo_d`, `test_rules.py::test_nivel_com_certeza_baixa_e_diferente_da_regra_mantem_a_regra`, `test_nivel_com_certeza_alta_a_um_nivel_da_regra_vale_o_modelo`, `test_nivel_igual_a_regra_vale_mesmo_com_certeza_baixa`, `test_nivel_a_dois_niveis_da_regra_mantem_a_regra_mesmo_com_certeza_alta` |
| CA-N2 | 02 | `test_rules.py::test_nivel_do_modelo_com_certeza_fora_de_0_a_1_e_recusado`, `test_nivel_do_modelo_mapeia_certeza_para_confianca` |
| CA-L1 | 02 | `test_api.py::test_llm_status_e_atividade_sem_modelo` |
| CA-L2 | 02 | `test_rules.py::test_cliente_do_ollama_reutilizado_e_sem_localhost`, `test_ollama_ocupado_que_respondeu_ha_pouco_continua_disponivel`, `test_ollama_sem_resposta_ha_muito_tempo_fica_indisponivel`, `test_status_com_ollama_ocupado_repete_o_ultimo_estado` |
| CA-F1 | 03 | `test_busca_por_email_ou_nome`, `test_busca_por_telefone`, `test_busca_membro_sem_venda_pelo_nome_do_email`, `test_api.py::test_busca_aluno` |
| CA-F2 | 03 | `test_ficha_com_email_vinculado_junta_compra_e_comunidade` |
| CA-F3 | 03 | `test_contexto_minimo_nao_leva_email_nem_telefone` |
| CA-F4 | 03 | `test_api.py::test_resposta_financeira_vai_para_pessoa_sem_rascunho` |
| CA-F5 | 03 | `test_api.py::test_rascunho_do_modelo_reprovado_cai_no_plano_b`, `test_resposta_de_acesso_por_plano_b_passa_no_juiz` |
| CA-J1 | 03 | `test_juiz_reprova_data_que_nao_esta_na_ficha`, `test_juiz_aprova_texto_com_fatos_da_ficha` |
| CA-J2 | 03 | `test_juiz_reprova_id_de_outro_aluno` |
| CA-J3 | 03 | `test_juiz_reprova_acao_dita_como_feita_sem_registro`, `test_juiz_reprova_reembolso_dito_como_feito`, `test_api.py::test_juiz_endpoint` |
| CA-J4 | 03 | `test_resposta_padrao_passa_no_juiz_em_todas_as_categorias` |
| CA-J5 | 03 | `test_api.py::test_aluno_inexistente_404` |
| CA-I1 | 04 | `test_api.py::test_interface_servida`, `test_interface_troca_secao_quando_o_hash_muda` |
| CA-I2 | 04 | `test_api.py::test_interface_servida_sem_cache` |
| CA-I3 | 04 | `test_api.py::test_interface_escala_com_a_tela` · conferência manual em 390, 900, 1366 e 1920 px |
| CA-I4 | 04 | `test_api.py::test_interface_tem_menu_recolhido_em_tela_pequena` |
| CA-I5 | 04 | `test_api.py::test_interface_conta_quedas_do_plano_b_como_lista` |
| CA-I6 | 04 | `test_api.py::test_frentes_lista_seis` |
| CA-I7 | 04 | `test_api.py::test_reset_volta_ao_cenario` |
| CA-I8 | 04 | `test_e2e.py::test_todas_as_secoes_abrem_sem_erro_texto_quebrado_ou_rolagem_lateral` (job `ponta-a-ponta` da CI) |
| CA-I9 | 04 | `test_e2e.py::test_fluxo_da_elisa_recusa_cadastra_a_oferta_e_libera`, `test_kpis_batem_com_os_anexos` |

Garantias da própria suíte (não são comportamento do produto):
- `test_api.py::test_banco_temporario_isolado` confere que cada teste usa um banco temporário, nunca o `dados.sqlite`.
- `tests/test_rastreabilidade.py` faz a CI falhar se um teste ficar sem critério de aceite, se esta tabela citar um teste que não existe ou se um CA das specs ficar sem verificação.

Decisões de arquitetura: `docs/adr/0001` a `0007` (a 0007 registra a triagem no 7b).

Contrato da API: `docs/contrato/openapi.json`, gerado por `scripts/gerar_contrato.py` (a CI falha se ficar desatualizado).
