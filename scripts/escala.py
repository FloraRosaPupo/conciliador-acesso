"""Cenário sintético no tamanho da SpeakJourney, para medir a conciliação fora dos 12 alunos dos anexos.

Uso:
  python scripts/escala.py               # 4.200 alunos (tamanho do enunciado) e 42.000 (10x)
  python scripts/escala.py --alunos 10000

Os dados são GERADOS, não reais: alunos em dia, com anomalias plantadas em quantidade conhecida
(1% cada tipo). O teste tests/test_escala.py confere que a regra acha exatamente as plantadas.
"""

from __future__ import annotations

import argparse
import random
import sys
import time
from collections import Counter
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app import rules

HOJE = "2026-12-03"


def _dia(d: date) -> str:
    return d.isoformat()


def gerar(n_alunos: int = 4200, seed: int = 42) -> tuple[list[dict], list[dict], list[dict], Counter]:
    """Devolve (ofertas, vendas, membros, ações esperadas por tipo)."""
    rng = random.Random(seed)
    hoje = date.fromisoformat(HOJE)
    k = max(1, n_alunos // 100)  # 1% dos alunos por tipo de anomalia
    ofertas = [{"codigo": "Programa Anual", "preco": "R$ 1.497 à vista", "grupo": "Alunos", "meses": 12},
               {"codigo": "Programa Anual 12x", "preco": "12x de R$ 124,75", "grupo": "Alunos", "meses": 12}]
    vendas: list[dict] = []
    membros: list[dict] = []

    def compra_vigente() -> date:  # entre ~11 meses e 2 semanas atrás
        return hoje - timedelta(days=rng.randint(14, 350))

    def venda(i: int, email: str, data: date, status: str = "aprovada", oferta: str | None = None, sufixo: str = "") -> None:
        vendas.append({"id_venda": f"V{i:06d}{sufixo}", "email": email, "plataforma": rng.choice("ABC"),
                       "oferta": oferta or rng.choice(["Programa Anual", "Programa Anual 12x"]),
                       "data_compra": _dia(data), "status": status, "nome": None})

    def membro(email: str, entrou: date, grupos: str = "Alunos", dias_sem_acesso: int | None = None) -> None:
        ultimo = hoje - timedelta(days=rng.randint(0, 9) if dias_sem_acesso is None else dias_sem_acesso)
        membros.append({"email": email, "nome": None, "email_venda": None, "grupos": grupos, "nivel": "Básico",
                        "entrou_em": _dia(entrou), "ultimo_acesso": _dia(ultimo)})

    for i in range(n_alunos):
        email = f"aluno{i:06d}@exemplo.com"
        faixa = i // k
        data = compra_vigente()
        if faixa == 0:  # pagou e não tem acesso
            venda(i, f"novo{i:06d}@compra.com.br", data)
        elif faixa == 1:  # reembolsado e continua dentro
            venda(i, email, data, status="reembolsada")
            membro(email, data)
        elif faixa == 2:  # acesso vencido e continua dentro
            antiga = hoje - timedelta(days=rng.randint(400, 600))
            venda(i, email, antiga)
            membro(email, antiga)
        elif faixa == 3:  # comprou com um e-mail, entrou com outro
            venda(i, email, data)
            membro(f"aluno{i:06d}.trabalho@exemplo.com", data)
        elif faixa == 4:  # membro sem venda (cortesia, equipe ou indevido)
            membro(f"cortesia{i:06d}@escola.com.br", data)
        elif faixa == 5:  # em risco: 15 dias sem acessar
            venda(i, email, data)
            membro(email, data, dias_sem_acesso=15)
        elif faixa == 6:  # pagou uma oferta que não está na planilha
            venda(i, f"jan{i:06d}@compra.com.br", data, oferta="Oferta Janeiro")
        elif faixa == 7:  # comprou duas vezes em 10 dias
            primeira = hoje - timedelta(days=rng.randint(20, 300))
            venda(i, email, primeira)
            venda(i, email, primeira + timedelta(days=10), sufixo="b")
            membro(email, primeira)
        elif faixa == 8:  # está na comunidade, mas no grupo errado
            venda(i, email, data)
            membro(email, data, grupos="Visitantes")
        else:  # em dia: não deve gerar ação
            venda(i, email, data)
            membro(email, data)

    esperado = Counter({"liberar": 2 * k, "remover": 2 * k, "vincular_email": k, "revisar": 2 * k,
                        "risco": k, "liberar_bloqueado": k, "cadastrar_oferta": 1})
    return ofertas, vendas, membros, esperado


def medir(n_alunos: int) -> dict:
    ofertas, vendas, membros, esperado = gerar(n_alunos)
    inicio = time.perf_counter()
    acoes = rules.conciliar(ofertas, vendas, membros, HOJE)
    segundos = time.perf_counter() - inicio
    achado = Counter(a["tipo"] for a in acoes)
    return {"alunos": n_alunos, "vendas": len(vendas), "membros": len(membros), "acoes": len(acoes),
            "segundos": round(segundos, 3), "confere": achado == esperado}


def main() -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--alunos", type=int, nargs="*", default=[4200, 42000])
    args = p.parse_args()
    print("| Alunos | Vendas | Membros | Ações | Tempo da conciliação | Achou exatamente as plantadas |")
    print("|---|---|---|---|---|---|")
    ok = True
    for n in args.alunos:
        r = medir(n)
        ok &= r["confere"]
        print(f"| {r['alunos']:,} | {r['vendas']:,} | {r['membros']:,} | {r['acoes']:,} | {r['segundos']} s "
              f"| {'sim' if r['confere'] else 'NÃO'} |".replace(",", "."))
    print("\n> Dados gerados (não reais), 1% de anomalia por tipo. Uma execução, nesta máquina, só CPU.")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
