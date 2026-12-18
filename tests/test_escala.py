"""Escala e concorrência: a regra continua certa e rápida fora dos 12 alunos dos anexos."""

import random
import threading
import time
from collections import Counter

from app import db, main, rules
from scripts import escala
from tests.conftest import AVISO_A_ANEXO


def test_cenario_do_tamanho_da_speakjourney_acha_exatamente_as_anomalias_plantadas():
    ofertas, vendas, membros, esperado = escala.gerar(4200)
    inicio = time.perf_counter()
    acoes = rules.conciliar(ofertas, vendas, membros, escala.HOJE)
    segundos = time.perf_counter() - inicio
    assert Counter(a["tipo"] for a in acoes) == esperado
    assert segundos < 5  # ~0,2 s nesta máquina; folga para a CI


def test_corte_barato_nunca_descarta_um_par_parecido():
    # o corte só pode pular pares que nunca chegariam a 0,8; conferido em pares reais e aleatórios
    rng = random.Random(7)
    letras = "abcdefghij.0123456789"
    pares = [("gabi.costa@exemplo.com", "gabi.costa.trabalho@exemplo.com")]
    for _ in range(3000):
        a = "".join(rng.choices(letras, k=rng.randint(5, 15))) + "@exemplo.com"
        b = a[: rng.randint(0, len(a))] + "".join(rng.choices(letras, k=rng.randint(0, 8))) + "@exemplo.com"
        pares.append((a, b))
    for a, b in pares:
        if rules.similaridade(a, b) >= rules.LIMIAR_SIMILARIDADE:
            assert rules.pode_ser_parecido(rules.perfil(a), rules.perfil(b)), (a, b)


def test_aviso_repetido_ao_mesmo_tempo_grava_uma_venda(cliente):
    # a plataforma reenvia o aviso enquanto o primeiro ainda está sendo gravado
    evento = rules.parse_aviso(AVISO_A_ANEXO)["evento"]
    erros = []

    def enviar():
        try:
            main._gravar_evento(evento, "A", "regra")
        except Exception as exc:  # o teste quer ver qualquer falha
            erros.append(exc)

    threads = [threading.Thread(target=enviar) for _ in range(10)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert not erros
    assert [v["id_venda"] for v in db.load()["vendas"]].count(evento["id_venda"]) == 1
