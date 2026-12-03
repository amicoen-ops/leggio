"""Prova completa nel browser (Chromium vero) con una canzone sintetica.

Si avvia con `python -m pytest -q -m e2e` (nella suite veloce viene saltata).
Audio sintetico e testi inventati; gli screenshot vanno fuori dal repository
(cartella data da LEGGIO_SCREENSHOT, altrimenti nella cartella temporanea del test).
"""
import os
import socket
import threading
import time
from pathlib import Path

import numpy as np
import pytest
import soundfile as sf
import uvicorn

from leggio.audio import in_mp3
from leggio.modello import (Accordo, Parola, Riga, Ritmo, Song, Traccia,
                            salva_json)
from leggio.server.app import crea_app

pytestmark = pytest.mark.e2e

CHROMIUM = "/opt/pw-browsers/chromium"
SR = 22050
DURATA = 20.0


def _wav(percorso: Path, click: bool) -> None:
    t = np.arange(int(SR * DURATA)) / SR
    if click:  # un click ogni 0,5 s
        x = np.zeros_like(t)
        for k in range(int(DURATA / 0.5)):
            i = int(k * 0.5 * SR)
            x[i:i + 200] = np.hanning(200) * 0.8
    else:      # un tono
        x = 0.3 * np.sin(2 * np.pi * 440 * t)
    sf.write(percorso, x.astype(np.float32), SR)


def _canzone(cartella: Path) -> None:
    d = cartella / "prova-finta"
    d.mkdir(parents=True)
    for nome, click in [("base", True), ("voce", False)]:
        _wav(d / f"{nome}.wav", click)
        in_mp3(d / f"{nome}.wav", d / f"{nome}.mp3")
        (d / f"{nome}.wav").unlink()
    # righe inventate: C, G, Am, F; la prima finisce a 2,5 s
    testi = [["Una", "luna", "piccola"], ["sopra", "il", "tetto"],
             ["canta", "una", "canzone"], ["di", "mare", "lento"]]
    inizi = [0.0, 2.5, 5.0, 10.0]
    fini = [2.5, 5.0, 10.0, 20.0]
    simboli = ["C", "G", "Am", "F"]
    righe, accordi, tutte = [], [], []
    for i, parole in enumerate(testi):
        passo = (fini[i] - inizi[i]) / len(parole)
        ps = [Parola(w, inizi[i] + j * passo, inizi[i] + (j + 1) * passo)
              for j, w in enumerate(parole)]
        righe.append(Riga(ps, {0: simboli[i]}, []))
        accordi.append(Accordo(inizi[i], fini[i], simboli[i]))
        tutte += ps
    song = Song(1, "prova-finta", "Canzone di prova", "Artista Finto", DURATA, "C",
                Ritmo(120.0, [k * 0.5 for k in range(40)], [k * 2.0 for k in range(10)], 4),
                accordi, tutte, righe, [], 8, "incollato",
                [Traccia("base", "Base", "base.mp3", 1.0),
                 Traccia("voce", "Voce", "voce.mp3", 0.0)])
    salva_json(song, d / "song.json")


@pytest.fixture
def server(tmp_path):
    _canzone(tmp_path / "libreria")
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        porta = s.getsockname()[1]
    config = uvicorn.Config(crea_app(tmp_path / "libreria"), host="127.0.0.1",
                            port=porta, log_level="warning")
    srv = uvicorn.Server(config)
    th = threading.Thread(target=srv.run, daemon=True)
    th.start()
    for _ in range(100):
        if srv.started:
            break
        time.sleep(0.05)
    assert srv.started
    yield f"http://127.0.0.1:{porta}"
    srv.should_exit = True
    th.join(timeout=10)


def test_percorso_completo(server, tmp_path):
    sync = pytest.importorskip("playwright.sync_api")
    if not Path(CHROMIUM).exists():
        pytest.skip("Chromium non trovato")
    fuori = Path(os.environ.get("LEGGIO_SCREENSHOT", tmp_path / "schermate"))
    fuori.mkdir(parents=True, exist_ok=True)
    with sync.sync_playwright() as p:
        browser = p.chromium.launch(
            executable_path=CHROMIUM,
            args=["--autoplay-policy=no-user-gesture-required"])
        ctx = browser.new_context(viewport={"width": 1180, "height": 820},
                                  device_scale_factor=2)
        pag = ctx.new_page()
        errori = []
        pag.on("pageerror", lambda e: errori.append(str(e)))

        # libreria
        pag.goto(server + "/")
        pag.wait_for_selector(".canzone .titolo")
        assert pag.locator(".canzone .titolo").all_inner_texts() == ["Canzone di prova"]
        pag.screenshot(path=str(fuori / "libreria.png"))

        # Suona: 4 righe, accordi gialli
        pag.click(".canzone .apri")
        pag.wait_for_selector(".riga .accordo")
        assert pag.locator(".riga").count() == 4
        assert pag.locator(".riga .accordo").all_inner_texts() == ["C", "G", "Am", "F"]
        giallo = pag.eval_on_selector(".riga .accordo", "e => getComputedStyle(e).color")
        assert giallo == "rgb(255, 210, 30)"
        pag.wait_for_function("!document.querySelector('.tasto.play').disabled")

        def corrente():
            return pag.evaluate(
                "[...document.querySelectorAll('.riga')].findIndex(r => r.classList.contains('corrente'))")

        def posizione():
            testo = pag.inner_text(".posizione").split("/")[0].strip()
            m, s = testo.split(":")
            return int(m) * 60 + int(s)

        # ▶︎ e 3 s: la riga corrente cambia
        prima = corrente()
        pag.click(".tasto.play")
        pag.wait_for_timeout(3200)
        assert corrente() != prima
        assert "⏸" in pag.inner_text(".tasto.play")
        pag.screenshot(path=str(fuori / "suona.png"))

        # −5 s / +5 s cambiano la posizione
        pag.click(".tasto.play")  # pausa, così la posizione sta ferma
        pag.click('[aria-label="Avanti di 5 secondi"]')
        pag.wait_for_timeout(300)
        avanti = posizione()
        assert avanti >= 7
        pag.click('[aria-label="Indietro di 5 secondi"]')
        pag.wait_for_timeout(300)
        assert posizione() <= avanti - 4

        # Mi♭: C -> A
        pag.click('[data-strumento="mib"]')
        pag.wait_for_function(
            "document.querySelector('.riga .accordo').textContent === 'A'")
        assert pag.locator(".riga .accordo").first.inner_text() == "A"

        # Mixer: 2 cursori
        pag.click("button:has-text('Mixer')")
        assert pag.locator(".mixer input[type=range]").count() == 2
        pag.screenshot(path=str(fuori / "mixer.png"))

        assert errori == []
        browser.close()


def _righe_visibili(pag):
    return pag.evaluate(
        "[...document.querySelectorAll('.riga')]"
        ".filter(r => getComputedStyle(r).display !== 'none').length")


def test_telefono_e_mixer_accanto(server, tmp_path):
    """Telefono in verticale e in orizzontale, tablet con il mixer accanto al testo."""
    sync = pytest.importorskip("playwright.sync_api")
    if not Path(CHROMIUM).exists():
        pytest.skip("Chromium non trovato")
    fuori = Path(os.environ.get("LEGGIO_SCREENSHOT", tmp_path / "schermate"))
    fuori.mkdir(parents=True, exist_ok=True)
    telefono = {"is_mobile": True, "has_touch": True, "device_scale_factor": 2}
    with sync.sync_playwright() as p:
        browser = p.chromium.launch(executable_path=CHROMIUM)

        def apri(viewport, **opzioni):
            ctx = browser.new_context(viewport=viewport, **opzioni)
            pag = ctx.new_page()
            errori = []
            pag.on("pageerror", lambda e: errori.append(str(e)))
            pag.goto(server + "/")
            pag.click(".canzone .apri")
            pag.wait_for_selector(".riga .accordo")
            pag.wait_for_function("!document.querySelector('.tasto.play').disabled")
            pag.wait_for_function("!document.querySelector('.apri-mixer').disabled")
            return ctx, pag, errori

        # telefono in verticale: la barra sta nello schermo, titolo visibile, Mixer si tocca
        ctx, pag, errori = apri({"width": 390, "height": 844}, **telefono)
        misure = pag.evaluate("""() => ({
            larghezza: innerWidth,
            barra: document.querySelector('.barra').scrollWidth,
            titolo: document.querySelector('.barra .titolo').getBoundingClientRect().width,
            pagina: document.documentElement.scrollWidth })""")
        assert misure["barra"] <= misure["larghezza"]
        assert misure["pagina"] <= misure["larghezza"]
        assert misure["titolo"] > 100
        pag.screenshot(path=str(fuori / "telefono.png"))
        pag.click(".apri-mixer")  # fallisce se è fuori schermo o coperto
        assert pag.locator(".mixer input[type=range]").count() == 2
        pag.screenshot(path=str(fuori / "telefono-mixer.png"))
        pag.click(".chiudi-mixer")
        assert pag.locator(".mixer").is_hidden()
        assert errori == []
        ctx.close()

        # telefono in orizzontale: solo tre righe, la corrente in mezzo
        ctx, pag, errori = apri({"width": 844, "height": 390}, **telefono)
        pag.click('[aria-label="Avanti di 5 secondi"]')  # 5 s: terza riga
        pag.wait_for_function(
            "document.querySelectorAll('.riga')[2].classList.contains('corrente')")
        assert _righe_visibili(pag) == 3
        pag.click('[data-strumento="ukulele"]')
        pag.wait_for_selector(".ukulele svg")
        assert _righe_visibili(pag) == 3
        pag.click(".apri-mixer", trial=True)  # niente sopra al tasto
        pag.click('[aria-label="Fine del loop"]', trial=True)
        pag.screenshot(path=str(fuori / "telefono-orizzontale.png"))
        assert errori == []
        ctx.close()

        # tablet: il mixer sta accanto al testo e non lo copre
        ctx, pag, errori = apri({"width": 1180, "height": 820})
        pag.click(".apri-mixer")
        testo = pag.locator(".testo").bounding_box()
        mixer = pag.locator(".mixer").bounding_box()
        assert testo["x"] + testo["width"] <= mixer["x"] + 1
        altezze = pag.evaluate(
            "[...document.querySelectorAll('.canale input')].map(e => e.getBoundingClientRect().height)")
        assert len(set(round(a) for a in altezze)) == 1
        pag.screenshot(path=str(fuori / "tablet-mixer.png"))
        assert errori == []
        ctx.close()
        browser.close()
