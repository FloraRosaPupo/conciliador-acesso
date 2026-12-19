# Mapa de 1 página: onde cada fluxo trava e o que fazer

**Princípio.** A IA lê textos (mensagens, avisos em formato novo); as regras do sistema decidem (quem tem acesso, reembolso, para onde vai cada mensagem). Nada é aplicado sem o clique de uma pessoa.

| Fluxo | Onde trava e por quê | O que proponho | Impacto | Complexidade |
|---|---|---|---|---|
| **1. Compra → acesso** | A "Oferta Janeiro" foi vendida, mas não está na planilha: 3 alunos pagaram e estão sem acesso. Aluno compra com um e-mail e entra na comunidade com outro. Reembolsados e vencidos continuam dentro. **Por quê:** vendas, planilha de ofertas e comunidade são três listas separadas, atualizadas à mão, e ninguém confere as três juntas; cada plataforma ainda avisa a venda num formato. | Um conferidor diário que cruza vendas, planilha e comunidade e diz o que fazer com cada aluno, com o motivo. Uma pessoa aprova, e tudo fica registrado. | **Alto**: 31% do suporte é acesso ou grupo errado. Quem pagou fica de fora; quem não pagou fica dentro. | **Baixa a média**: regras simples; o trabalho maior é ligar as plataformas. |
| **2. Suporte** | Respostas prontas, primeira resposta em 9 h (mais de 24 h nos picos), 19% são dúvidas de aula ao vivo. **Por quê:** para responder, a equipe consulta 3 sistemas, e boa parte das conversas nasce de erro de acesso do fluxo 1. | Uma ficha única do aluno. A IA separa as mensagens por assunto (dinheiro vai sempre para uma pessoa) e sugere a resposta; uma pessoa aprova. | **Alto**, depois do fluxo 1: o que sobra são perguntas com resposta conhecida. | **Média**: precisa de mensagens reais para ajustar. |
| **3. Nível** | Todo aluno entra no Básico, a fila de avaliação leva 3 semanas e 60% nunca foram avaliados. Quem falta às aulas no 1º mês quase não renova. **Por quê:** o nível só sai de uma conversa com professor, o recurso mais escasso da escola. | A IA lê a autoavaliação no dia da compra e sugere o nível; o professor confirma na primeira aula. Aviso para quem não está acessando. | **Médio a alto**: ajuda a renovação, mas o efeito demora. | **Média**: precisa comparar com a avaliação do professor. |

Impacto e complexidade são estimativas minhas, não medições.

## Ordem e por quê
1. **Compra → acesso** (é o protótipo): maior volume, causa clara, e os outros fluxos dependem de o acesso estar certo.
2. **Nível e aviso de risco**: barato, e acaba com a fila de 3 semanas.
3. **Suporte com IA**: rende mais depois que o fluxo 1 diminuir as reclamações de acesso.
4. **Atendente automático**: só depois de 2 a 4 semanas rodando em paralelo com mensagens reais, sem responder aluno.

## Como saber se deu certo
Acompanhar estes números antes e depois de cada etapa. O ponto de partida é o do desafio; não há meta inventada.

| Fluxo | O que medir | Hoje |
|---|---|---|
| Compra → acesso | % das conversas de suporte sobre acesso ou grupo errado; alunos pagantes sem acesso | 31% das conversas |
| Suporte | tempo até a primeira resposta | 9 h em média |
| Nível | % de alunos sem nível avaliado; espera na fila | 60%; 3 semanas |

Referências, modelos, medições, custo e viabilidade sem placa de vídeo: ver `relato.md`.
