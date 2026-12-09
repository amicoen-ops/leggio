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
from leggio.modello import (Accordo, Nota, Parola, Riga, Ritmo, Song, Traccia,
                            salva_json)
from leggio.server.app import crea_app

pytestmark = pytest.mark.e2e

CHROMIUM = os.environ.get("LEGGIO_CHROMIUM", "/opt/pw-browsers/chromium")
# la guida con tour iniziale si prova in test_e2e_modifica.py: qui è già «vista»
GUIDA_VISTA = ("try { localStorage.setItem('leggio.guida.libreria', '1');"
               " localStorage.setItem('leggio.guida.suona', '1'); } catch (e) {}")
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
    righe, accordi, tutte, note = [], [], [], []
    for i, parole in enumerate(testi):
        passo = (fini[i] - inizi[i]) / len(parole)
        ps = [Parola(w, inizi[i] + j * passo, inizi[i] + (j + 1) * passo)
              for j, w in enumerate(parole)]
        righe.append(Riga(ps, {0: simboli[i]}, []))
        accordi.append(Accordo(inizi[i], fini[i], simboli[i]))
        tutte += ps
    # melodia inventata: una nota per sillaba (Do4 ... Do5), per lo spartito
    scala = [60, 62, 64, 65, 67, 69, 71, 72]
    note = [Nota(scala[k % len(scala)], p.inizio, p.fine) for k, p in enumerate(tutte)]
    song = Song(1, "prova-finta", "Canzone di prova", "Artista Finto", DURATA, "C",
                Ritmo(120.0, [k * 0.5 for k in range(40)], [k * 2.0 for k in range(10)], 4),
                accordi, tutte, righe, note, 8, "incollato",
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
        ctx.add_init_script(GUIDA_VISTA)  # la guida iniziale coprirebbe i clic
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
            ctx.add_init_script(GUIDA_VISTA)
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


def _apri_suona(browser, server, viewport, **opzioni):
    ctx = browser.new_context(viewport=viewport, **opzioni)
    ctx.add_init_script(GUIDA_VISTA)
    pag = ctx.new_page()
    errori = []
    pag.on("pageerror", lambda e: errori.append(str(e)))
    pag.goto(server + "/")
    pag.click(".canzone .apri")
    pag.wait_for_selector(".riga .accordo")
    pag.wait_for_function("!document.querySelector('.tasto.play').disabled")
    return ctx, pag, errori


def _spartito_pronto(pag, strumento):
    """Aspetta lo spartito disegnato per `strumento` (concert, sib, mib)."""
    pag.wait_for_function(
        f"document.querySelector('.spartito').dataset.strumento === '{strumento}'"
        " && document.querySelector('.spartito-scorre svg .vf-notehead')")


def _misura(pag):
    return int(pag.get_attribute(".spartito-foglio", "data-misura"))


def _fermata(pag):
    return int(pag.get_attribute(".spartito-foglio", "data-fermata"))


def _sillabe_nello_spartito(pag):
    return pag.evaluate(
        "[...document.querySelectorAll('.spartito-scorre svg text')]"
        ".some(t => t.textContent.includes('luna'))")


def test_spartito(server, tmp_path):
    """Modalità Testo / Spartito / Entrambi: note, trasposizione, cursore, telefono."""
    sync = pytest.importorskip("playwright.sync_api")
    if not Path(CHROMIUM).exists():
        pytest.skip("Chromium non trovato")
    fuori = Path(os.environ.get("LEGGIO_SCREENSHOT", tmp_path / "schermate"))
    fuori.mkdir(parents=True, exist_ok=True)
    telefono = {"is_mobile": True, "has_touch": True, "device_scale_factor": 2}
    with sync.sync_playwright() as p:
        browser = p.chromium.launch(
            executable_path=CHROMIUM,
            args=["--autoplay-policy=no-user-gesture-required"])

        # la canzone sintetica ha le note: il MusicXML le contiene
        ctx, pag, errori = _apri_suona(browser, server, {"width": 1180, "height": 820},
                                       device_scale_factor=2)
        xml = pag.request.get(server + "/api/canzoni/prova-finta/spartito?strumento=concert").text()
        assert xml.count("<note") >= 10 and "<pitch>" in xml

        # al primo avvio: Testo, lo spartito non si carica nemmeno
        assert pag.get_attribute('[data-modalita="testo"]', "aria-pressed") == "true"
        assert pag.locator(".spartito-foglio").count() == 0

        # Spartito in Si♭: svg di OSMD con teste di nota, sillabe sotto le note
        pag.click('[data-strumento="sib"]')
        pag.click('[data-modalita="spartito"]')
        _spartito_pronto(pag, "sib")
        assert pag.locator(".spartito-scorre svg .vf-notehead").count() >= 10
        assert pag.locator(".testo").is_hidden()
        assert _sillabe_nello_spartito(pag)
        pag.click('[aria-label="Avanti di 5 secondi"]')  # 5 s: terza misura (2 s l'una)
        pag.wait_for_function("document.querySelector('.spartito-foglio').dataset.misura === '2'")
        pag.wait_for_timeout(600)  # fine dello scorrimento morbido
        pag.screenshot(path=str(fuori / "tablet-spartito-sib.png"))

        # Mi♭: si ricarica, il cursore resta nella stessa misura
        pag.click('[data-strumento="mib"]')
        _spartito_pronto(pag, "mib")
        assert _misura(pag) == 2

        # ▶︎ e circa 3 s: il cursore va avanti
        prima = _fermata(pag)
        pag.click(".tasto.play")
        pag.wait_for_timeout(3000)
        assert _fermata(pag) > prima
        assert _misura(pag) >= 3

        # Entrambi: spartito sopra (circa 60%) senza sillabe, testo sotto; l'audio continua
        pag.click('[data-modalita="entrambi"]')
        pag.wait_for_function(
            "![...document.querySelectorAll('.spartito-scorre svg text')]"
            ".some(t => t.textContent.includes('luna'))")
        assert pag.locator(".testo").is_visible()
        corpo = pag.locator(".corpo").bounding_box()
        zona = pag.locator(".spartito").bounding_box()
        testo = pag.locator(".testo").bounding_box()
        assert 0.5 < zona["height"] / corpo["height"] < 0.7
        assert zona["y"] + zona["height"] <= testo["y"] + 1
        assert pag.evaluate("document.querySelector('.riga.corrente') !== null")
        assert "⏸" in pag.inner_text(".tasto.play")
        pag.screenshot(path=str(fuori / "tablet-entrambi.png"))

        # zoom: + ingrandisce e si ricorda
        pag.click('[aria-label="Spartito più grande"]')
        assert float(pag.evaluate("localStorage.getItem('leggio.zoomSpartito')")) > 1.4
        assert pag.evaluate("localStorage.getItem('leggio.modalita')") == "entrambi"
        pag.click(".tasto.play")  # pausa

        # uscita dalla vista: lo spartito si chiude (OSMD distrutto: il foglio staccato
        # dalla pagina non ha più l'svg, che invece resterebbe senza chiudi())
        pag.evaluate("window.__foglio = document.querySelector('.spartito-foglio')")
        pag.click(".barra .indietro")
        pag.wait_for_selector(".canzone .titolo")
        assert pag.locator(".spartito-foglio").count() == 0
        assert pag.evaluate("window.__foglio.querySelector('svg') === null")
        assert errori == []
        ctx.close()

        # telefono in verticale: Spartito leggibile, barra nello schermo, comandi visibili
        ctx, pag, errori = _apri_suona(browser, server, {"width": 390, "height": 844}, **telefono)
        pag.click('[data-modalita="spartito"]')
        _spartito_pronto(pag, "concert")
        misure = pag.evaluate("""() => ({
            larghezza: innerWidth,
            barra: document.querySelector('.barra').scrollWidth,
            pagina: document.documentElement.scrollWidth,
            svg: document.querySelector('.spartito-scorre svg').getBoundingClientRect().width,
            fondoSpartito: document.querySelector('.spartito').getBoundingClientRect().bottom,
            comandi: document.querySelector('.comandi').getBoundingClientRect().top })""")
        assert misure["barra"] <= misure["larghezza"]
        assert misure["pagina"] <= misure["larghezza"]
        assert misure["svg"] <= misure["larghezza"]
        assert misure["fondoSpartito"] <= misure["comandi"] + 1
        pag.click('[aria-label="Spartito più grande"]')  # i tasti dello zoom si toccano
        pag.click(".tasto.play", trial=True)
        pag.screenshot(path=str(fuori / "telefono-spartito.png"))
        pag.click('[data-modalita="entrambi"]')
        pag.wait_for_timeout(500)
        assert pag.locator(".testo").is_visible()
        pag.screenshot(path=str(fuori / "telefono-entrambi.png"))
        assert errori == []
        ctx.close()

        # telefono in orizzontale: Entrambi si comporta come Spartito, con la nota
        ctx, pag, errori = _apri_suona(browser, server, {"width": 844, "height": 390}, **telefono)
        pag.click('[data-modalita="entrambi"]')
        _spartito_pronto(pag, "concert")
        assert pag.locator(".nota-modo").is_visible()
        assert pag.locator(".testo").is_hidden()
        assert _sillabe_nello_spartito(pag)  # come Spartito: sillabe sotto le note
        pag.click(".apri-mixer", trial=True)
        pag.click('[aria-label="Spartito più grande"]', trial=True)
        pag.click('[aria-label="Fine del loop"]', trial=True)
        pag.screenshot(path=str(fuori / "telefono-orizzontale-entrambi.png"))
        pag.click('[data-modalita="testo"]')
        pag.click('[aria-label="Avanti di 5 secondi"]')  # 5 s: terza riga, una prima e una dopo
        pag.wait_for_function(
            "document.querySelectorAll('.riga')[2].classList.contains('corrente')")
        assert _righe_visibili(pag) == 3
        assert pag.locator(".nota-modo").is_hidden()
        assert errori == []
        ctx.close()

        # melodia vuota: al posto dello spartito un messaggio
        ctx = browser.new_context(viewport={"width": 1180, "height": 820})
        ctx.add_init_script(GUIDA_VISTA)
        ctx.route("**/spartito/battute", lambda r: r.fulfill(
            status=200, content_type="application/json", body='{"battute": []}'))
        pag = ctx.new_page()
        errori = []
        pag.on("pageerror", lambda e: errori.append(str(e)))
        pag.goto(server + "/")
        pag.click(".canzone .apri")
        pag.click('[data-modalita="spartito"]')
        pag.wait_for_selector(".spartito .stato:has-text('Spartito non disponibile per questa canzone')")
        assert pag.locator(".zoom").is_hidden()
        assert pag.locator(".spartito-foglio").count() == 0
        assert errori == []
        ctx.close()
        browser.close()


def _disegni(pag):
    return int(pag.get_attribute(".spartito-foglio", "data-disegni") or 0)


def _zoom_fuori_dal_foglio(pag):
    return pag.evaluate("""() => {
        const z = document.querySelector('.zoom').getBoundingClientRect();
        const s = document.querySelector('.spartito-scorre svg').getBoundingClientRect();
        return z.left >= s.right - 1; }""")


def test_spartito_ridisegni_errori_e_barra(server, tmp_path):
    """Con «Testo» lo spartito non si ridisegna; uno strumento che non si carica non lascia
    il foglio vecchio; i tasti dello zoom non coprono la musica; il titolo resta leggibile."""
    sync = pytest.importorskip("playwright.sync_api")
    if not Path(CHROMIUM).exists():
        pytest.skip("Chromium non trovato")
    fuori = Path(os.environ.get("LEGGIO_SCREENSHOT", tmp_path / "schermate"))
    fuori.mkdir(parents=True, exist_ok=True)
    telefono = {"is_mobile": True, "has_touch": True, "device_scale_factor": 2}
    with sync.sync_playwright() as p:
        browser = p.chromium.launch(
            executable_path=CHROMIUM,
            args=["--autoplay-policy=no-user-gesture-required"])

        ctx, pag, errori = _apri_suona(browser, server, {"width": 1180, "height": 820})
        pag.click('[data-modalita="spartito"]')
        _spartito_pronto(pag, "concert")
        assert _zoom_fuori_dal_foglio(pag)
        pag.click(".tasto.play")
        pag.wait_for_timeout(500)

        # Testo: mixer, zoom salvato e finestra più stretta non ridisegnano il foglio nascosto
        pag.click('[data-modalita="testo"]')
        prima = _disegni(pag)
        pag.click(".apri-mixer")
        pag.wait_for_timeout(400)
        pag.click(".apri-mixer")
        pag.set_viewport_size({"width": 1100, "height": 820})
        pag.wait_for_timeout(600)
        assert _disegni(pag) == prima
        # di nuovo Spartito: un solo disegno (la larghezza è cambiata), cursore al tempo giusto
        pag.click('[data-modalita="spartito"]')
        pag.wait_for_function(f"Number(document.querySelector('.spartito-foglio').dataset.disegni) === {prima + 1}")
        pag.wait_for_timeout(400)
        assert _disegni(pag) == prima + 1
        t = pag.evaluate("parseInt(document.querySelector('.posizione').textContent.split(':')[1])")
        assert abs(_misura(pag) - t // 2) <= 1  # 2 s a battuta
        # mixer aperto e chiuso in Spartito: al massimo un disegno per volta (ridimensionamenti uniti)
        prima = _disegni(pag)
        pag.click(".apri-mixer")
        pag.wait_for_timeout(700)
        assert _disegni(pag) == prima + 1
        pag.click(".apri-mixer")
        pag.wait_for_timeout(700)
        assert _disegni(pag) == prima + 2
        assert "⏸" in pag.inner_text(".tasto.play")  # l'audio non si è fermato
        # Si♭ mentre suona: il cursore torna alla misura del tempo di adesso
        pag.click('[data-strumento="sib"]')
        _spartito_pronto(pag, "sib")
        pag.wait_for_timeout(300)
        t = pag.evaluate("parseInt(document.querySelector('.posizione').textContent.split(':')[1])")
        assert abs(_misura(pag) - t // 2) <= 1
        assert "⏸" in pag.inner_text(".tasto.play")
        pag.click(".tasto.play")

        # Mi♭ non si carica: niente spartito Concert sotto il messaggio
        ctx.route("**/spartito?strumento=mib", lambda r: r.fulfill(
            status=500, content_type="application/json", body='{"errore": "Errore di prova"}'))
        pag.click('[data-strumento="mib"]')
        pag.wait_for_selector(".spartito .stato:has-text('Spartito non caricato: Errore di prova')")
        assert pag.locator(".spartito-scorre svg").count() == 0
        assert pag.locator(".zoom").is_hidden()
        # si torna a Concert: lo spartito c'è di nuovo
        pag.click('[data-strumento="concert"]')
        _spartito_pronto(pag, "concert")
        assert pag.locator(".spartito > .stato").is_hidden()
        assert errori == []
        ctx.close()

        # barra: il titolo leggibile a 1024×768, due righe sul tablet in verticale
        for dimensioni, nome in [({"width": 1024, "height": 768}, "tablet-1024"),
                                 ({"width": 820, "height": 1180}, "tablet-verticale")]:
            ctx, pag, errori = _apri_suona(browser, server, dimensioni, device_scale_factor=2)
            pag.click('[data-modalita="entrambi"]')
            _spartito_pronto(pag, "concert")
            misure = pag.evaluate("""() => ({
                titolo: document.querySelector('.barra .titolo').getBoundingClientRect().width,
                barra: document.querySelector('.barra').getBoundingClientRect().height })""")
            assert misure["titolo"] >= 150      # una dozzina di lettere
            assert misure["barra"] <= 150       # al massimo due righe
            assert _zoom_fuori_dal_foglio(pag)
            pag.screenshot(path=str(fuori / f"{nome}-entrambi.png"))
            assert errori == []
            ctx.close()

        # telefono, in verticale e in orizzontale: i tasti dello zoom fuori dal foglio
        for dimensioni, modo in [({"width": 390, "height": 844}, "spartito"),
                                 ({"width": 844, "height": 390}, "entrambi")]:
            ctx, pag, errori = _apri_suona(browser, server, dimensioni, **telefono)
            pag.click(f'[data-modalita="{modo}"]')
            _spartito_pronto(pag, "concert")
            assert _zoom_fuori_dal_foglio(pag)
            assert pag.evaluate("document.documentElement.scrollWidth") <= dimensioni["width"]
            pag.screenshot(path=str(fuori / f"telefono-{dimensioni['width']}-{modo}.png"))
            assert errori == []
            ctx.close()
        browser.close()
