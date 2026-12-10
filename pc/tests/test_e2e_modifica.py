"""Prova nel browser (Chromium vero) della modalità Modifica, della guida e della stampa.

Si avvia con `python -m pytest -q -m e2e` (nella suite veloce viene saltata).
Usa la canzone sintetica di test_e2e_interfaccia.py; gli screenshot vanno fuori
dal repository (cartella LEGGIO_SCREENSHOT, altrimenti la cartella temporanea del test).
"""
import json
import os
from pathlib import Path

import pytest

from test_e2e_interfaccia import CHROMIUM, GUIDA_VISTA, server  # noqa: F401  (fixture)

pytestmark = pytest.mark.e2e


def _browser(p):
    if not Path(CHROMIUM).exists():
        pytest.skip("Chromium non trovato")
    return p.chromium.launch(executable_path=CHROMIUM,
                             args=["--autoplay-policy=no-user-gesture-required"])


def _fuori(tmp_path) -> Path:
    d = Path(os.environ.get("LEGGIO_SCREENSHOT", tmp_path / "schermate"))
    d.mkdir(parents=True, exist_ok=True)
    return d


def test_guida_iniziale_si_vede_una_volta_e_si_rivede(server, tmp_path):  # noqa: F811
    sync = pytest.importorskip("playwright.sync_api")
    fuori = _fuori(tmp_path)
    with sync.sync_playwright() as p:
        browser = _browser(p)
        ctx = browser.new_context(viewport={"width": 1180, "height": 820})
        pag = ctx.new_page()
        errori = []
        pag.on("pageerror", lambda e: errori.append(str(e)))
        pag.goto(server + "/")
        pag.wait_for_selector(".guida .fumetto")
        assert "Benvenuto" in pag.inner_text(".fumetto h2")
        pag.screenshot(path=str(fuori / "guida-libreria.png"))
        for _ in range(5):
            if pag.locator(".guida").count() == 0:
                break
            pag.click(".fumetto .tasto.primario")
        assert pag.locator(".guida").count() == 0
        pag.reload()
        pag.wait_for_selector(".canzone .titolo")
        assert pag.locator(".guida").count() == 0  # già vista

        # Suona: la sua guida parte da sola; «Salta» la chiude
        pag.click(".canzone .apri")
        pag.wait_for_selector(".guida .fumetto")
        pag.click(".fumetto .tasto.primario")  # passo 2: lo strumento è evidenziato
        assert pag.locator(".evidenziato-guida").count() == 1
        pag.screenshot(path=str(fuori / "guida-suona.png"))
        pag.click(".fumetto >> text=Salta")
        assert pag.locator(".guida, .evidenziato-guida").count() == 0
        # si rivede dal menu ⋯
        pag.click(".apri-altro")
        pag.click(".menu-altro >> text=Guida")
        pag.wait_for_selector(".guida .fumetto")
        pag.keyboard.press("Escape")
        assert pag.locator(".guida").count() == 0
        assert errori == []
        browser.close()


def test_modifica_accordi_testo_e_spartito(server, tmp_path):  # noqa: F811
    sync = pytest.importorskip("playwright.sync_api")
    fuori = _fuori(tmp_path)
    with sync.sync_playwright() as p:
        browser = _browser(p)
        ctx = browser.new_context(viewport={"width": 1180, "height": 820}, device_scale_factor=2)
        ctx.add_init_script(GUIDA_VISTA)
        ctx.add_init_script("localStorage.setItem('leggio.strumento', 'concert');"
                            "localStorage.setItem('leggio.modalita', 'spartito');")
        pag = ctx.new_page()
        errori = []
        pag.on("pageerror", lambda e: errori.append(str(e)))
        pag.goto(server + "/#/suona/prova-finta")
        pag.wait_for_selector(".riga .accordo", state="attached")  # con «Spartito» il testo è nascosto
        pag.wait_for_function("!document.querySelector('.apri-mixer').disabled")

        # entra in Modifica: con «Spartito» il testo torna visibile (Entrambi)
        pag.click(".apri-altro")
        pag.click(".menu-altro >> text=Modifica accordi e testo")
        pag.wait_for_selector(".pannello-modifica:not([hidden])")
        assert pag.get_attribute(".corpo", "data-modalita") == "entrambi"
        pag.wait_for_function("document.querySelector('.valore-ottava').textContent.includes('auto')")
        pag.screenshot(path=str(fuori / "modifica-pannello.png"))

        # accordo nuovo su «piccola» (riga 0, parola 2): Em
        pag.click('.parola[data-riga="0"][data-parola="2"]')
        pag.wait_for_selector(".finestra")
        pag.click(".griglia-accordi.radici >> text=\"E\"")
        pag.click(".griglia-accordi.tipi >> text=minore")
        assert pag.inner_text(".anteprima-accordo") == "Nuovo: Em"
        pag.screenshot(path=str(fuori / "modifica-accordo.png"))
        pag.click(".finestra .piede-finestra >> text=Salva")
        pag.wait_for_selector(".finestra", state="detached")
        pag.wait_for_selector('.parola[data-riga="0"][data-parola="2"] .accordo')
        assert pag.inner_text('.parola[data-riga="0"][data-parola="2"] .accordo') == "Em"

        # sposta Em sulla parola 1 della stessa riga
        pag.click('.parola[data-riga="0"][data-parola="2"]')
        pag.click(".finestra >> text=Sposta")
        assert "Tocca la parola" in pag.inner_text(".guida-modifica")
        pag.click('.parola[data-riga="0"][data-parola="1"]')
        pag.wait_for_selector('.parola[data-riga="0"][data-parola="1"] .accordo')
        assert pag.locator('.parola[data-riga="0"][data-parola="2"] .accordo').count() == 0

        # testo della riga 1
        pag.click('.parola[data-riga="1"][data-parola="0"]')
        pag.click(".finestra >> text=Modifica il testo della riga")
        pag.fill(".casella-testo", "sotto il cielo")
        pag.click(".finestra .piede-finestra >> text=Salva")
        pag.wait_for_selector(".finestra", state="detached")
        pag.wait_for_function(
            "document.querySelector('.riga:nth-child(2)').textContent.includes('cielo')")

        # griglia 1/16 e ottava +1
        pag.click(".pannello-modifica >> text=1/16")
        pag.wait_for_function(
            "document.querySelector('.pannello-modifica [aria-label=\"Griglia in semicrome\"]')"
            ".getAttribute('aria-pressed') === 'true'")
        pag.click('[aria-label="Spartito un\'ottava sopra"]')
        pag.wait_for_function("document.querySelector('.valore-ottava').textContent === '+1'")
        pag.wait_for_selector(".spartito-foglio svg")
        pag.screenshot(path=str(fuori / "modifica-fatta.png"))

        song = json.loads(pag.evaluate("fetch('/api/canzoni/prova-finta').then(r => r.text())"))
        assert song["modificata"] is True and song["griglia"] == 16
        assert song["ottave"] == {"concert": 1}
        assert song["righe"][0]["accordi"] == {"0": "C", "1": "Em"}
        assert [p["testo"] for p in song["righe"][1]["parole"]] == ["sotto", "il", "cielo"]

        # errore in italiano: riga vuota (resta la finestra)
        pag.click('.parola[data-riga="1"][data-parola="0"]')
        pag.click(".finestra >> text=Modifica il testo della riga")
        pag.fill(".casella-testo", "   ")
        pag.click(".finestra .piede-finestra >> text=Salva")
        assert pag.inner_text(".avviso") == "La riga non può restare vuota"
        pag.keyboard.press("Escape")

        # torna all'originale
        pag.click(".pannello-modifica >> text=Torna all'originale")
        pag.click(".finestra >> text=Sì, torna all'originale")
        pag.wait_for_selector(".finestra", state="detached")
        pag.wait_for_function("!document.querySelector('.riga:nth-child(2)').textContent.includes('cielo')")
        assert pag.is_disabled(".pannello-modifica >> text=Torna all'originale")

        pag.click(".fine-modifica")
        assert pag.is_hidden(".pannello-modifica")
        assert pag.get_attribute(".corpo", "data-modalita") == "spartito"
        assert errori == []
        browser.close()


def test_modifica_sul_telefono_e_in_mib(server, tmp_path):  # noqa: F811
    sync = pytest.importorskip("playwright.sync_api")
    fuori = _fuori(tmp_path)
    with sync.sync_playwright() as p:
        browser = _browser(p)
        ctx = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=3,
                                  is_mobile=True, has_touch=True)
        ctx.add_init_script(GUIDA_VISTA)
        ctx.add_init_script("localStorage.setItem('leggio.strumento', 'mib');"
                            "localStorage.setItem('leggio.modalita', 'testo');")
        pag = ctx.new_page()
        errori = []
        pag.on("pageerror", lambda e: errori.append(str(e)))
        pag.goto(server + "/#/suona/prova-finta")
        pag.wait_for_selector(".riga .accordo")
        pag.tap(".apri-altro")
        pag.screenshot(path=str(fuori / "telefono-menu.png"))
        pag.tap(".menu-altro >> text=Modifica accordi e testo")
        # in Mi♭ il C della prima riga si vede A: lo si cambia in D (Mi♭) = F (Concert)
        assert pag.inner_text('.parola[data-riga="0"][data-parola="0"] .accordo') == "A"
        pag.tap('.parola[data-riga="0"][data-parola="0"]')
        pag.wait_for_selector(".finestra")
        pag.screenshot(path=str(fuori / "telefono-griglia.png"))
        pag.tap(".griglia-accordi.radici >> text=\"D\"")
        pag.tap(".finestra .piede-finestra >> text=Salva")
        pag.wait_for_selector(".finestra", state="detached")
        pag.wait_for_function(
            "document.querySelector('.parola[data-riga=\"0\"][data-parola=\"0\"] .accordo').textContent === 'D'")
        song = json.loads(pag.evaluate("fetch('/api/canzoni/prova-finta').then(r => r.text())"))
        assert song["righe"][0]["accordi"]["0"] == "F"
        assert errori == []
        browser.close()


def test_stampa_spartito_e_canzoniere(server, tmp_path):  # noqa: F811
    sync = pytest.importorskip("playwright.sync_api")
    fuori = _fuori(tmp_path)
    with sync.sync_playwright() as p:
        browser = _browser(p)
        ctx = browser.new_context(viewport={"width": 1180, "height": 900})
        ctx.add_init_script(GUIDA_VISTA)
        ctx.add_init_script("localStorage.setItem('leggio.stampa.tipo', 'spartito');"
                            "localStorage.setItem('leggio.strumento', 'sib');")
        pag = ctx.new_page()
        errori = []
        pag.on("pageerror", lambda e: errori.append(str(e)))
        pag.goto(server + "/#/suona/prova-finta")
        pag.wait_for_selector(".riga .accordo")
        pag.click(".apri-altro")
        pag.click(".menu-altro >> text=Stampa / PDF")
        pag.wait_for_selector(".foglio .spartito-stampa svg")
        pag.wait_for_function("!document.querySelector('.barra-stampa .primario').disabled")
        assert "Si♭" in pag.inner_text(".testa-foglio .dettagli")
        assert pag.title() == "Canzone di prova - spartito Si♭"
        pag.screenshot(path=str(fuori / "stampa-spartito.png"), full_page=True)
        pag.emulate_media(media="print")
        assert pag.is_hidden(".barra-stampa")
        pag.screenshot(path=str(fuori / "stampa-spartito-carta.png"), full_page=True)
        pag.emulate_media(media="screen")

        pag.click(".barra-stampa >> text=Canzoniere")
        pag.click(".barra-stampa >> text=Ukulele")
        pag.wait_for_selector(".diagrammi-stampa .diagramma svg")
        assert pag.locator(".diagrammi-stampa .diagramma").count() == 4
        assert pag.locator(".riga-stampa").count() == 4
        pag.screenshot(path=str(fuori / "stampa-canzoniere.png"), full_page=True)
        pag.click(".barra-stampa .indietro")
        pag.wait_for_selector(".riga .accordo")
        assert errori == []
        browser.close()


def test_stampa_dall_app_android_e_griglia_semplice(server, tmp_path):  # noqa: F811
    """Telefono con l'oggetto LeggioAndroid dell'app: il tasto chiama la stampa di
    Android (non window.print) e lo spartito è largo come un A4. In Modifica c'è 1/4."""
    sync = pytest.importorskip("playwright.sync_api")
    fuori = _fuori(tmp_path)
    with sync.sync_playwright() as p:
        browser = _browser(p)
        ctx = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2,
                                  is_mobile=True, has_touch=True)
        ctx.add_init_script(GUIDA_VISTA)
        ctx.add_init_script("localStorage.setItem('leggio.stampa.tipo', 'spartito');"
                            "localStorage.setItem('leggio.strumento', 'mib');"
                            "window.LeggioAndroid = { stampa: (t) => { window.__stampato = t; } };"
                            "window.print = () => { window.__printBrowser = true; };")
        pag = ctx.new_page()
        errori = []
        pag.on("pageerror", lambda e: errori.append(str(e)))
        pag.goto(server + "/#/stampa/prova-finta")
        pag.wait_for_selector(".foglio .spartito-stampa svg")
        pag.wait_for_function("!document.querySelector('.barra-stampa .primario').disabled")
        assert "Android" in pag.inner_text(".nota-stampa")
        larghezza = pag.evaluate("document.querySelector('.spartito-stampa').getBoundingClientRect().width")
        assert larghezza > 650  # 186 mm, anche su uno schermo di 390 px
        pag.screenshot(path=str(fuori / "telefono-stampa.png"))
        pag.tap(".barra-stampa .primario")
        assert pag.evaluate("window.__stampato") == "Canzone di prova - spartito Mi♭"
        assert pag.evaluate("window.__printBrowser") is None

        pag.goto(server + "/#/suona/prova-finta")
        pag.wait_for_selector(".riga .accordo", state="attached")
        pag.tap(".apri-altro")
        pag.tap(".menu-altro >> text=Modifica accordi e testo")
        pag.wait_for_function("!document.querySelector('[aria-label=\"Griglia semplice, in quarti\"]').disabled")
        pag.tap('[aria-label="Griglia semplice, in quarti"]')
        pag.wait_for_function(
            "document.querySelector('[aria-label=\"Griglia semplice, in quarti\"]').getAttribute('aria-pressed') === 'true'")
        pag.screenshot(path=str(fuori / "telefono-griglia-quarti.png"))
        assert errori == []
        browser.close()
