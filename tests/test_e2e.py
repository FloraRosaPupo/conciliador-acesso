"""Ponta a ponta: o servidor de verdade, num navegador de verdade (Chromium headless).

Pega o tipo de bug que os testes de HTML não pegavam e que só apareceu no vídeo e na revisão:
"[object Object]" na tela, layout passando da borda, seção que não trocava, erro de JavaScript.

Roda à parte: pytest -m e2e (precisa de requirements-dev.txt e de: python -m playwright install chromium).
Sem modelo: LLM_PROVIDER=nenhum, banco temporário.
"""

import os
import socket
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

import pytest

pytestmark = pytest.mark.e2e
sync_api = pytest.importorskip("playwright.sync_api")

RAIZ = Path(__file__).resolve().parent.parent
SECOES = ["visao", "avisos", "ficha", "suporte", "nivel", "metricas", "sobre"]
LARGURAS = [390, 1366]  # celular e notebook
TEXTO_QUEBRADO = ["[object Object]", "undefined", "NaN"]


def _porta_livre() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


@pytest.fixture(scope="module")
def servidor(tmp_path_factory):
    porta = _porta_livre()
    env = {**os.environ, "LLM_PROVIDER": "nenhum", "CONCILIADOR_PRECALCULAR": "0", "DATA_REFERENCIA": "2026-12-03",
           "CONCILIADOR_DB": str(tmp_path_factory.mktemp("e2e") / "e2e.sqlite")}
    proc = subprocess.Popen([sys.executable, "-m", "uvicorn", "app.main:app", "--port", str(porta)],
                            cwd=RAIZ, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    url = f"http://127.0.0.1:{porta}"
    for _ in range(100):
        try:
            urllib.request.urlopen(url + "/api/llm/status", timeout=1)
            break
        except OSError:
            time.sleep(0.2)
    else:
        proc.kill()
        pytest.fail("servidor não subiu")
    yield url
    proc.terminate()
    proc.wait(timeout=10)


@pytest.fixture(scope="module")
def navegador():
    with sync_api.sync_playwright() as p:
        b = p.chromium.launch()
        yield b
        b.close()


@pytest.fixture
def pagina(navegador, servidor):
    erros: list[str] = []
    pg = navegador.new_page()
    pg.on("pageerror", lambda e: erros.append(f"JS: {e}"))
    # 4xx é resposta esperada (ex.: a recusa 409 da Elisa) e o navegador a loga como "Failed to load resource";
    # o que vale como erro é JavaScript quebrado, outro erro de console ou o servidor respondendo 5xx
    pg.on("console", lambda m: erros.append(f"console: {m.text}")
          if m.type == "error" and not m.text.startswith("Failed to load resource") else None)
    pg.on("response", lambda r: erros.append(f"HTTP {r.status}: {r.url}") if r.status >= 500 else None)
    pg.erros = erros
    urllib.request.urlopen(urllib.request.Request(servidor + "/api/reset", data=b"{}", method="POST",
                                                  headers={"Content-Type": "application/json"}))
    yield pg
    pg.close()


def _secao_visivel(pg, secao: str):
    return pg.locator(f'section[data-secao="{secao}"]')


@pytest.mark.parametrize("largura", LARGURAS)
def test_todas_as_secoes_abrem_sem_erro_texto_quebrado_ou_rolagem_lateral(pagina, servidor, largura):
    pagina.set_viewport_size({"width": largura, "height": 900})
    pagina.goto(servidor + "/#visao")
    pagina.wait_for_selector("#acoes .acao")
    for secao in SECOES:
        pagina.evaluate(f"location.hash = '#{secao}'")  # troca de seção sem recarregar (como o menu)
        sec = _secao_visivel(pagina, secao)
        sec.wait_for(state="visible")
        if secao == "metricas":  # a primeira conta leva alguns segundos
            pagina.wait_for_function("!document.querySelector('#met-tabela').textContent.includes('Calculando')",
                                     timeout=120000)  # máquina ocupada (ex.: modelo rodando) deixa mais lento
        pagina.wait_for_load_state("networkidle")
        texto = sec.inner_text()
        for ruim in TEXTO_QUEBRADO:
            assert ruim not in texto, f"'{ruim}' na seção {secao} em {largura}px"
        sobra = pagina.evaluate("document.documentElement.scrollWidth - document.documentElement.clientWidth")
        assert sobra <= 1, f"rolagem lateral de {sobra}px na seção {secao} em {largura}px"
    assert not pagina.erros, pagina.erros


def test_fluxo_da_elisa_recusa_cadastra_a_oferta_e_libera(pagina, servidor):
    pagina.set_viewport_size({"width": 1366, "height": 900})
    pagina.goto(servidor + "/#visao")
    bloqueada = pagina.locator('[data-aplicar="liberar_bloqueado:V005"]')
    bloqueada.wait_for()

    # o servidor recalcula: liberar_bloqueado nunca passa direto
    bloqueada.click()
    msg = pagina.locator('.acao:has([data-aplicar="liberar_bloqueado:V005"]) .msg-acao.erro')
    msg.wait_for()
    assert msg.inner_text().strip()

    pagina.locator('[data-aplicar="cadastrar_oferta:Oferta Janeiro"]').click()
    liberar = pagina.locator('[data-aplicar="liberar:V005"]')
    liberar.wait_for(timeout=10000)  # depois do cadastro, a ação muda de tipo
    liberar.click()
    pagina.wait_for_selector('.acao.feita:has([data-aplicar="liberar:V005"])')

    auditoria = pagina.locator("#auditoria")
    pagina.wait_for_function("document.querySelector('#auditoria').innerText.includes('V005')")
    assert "recusada" in auditoria.inner_text() and "aplicada" in auditoria.inner_text()
    assert not pagina.erros, pagina.erros


def test_kpis_batem_com_os_anexos(pagina, servidor):
    pagina.goto(servidor + "/#visao")
    pagina.wait_for_selector("#acoes .acao")
    pagina.wait_for_function("document.querySelector('#k-pag').textContent.trim() !== ''")
    assert [pagina.inner_text(s).strip() for s in ("#k-pag", "#k-ind", "#k-of", "#k-risco")] == ["4", "3", "1", "2"]
