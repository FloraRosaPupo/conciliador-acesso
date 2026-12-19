# Conciliador de acesso

Protótipo funcional para o desafio de produto da vaga de Analista de Tech e IA. Numa escola de inglês online, **acesso e grupo errado** são o maior motivo de suporte (31%). O sistema cruza **vendas × planilha de ofertas × comunidade**, diz o que fazer com cada aluno e usa **IA local** onde há texto livre ou formato imprevisível: triagem do suporte, aviso de venda em formato novo, rascunho de resposta e sugestão de nível.

> **O LLM lê, a regra decide.** Quem tem direito a acesso, vencimento, reembolso e destino da mensagem é regra em código, testada. O modelo classifica, traduz, redige e sugere; toda saída dele passa por esquema e pela regra, e há plano B quando ele falha.

Dados: anexos A a E do enunciado (fictícios), salvos sem alteração em `data/anexos/` (um teste garante que continuam iguais ao desafio), data de referência 03/12/2026. As mensagens de suporte e o aviso da plataforma C são **inventados** (o enunciado não traz exemplo).

## Descrição

| Problema (do enunciado) | O que o protótipo faz |
|---|---|
| "Oferta Janeiro" vendida e fora da planilha: Elisa, Fabio e Helena pagaram e estão bloqueados | `cadastrar_oferta` + `liberar_bloqueado`; liberar só funciona depois de cadastrar (409 antes) |
| Gabi comprou com um e-mail e entrou na comunidade com outro | Sugere `vincular_email` por similaridade (0,83 ≥ 0,8) |
| Carla e Julia reembolsadas, Leo vencido (12 meses), todos ainda dentro | `remover` (nunca remove quem tem outra compra vigente) |
| Marcos na comunidade sem venda | `revisar`: uma pessoa decide (403 ao tentar aplicar) |
| Bruno 12 dias sem acessar; Diego nunca acessou | `risco`: quem falta no primeiro mês raramente renova |
| "Estou no grupo errado" | Membro fora do grupo que a oferta dá direito gera `liberar` com o grupo |
| Avisos em formatos diferentes (anexo E) | A e B lidos por regra; formato novo traduzido pela IA local e conferido valor a valor no aviso original |
| Suporte com mais de 24 h de espera nos picos | Filtro de risco → IA classifica → regra decide o destino; rascunho de resposta conferido por um juiz |
| Fila de nível de 3 semanas, 60% nunca avaliados | IA lê a autoavaliação em texto livre e sugere Básico/Intermediário/Avançado na hora; professor confirma |

Com os anexos, o painel mostra **11 ações**.

## Stack e bibliotecas
- Python 3.12+, FastAPI, Pydantic v2, SQLite (PostgreSQL em produção), httpx
- IA local: [Ollama](https://ollama.com), saída presa a JSON Schema e validada por Pydantic
  - `qwen2.5:1.5b`: tradução de aviso em formato novo
  - `qwen2.5:7b`: triagem do suporte (o único medido que passa no gate), rascunho de resposta e sugestão de nível
- Linha de base clássica: scikit-learn (TF-IDF + regressão logística)
- Interface: um único `front/index.html` servido pela API (Space Grotesk + Inter, modo claro/escuro com `light-dark()`)
- Qualidade: pytest, ruff, Playwright (verificação manual da interface), GitHub Actions

## Funcionalidades
- **IA local sempre visível**: a barra lateral mostra se o Ollama está online, quais modelos estão na memória (CPU/GPU) e cada chamada (tarefa, tempo, tokens, se a resposta foi aceita ou recusada pelo esquema).
- **Visão geral**: 4 indicadores e as ações agrupadas por intenção (liberar quem pagou, tirar acesso indevido, uma pessoa decide), com evidência; o servidor recalcula antes de aplicar e grava tudo na auditoria.
- **Avisos de venda**: os exemplos do anexo E e um formato novo; a tela mostra cada etapa e quem decidiu (regra, IA local, plano B). Idempotente: o mesmo `id_venda` atualiza, não duplica.
- **Ficha do aluno** por nome, e-mail ou telefone; rascunho de resposta com só os campos necessários (sem e-mail/telefone/valor: LGPD) e **juiz** que reprova data fora da ficha, ID de outro aluno e "já liberei" sem registro.
- **Triagem do suporte**: a caixa de entrada é classificada mensagem a mensagem, ao vivo, com confiança, destino e origem; dá para comparar IA local, palavras-chave e TF-IDF na mesma mensagem.
- **Nível**: fila do anexo D com a sugestão da regra e da IA lado a lado.
- **Avaliação dos modelos**: as quatro abordagens no mesmo conjunto, com os erros da IA.

## Como executar
```powershell
uv venv .venv; uv pip install --python .venv\Scripts\python.exe -r requirements.txt
.venv\Scripts\python.exe -m uvicorn app.main:app --port 8000
# abra http://localhost:8000  (contrato da API em /docs)
```
IA local (opcional): instale o Ollama e rode `ollama pull qwen2.5:1.5b` e `ollama pull qwen2.5:7b`. Sem o Ollama, tudo funciona pelos planos B. Para desligar de propósito: `$env:LLM_PROVIDER="nenhum"`.

Testes e gate (mesmos comandos da CI):
```powershell
.venv\Scripts\ruff.exe check app tests scripts
.venv\Scripts\python.exe -m pytest -q
.venv\Scripts\python.exe scripts\avaliar.py          # falha se uma meta cair
.venv\Scripts\python.exe scripts\avaliar.py --llm    # mede também o modelo local
.venv\Scripts\python.exe scripts\escala.py           # conciliação com 4.200 e 42.000 alunos gerados
```
Ponta a ponta (servidor real + navegador, job próprio na CI):
```powershell
uv pip install --python .venv\Scripts\python.exe -r requirements-dev.txt
.venv\Scripts\python.exe -m playwright install chromium
.venv\Scripts\python.exe -m pytest -m e2e -q
```

## Estrutura
```
app/rules.py       regras puras: normalização, avisos A/B, conciliação, ficha, juiz, filtro de risco, nível
app/db.py          SQLite: schema, auditoria; semeado a partir de data/anexos (caminho lido na hora da conexão)
data/anexos/       anexos A a D em CSV e os dois avisos do anexo E, exatamente como o desafio entrega
app/llm.py         Ollama com JSON Schema, registro de atividade, plano B por palavras-chave
app/avaliacao.py   pipeline de classificação (o mesmo da API) e métricas
app/main.py        API com guardrails
front/index.html   interface
docs/              specs (SDD), ADRs, rastreabilidade CA → teste, contrato OpenAPI, entrega
```

## Validação e limites
- **141 testes** (regras e API com banco temporário) e ruff passando, mais **4 de ponta a ponta** no navegador. A CI (Python 3.12) roda lint, testes, gate de métricas, escala e contrato OpenAPI; um segundo job abre a interface no Chromium em 390 e 1366 px, passa pelas 7 seções (sem erro de JavaScript, sem "[object Object]"/"undefined"/"NaN", sem rolagem lateral) e faz o fluxo da Elisa. Os testes simulam o modelo; não dependem do Ollama. Uma regra da CI (`test_rastreabilidade.py`) falha se algum teste ficar sem critério de aceite.
- **O conjunto de avaliação tem 30 mensagens inventadas**, rotuladas pela mesma pessoa que escreveu as palavras-chave. Os 96,7% das palavras-chave são, portanto, **otimistas**.
- **Com 30 mensagens, a incerteza é grande.** Cada acurácia vem com o intervalo de confiança de 95% (Wilson), calculado pelo script: o 7b mediu 90%, mas o acerto real pode estar entre 74% e 97%, e o piso fica **abaixo da meta de 85%**. Ou seja: o 7b passou no gate, mas não está provado que atinge a meta. Para medir 90% com ±5 pontos seriam 139 mensagens; com ±3, 385. Por isso a proposta é ~300 mensagens reais rotuladas por duas pessoas, calibração e 2 a 4 semanas em modo sombra.
- **Medido nesta máquina, só CPU** (`docs/entrega/avaliacao_llm*.json`, mesmas 30 mensagens):

  | Abordagem | Acurácia | IC 95% | Financeiro → pessoa | Erros no agente | Automação | Latência |
  |---|---|---|---|---|---|---|
  | Palavras-chave (gate) | 96,7% | 83–99% | 100% | 0 | 70% | 0,1 ms |
  | TF-IDF (leave-one-out) | 33,3% | 19–51% | 100% | 0 | 0% | ~2 ms |
  | qwen2.5:1.5b | 66,7% | 49–81% | 100% | 0 | 0% | ~8 s |
  | qwen2.5:7b | 90,0% | 74–97% | 100% | 0 | 77% | ~20 s |

  O **7b passa no gate**: os 3 erros dele foram todos para "financeiro", que a regra manda para uma pessoa, e uma resposta com confiança acima de 1 foi barrada pelo esquema e caiu no plano B. O 1.5b devolveu confiança 0,5 em quase tudo (nada foi ao agente); um prompt alternativo fez a confiança subir para ~0,95 em tudo, inclusive nos erros. A confiança de modelo pequeno não é calibrada, e por isso o limiar é regra. O 7b é a melhor opção medida, mas ~20 s por mensagem em CPU só serve para triagem em lote ou com GPU.
- Em todas as abordagens, financeiro foi 100% para uma pessoa e nenhum erro chegaria ao agente: isso vem do filtro de risco e do limiar, não do modelo.
- **Nível**: o 1.5b respondia "Intermediário" para qualquer texto e chegou a devolver confiança 1,5 (o Ollama não aplica `minimum`/`maximum` do esquema; o Pydantic barrou). Passou para o 7b, que separou os casos do anexo D em teste manual, a 30–90 s por aluno em CPU. Não há medição sistemática de nível.
- Rascunho no 7b leva de 1 a 2 minutos em CPU. O juiz é determinístico: pega datas, IDs e ação dita como feita, mas **não pega promessa vaga** ("liberaremos imediatamente") nem tom.
- Custo da API da Anthropic **não foi medido**, só estimado a partir de tokens medidos localmente (tokenizadores diferentes).
- Não há integração real com plataformas de pagamento nem com a comunidade; webhooks não verificam assinatura (HMAC), então quem souber o endereço pode simular uma venda; não há autenticação na API (qualquer um pode aplicar ações ou chamar `/api/reset`).
- **Escala, com dados gerados (não reais)** (`scripts/escala.py`, uma execução nesta máquina, só CPU): 4.200 alunos com 1% de cada anomalia plantada → a conciliação acha exatamente as plantadas em ~0,2 s; com 42.000 alunos (10×), ~7,7 s. O teste revelou um gargalo: a busca de e-mail parecido compara par a par e levava **86 s** com 42 mil alunos. Um corte barato (limite superior da similaridade, sem mudar o resultado, com teste) e um cache no nome da oferta baixaram para ~7,7 s. Ainda cresce mais que linear: acima disso, o caminho é indexar os e-mails (por exemplo, por trigramas no PostgreSQL).
- **Concorrência:** o mesmo aviso enviado 10 vezes ao mesmo tempo grava uma venda só (`id_venda` é chave primária com `ON CONFLICT`; há teste). Duas pessoas aplicando a mesma ação ao mesmo tempo não quebram nada (as operações são idempotentes), mas a auditoria pode registrar duas vezes: em produção, trava por ação.
- **Feito para um processo só:** a atividade da IA, os caches e o aquecimento do modelo vivem na memória do servidor. Com vários workers, cada um teria o seu.
- **O que muda em produção:** PostgreSQL com migrações; avisos numa fila, processados de forma assíncrona e com assinatura HMAC; conciliação incremental (só o que mudou desde o último aviso) em vez de recalcular tudo; autenticação e papéis na API; e a mesma suíte de regras rodando contra uma cópia anonimizada dos dados reais antes de ligar.
- A interface tem teste de ponta a ponta em 390 e 1366 px; 900 e 1920 px foram conferidos à mão. "Texto cortado" (reticências, sobreposição) não é verificado automaticamente.

## Licença
MIT.
