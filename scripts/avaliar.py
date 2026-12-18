"""Gate de métricas da classificação de suporte.

Uso:
  python scripts/avaliar.py                 # palavras-chave (gate) + TF-IDF (informativo)
  python scripts/avaliar.py --llm           # também mede o modelo local e salva docs/entrega/avaliacao_llm.json
  python scripts/avaliar.py --llm --modelo qwen2.5:7b

Na CI o gate roda sobre as palavras-chave (determinístico, sem modelo). Falha (exit 1) se uma meta cair.
Escreve a tabela no resumo do job quando GITHUB_STEP_SUMMARY existe.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app import avaliacao, llm


def linha(nome: str, r: dict) -> str:
    falhas = avaliacao.checar_metas(r)
    lat = f"{r['latencia_media_ms']} ms" if r.get("latencia_media_ms") is not None else "–"
    lo, hi = r["acuracia_ic95"]
    return (f"| {nome} | {r['acuracia']:.1%} | {lo:.0%}–{hi:.0%} | {r['recall_financeiro_pessoa']:.0%} | {r['erros_no_agente']} "
            f"| {r['taxa_automacao']:.0%} | {lat} | {'sim' if not falhas else 'não: ' + '; '.join(falhas)} |")


def main() -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--llm", action="store_true", help="mede também o modelo local (Ollama)")
    p.add_argument("--modelo", help="modelo do Ollama (padrão: LLM_MODELO_TRIAGEM)")
    args = p.parse_args()

    if not args.llm:
        os.environ["LLM_PROVIDER"] = "nenhum"

    resultados = {"Palavras-chave (gate)": avaliacao.avaliar("palavras"),
                  "TF-IDF + reg. logística (leave-one-out)": avaliacao.avaliar("classico")}

    if args.llm:
        if args.modelo:
            os.environ["LLM_MODELO_TRIAGEM"] = args.modelo
        if not llm.disponivel():
            print(f"Ollama indisponível (modelo {llm.modelo_triagem()}).", file=sys.stderr)
            return 2
        try:  # aquecimento: carrega o modelo na memória para a latência não incluir o carregamento
            llm.classificar("teste")
        except llm.LLMIndisponivel as exc:
            print(f"Aquecimento falhou: {exc}", file=sys.stderr)
        r = avaliacao.avaliar("llm")
        r["medido_em"] = date.today().isoformat()
        r["observacao"] = ("Medido na máquina da candidata (CPU/GPU local). Latência inclui o filtro de risco, "
                           "que não chama o modelo. Conjunto inventado.")
        resultados[f"LLM local ({r.get('modelo')})"] = r
        avaliacao.RESULTADO_LLM.parent.mkdir(parents=True, exist_ok=True)
        destino = avaliacao.RESULTADO_LLM
        medido = llm.modelo_triagem()
        if medido != "qwen2.5:1.5b":  # um arquivo por modelo; o 1.5b mantém o nome original
            destino = destino.with_name(f"avaliacao_llm_{medido.replace(':', '_')}.json")
        destino.write_text(json.dumps(r, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"Resultado do LLM salvo em {destino}")

    tabela = [
        "## Avaliação da classificação de suporte",
        "",
        "> Conjunto de 30 mensagens **inventadas**. Metas são hipóteses iniciais.",
        "",
        "| Abordagem | Acurácia | IC 95% | Financeiro → pessoa | Erros no agente | Automação | Latência média | Passa no gate |",
        "|---|---|---|---|---|---|---|---|",
        *[linha(n, r) for n, r in resultados.items()],
        "",
        f"> IC 95% pelo método de Wilson, n = {resultados['Palavras-chave (gate)']['n']}. Com 90% de acerto, medir com "
        f"±5 pontos exigiria {avaliacao.amostra_para_margem(0.9, 0.05)} mensagens; com ±3 pontos, "
        f"{avaliacao.amostra_para_margem(0.9, 0.03)}.",
        "",
    ]
    texto = "\n".join(tabela)
    print(texto)
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as f:
            f.write(texto + "\n")

    falhas = avaliacao.checar_metas(resultados["Palavras-chave (gate)"])
    if falhas:
        print("GATE FALHOU: " + "; ".join(falhas), file=sys.stderr)
        return 1
    print("Gate OK.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
