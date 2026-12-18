"""Avaliação do classificador de suporte.

O conjunto abaixo é INVENTADO e rotulado pelo autor do protótipo. Serve para mostrar o método
(precisão, recall, matriz de confusão, taxa de automação e erros que chegam ao agente).
Números reais exigem mensagens reais rotuladas por uma pessoa da operação.
"""
from __future__ import annotations

from collections import Counter

from . import llm

CATEGORIAS = llm.CATEGORIAS  # acesso, aula, nivel, financeiro, conteudo, outros
LIMIAR_AGENTE = 0.7

# (mensagem, categoria correta segundo o rótulo)
CONJUNTO = [
    ("Paguei ontem e não consigo entrar no grupo dos alunos", "acesso"),
    ("O link da aula de hoje não abre para mim", "acesso"),
    ("Esqueci minha senha e não recebo o e-mail de recuperação", "acesso"),
    ("Não consigo entrar na comunidade com meu e-mail novo", "acesso"),
    ("O link do grupo expirou", "acesso"),
    ("Minha conta foi bloqueada depois do pagamento", "acesso"),
    ("Quero cancelar minha assinatura", "financeiro"),
    ("Quero reembolso, não estou conseguindo acompanhar", "financeiro"),
    ("Meu boleto da parcela 3 veio com valor diferente", "financeiro"),
    ("Cobraram duas vezes no meu cartão", "financeiro"),
    ("Pode me mandar a segunda via da fatura?", "financeiro"),
    ("Não consigo pagar a parcela deste mês, podemos conversar", "financeiro"),
    ("Vocês dão aula no sábado de manhã?", "aula"),
    ("Perdi a aula ao vivo de ontem, tem gravação?", "aula"),
    ("O professor da minha turma mudou de horário?", "aula"),
    ("Quero mudar o horário da minha aula de quinta", "aula"),
    ("Quero trocar de professor", "aula"),
    ("Entrei na aula mas o áudio não funciona e o professor não me ouve", "aula"),
    ("Acho que sou nível intermediário, posso fazer a avaliação?", "nivel"),
    ("Quero saber qual é meu nível atual", "nivel"),
    ("As aulas estão muito fáceis pra mim, dá pra subir de turma?", "nivel"),
    ("Não sei se meu nível é básico ou avançado, pode me avaliar?", "nivel"),
    ("Os exercícios da semana 4 não abrem no site", "conteudo"),
    ("Tem material extra de gramática?", "conteudo"),
    ("O vídeo da lição 7 está com som ruim", "conteudo"),
    ("Quero o material da apostila nova", "conteudo"),
    ("Não entendo o exercício da aula de hoje", "conteudo"),
    ("Vocês têm app para celular?", "outros"),
    ("Qual o endereço da escola?", "outros"),
    ("Quero indicar um amigo, tem desconto?", "outros"),
]


def classificar(texto: str) -> dict:
    """O mesmo pipeline da caixa: filtro de risco, depois classificação, depois regra de destino."""
    if llm.RISCO.search(texto):
        r = {"categoria": "financeiro", "confianca": 1.0, "origem": "regra_risco"}
    else:
        r = (llm.classify_message(texto) if llm.available() else None) or llm.classify_fallback(texto)
    destino = "humano" if r["categoria"] == "financeiro" or r["confianca"] < LIMIAR_AGENTE else "agente"
    return {**r, "destino": destino}


def avaliar() -> dict:
    linhas = []
    for texto, certo in CONJUNTO:
        p = classificar(texto)
        linhas.append({"mensagem": texto, "certo": certo, "previsto": p["categoria"],
                       "destino": p["destino"], "origem": p["origem"], "acertou": p["categoria"] == certo})

    n = len(linhas)
    acertos = sum(1 for l in linhas if l["acertou"])
    matriz = {c: {d: 0 for d in CATEGORIAS} for c in CATEGORIAS}
    for l in linhas:
        matriz[l["certo"]][l["previsto"]] += 1

    por_cat = []
    for c in CATEGORIAS:
        tp = matriz[c][c]
        prevista = sum(matriz[r][c] for r in CATEGORIAS)
        real = sum(matriz[c].values())
        prec = tp / prevista if prevista else None
        rec = tp / real if real else None
        f1 = (2 * prec * rec / (prec + rec)) if prec and rec else None
        por_cat.append({"categoria": c, "real": real, "prevista": prevista, "precisao": prec, "recall": rec, "f1": f1})

    financeiros = [l for l in linhas if l["certo"] == "financeiro"]
    fin_humano = sum(1 for l in financeiros if l["destino"] == "humano")
    agente = [l for l in linhas if l["destino"] == "agente"]
    erros_agente = [l for l in agente if not l["acertou"]]

    return {
        "n": n,
        "acuracia": acertos / n,
        "recall_financeiro_humano": fin_humano / len(financeiros) if financeiros else None,
        "automacao": len(agente) / n,
        "erros_no_agente": len(erros_agente),
        "por_categoria": por_cat,
        "matriz": matriz,
        "erros": [l for l in linhas if not l["acertou"]],
        "origens": dict(Counter(l["origem"] for l in linhas)),
        "classificador": "modelo" if llm.available() else "plano B por palavras-chave",
        "limiar_agente": LIMIAR_AGENTE,
    }
