"""O SDD não pode ficar para trás: todo teste tem critério de aceite, e todo critério tem verificação.

Regressão: em 18/12/2026, 31 testes (cerca de 30%) estavam sem critério de aceite, porque as mudanças da
tarde vieram de feedback e bugs, e a especificação não foi atualizada depois.
"""

import re
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
RASTRO = (RAIZ / "docs" / "rastreabilidade.md").read_text(encoding="utf-8")
SPECS = " ".join(p.read_text(encoding="utf-8") for p in (RAIZ / "docs" / "specs").glob("*.md"))


def _testes_do_projeto() -> set[str]:
    nomes = set()
    for arq in (RAIZ / "tests").glob("test_*.py"):
        nomes |= set(re.findall(r"^def (test_[a-z0-9_]+)", arq.read_text(encoding="utf-8"), re.M))
    return nomes


def test_todo_teste_esta_na_rastreabilidade():
    citados = set(re.findall(r"\btest_[a-z0-9_]+", RASTRO))
    sem_ca = sorted(_testes_do_projeto() - citados - {"test_todo_teste_esta_na_rastreabilidade",
                                                         "test_todo_teste_citado_existe",
                                                         "test_todo_ca_das_specs_tem_verificacao"})
    assert not sem_ca, f"testes sem critério de aceite em docs/rastreabilidade.md: {sem_ca}"


def test_todo_teste_citado_existe():
    arquivos = {p.stem for p in (RAIZ / "tests").glob("test_*.py")}
    citados = set(re.findall(r"\btest_[a-z0-9_]+", RASTRO)) - arquivos
    inexistentes = sorted(citados - _testes_do_projeto())
    assert not inexistentes, f"a rastreabilidade cita testes que não existem: {inexistentes}"


def test_todo_ca_das_specs_tem_verificacao():
    nas_specs = set(re.findall(r"\bCA-[A-Z]\d+\b", SPECS))
    no_rastro = set(re.findall(r"\bCA-[A-Z]\d+\b", RASTRO))
    assert nas_specs == no_rastro, f"só nas specs: {sorted(nas_specs - no_rastro)}; só no rastro: {sorted(no_rastro - nas_specs)}"
