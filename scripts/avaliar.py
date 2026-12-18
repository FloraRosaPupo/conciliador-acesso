"""Avaliador de CI: roda o classificador sobre o conjunto rotulado e aplica as metas.

Falha o job (exit 1) se alguma meta não for atingida. As metas são hipóteses iniciais;
devem ser revisadas quando houver conjunto real rotulado.
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from app import avaliacao  # noqa: E402

r = avaliacao.avaliar()

# (nome, valor, condição, texto da condição)
METAS = [
    ("Acurácia", r["acuracia"], r["acuracia"] >= 0.85, ">= 85%"),
    ("Financeiro que vai para pessoa", r["recall_financeiro_humano"],
     r["recall_financeiro_humano"] == 1.0, "= 100%"),
    ("Erros que chegam ao agente", r["erros_no_agente"], r["erros_no_agente"] == 0, "= 0"),
]


def fmt(v):
    if isinstance(v, float):
        return f"{v:.0%}"
    return str(v)


linhas = ["| Meta | Valor | Exigido | Resultado |", "|---|---|---|---|"]
falhou = False
for nome, valor, ok, exigido in METAS:
    linhas.append(f"| {nome} | {fmt(valor)} | {exigido} | {'✅' if ok else '❌'} |")
    falhou = falhou or not ok

cabecalho = (f"Classificador: **{r['classificador']}** · conjunto de {r['n']} mensagens "
               "inventadas e rotuladas pelo autor (não é resultado real).")
resumo = "\n".join(["## Avaliação do classificador", cabecalho, "", *linhas, ""])

print(resumo)
for e in r["erros"]:
    print(f"erro: rótulo {e['certo']}, previsto {e['previsto']}: {e['mensagem']}")

if os.environ.get("GITHUB_STEP_SUMMARY"):
    with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as f:
        f.write(resumo + "\n")

sys.exit(1 if falhou else 0)
