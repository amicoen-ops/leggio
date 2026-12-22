"""«Ascolta e suona» nel browser vero, con un microfono finto che sente un giro sintetico.

Si avvia con `python -m pytest -q -m e2e`; serve prima `npm ci && npm run prepara`
(ONNX Runtime Web dentro app/vendor/). Screenshot in LEGGIO_SCREENSHOT, se c'è.
"""
import functools
import os
import threading
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import numpy as np
import pytest
import soundfile as sf

pytestmark = pytest.mark.e2e

APP = Path(__file__).resolve().parents[2] / "app"
CHROMIUM = os.environ.get("LEGGIO_CHROMIUM", "/opt/pw-browsers/chromium")
SR = 48000


def _giro(percorso: Path) -> None:
    """C G Am F, 2 s l'uno, 8 volte: note con armoniche e attacco, volume da microfono."""
    pezzi = []
    for k in range(32):
        note = [(48, 60, 64, 67), (43, 59, 62, 67), (45, 57, 60, 64), (41, 57, 60, 65)][k % 4]
        for _ in range(4):
            t = np.arange(SR // 2) / SR
            x = sum(np.sin(2 * np.pi * 440 * 2 ** ((n - 69) / 12) * h * t) / h ** 1.5 for n in note for h in range(1, 6))
            pezzi.append(x * np.exp(-3 * t))
    x = np.concatenate(pezzi)
    sf.write(percorso, (0.04 * x / np.abs(x).max()).astype(np.float32), SR, subtype="PCM_16")


@pytest.fixture
def sito():
    class Muto(SimpleHTTPRequestHandler):
        extensions_map = {**SimpleHTTPRequestHandler.extensions_map, ".js": "text/javascript"}

        def log_message(self, *a):
            pass

    s = ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Muto, directory=str(APP)))
    threading.Thread(target=s.serve_forever, daemon=True).start()
    yield f"http://localhost:{s.server_port}"
    s.shutdown()


@pytest.mark.skipif(not (APP / "vendor/onnxruntime/ort.wasm").exists(), reason="manca «npm run prepara»")
def test_ascolta_trova_accordi_e_giro(sito, tmp_path):
    from playwright.sync_api import sync_playwright

    foto = Path(os.environ.get("LEGGIO_SCREENSHOT", tmp_path))
    foto.mkdir(parents=True, exist_ok=True)
    _giro(tmp_path / "giro.wav")
    with sync_playwright() as p:
        b = p.chromium.launch(executable_path=CHROMIUM, args=[
            "--use-fake-ui-for-media-stream", "--use-fake-device-for-media-stream",
            f"--use-file-for-fake-audio-capture={tmp_path / 'giro.wav'}"])
        cx = b.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2, permissions=["microphone"])
        pg = cx.new_page()
        errori, richieste = [], []
        pg.on("pageerror", lambda e: errori.append(str(e)))
        pg.on("console", lambda m: errori.append(m.text) if m.type == "error" else None)
        cx.on("request", lambda r: richieste.append(r.url))
        pg.goto(f"{sito}/index.html")
        pg.evaluate("localStorage.setItem('leggio.app.guida', '1')")
        pg.reload()
        pg.screenshot(path=foto / "inizio.png")
        pg.click("a.ascolta")
        pg.click("#tasto")
        pg.wait_for_function("document.querySelector('#tasto').textContent === 'Ferma'", timeout=20000)
        cx.set_offline(True)  # da qui in poi niente rete

        nomi = "[...document.querySelectorAll('#giro .casella > .nome')].map(n => n.textContent)"
        pg.wait_for_function(f"{nomi}.length > 0", timeout=45000)
        assert pg.evaluate(nomi) == ["C", "G", "Am", "F"]
        # l'accordo di adesso è quello evidenziato, e cammina
        visti = set()
        for _ in range(20):
            pg.wait_for_timeout(400)
            ora, acceso = pg.evaluate("[document.querySelector('#ora .nome').textContent, document.querySelector('.casella.adesso .nome')?.textContent]")
            assert ora == acceso
            visti.add(ora)
        assert visti == {"C", "G", "Am", "F"}
        assert "C" in pg.inner_text("#tonalita")
        assert pg.locator("#ora svg circle").count() == 4  # ukulele
        pg.screenshot(path=foto / "ukulele.png")
        pg.click("button[data-strumento=piano]")
        assert pg.locator("#giro .casella").first.locator("rect.forte, rect.accesa").count() == 3
        # «poi» non finisce sopra la tastiera
        assert pg.evaluate("""() => { const a = document.querySelector('#poi').getBoundingClientRect(), b = document.querySelector('#ora svg').getBoundingClientRect();
            return a.right <= b.left || a.top >= b.bottom || a.bottom <= b.top || a.left >= b.right; }""")
        pg.screenshot(path=foto / "piano.png")
        pg.click("button[data-strumento=basso]")
        pg.click("#doremi")
        assert pg.evaluate(nomi) == ["Do", "Sol", "Lam", "Fa"]
        pg.screenshot(path=foto / "basso.png")
        pg.set_viewport_size({"width": 844, "height": 390})
        pg.screenshot(path=foto / "orizzontale.png")
        assert pg.evaluate("document.documentElement.scrollWidth <= innerWidth")
        pg.set_viewport_size({"width": 1180, "height": 820})
        pg.screenshot(path=foto / "tablet.png")

        # si salva con un nome (senza rete), si riapre e si suona da soli
        pg.set_viewport_size({"width": 390, "height": 844})
        pg.click("#doremi")
        pg.click("button[data-strumento=ukulele]")
        # trasporto mentre ascolta: cambiano nomi e disegni, l'accordo acceso continua a seguire
        for _ in range(2):
            pg.click("#su")
        assert pg.evaluate(nomi) == ["D", "A", "Bm", "G"] and pg.inner_text("#tonalita") == "120 bpm · Tonalità: D"
        assert "da solo" in pg.inner_text("#nota-traspo")
        pg.wait_for_timeout(1500)
        assert pg.evaluate("document.querySelector('#ora .nome').textContent === document.querySelector('.casella.adesso .nome').textContent")
        pg.click("#facile")
        assert pg.evaluate(nomi) == ["C", "G", "Am", "F"]
        pg.click("#salva")
        pg.click("#finestra button[type=submit]")
        assert "nome" in pg.inner_text("#errore-nome")
        pg.fill("#nome-giro", "Prova <b>mia</b>")
        pg.screenshot(path=foto / "salva.png")
        pg.click("#finestra button[type=submit]")
        assert pg.inner_text("#titolo-giro") == "Prova <b>mia</b>" and pg.inner_text("#tasto") == "Suona"
        assert pg.inner_text("#bpm") == "120 bpm"
        assert pg.locator("#giro .casella").first.locator(".durata i").count() == 4
        cx.set_offline(False)  # i suoni della band sono dentro l'app: qui li dà il server di prova
        pg.click("#tasto")
        pg.wait_for_function("document.querySelector('#ora .nome').textContent === '3'", timeout=4000)
        sentiti = []
        for _ in range(48):
            pg.wait_for_timeout(200)
            a = pg.evaluate("document.querySelector('.casella.adesso .nome')?.textContent")
            if a and (not sentiti or sentiti[-1] != a):
                sentiti.append(a)
        assert sentiti[:4] == ["C", "G", "Am", "F"], sentiti
        pg.click("#piano")
        assert pg.inner_text("#bpm") == "116 bpm"
        pg.click("#giu")
        pg.click("#giu")
        assert pg.evaluate(nomi) == ["B♭", "F", "Gm", "E♭"]
        assert "capotasto al tasto 2" in pg.inner_text("#nota-traspo")
        pg.screenshot(path=foto / "suona.png")
        pg.set_viewport_size({"width": 844, "height": 390})
        pg.screenshot(path=foto / "suona-orizzontale.png")
        pg.set_viewport_size({"width": 390, "height": 844})
        pg.click("#tasto")
        pg.click("#nuova")
        pg.screenshot(path=foto / "elenco.png")
        # c'è ancora dopo aver chiuso e riaperto la pagina
        cx.set_offline(False)
        pg.reload()
        pg.click("#elenco .voce")
        assert pg.inner_text("#bpm") == "116 bpm"
        assert pg.evaluate(nomi) == ["B♭", "F", "Gm", "E♭"]  # il trasporto è salvato
        pg.click("#originale")
        assert pg.evaluate(nomi) == ["C", "G", "Am", "F"]
        pg.click("#rinomina")
        pg.fill("#nome-giro", "Altro nome")
        pg.click("#finestra button[type=submit]")
        assert pg.inner_text("#titolo-giro") == "Altro nome"
        pg.click("#elimina")
        pg.click("#elimina-si")
        assert pg.locator("#elenco .voce").count() == 0

        # da fermi il giro resta; «Nuovo brano» lo toglie; si può riascoltare
        pg.click("#tasto")
        pg.wait_for_function(f"{nomi}.length === 4", timeout=45000)
        pg.click("#tasto")
        assert pg.inner_text("#tasto") == "Ascolta" and len(pg.evaluate(nomi)) == 4
        pg.click("#nuova")
        assert pg.evaluate(nomi) == []
        pg.click("#tasto")
        pg.wait_for_function("document.querySelector('#ora .nome').textContent !== '—'", timeout=20000)
        assert errori == []
        assert all(u.startswith((sito, "blob:", "data:")) for u in richieste), richieste
        b.close()


@pytest.mark.skipif(not (APP / "vendor/onnxruntime/ort.wasm").exists(), reason="manca «npm run prepara»")
def test_microfono_negato(sito):
    from playwright.sync_api import sync_playwright

    with sync_playwright() as p:
        b = p.chromium.launch(executable_path=CHROMIUM, args=["--use-fake-device-for-media-stream"])
        pg = b.new_context().new_page()  # nessun permesso: la richiesta viene rifiutata
        pg.goto(f"{sito}/ascolta.html")
        pg.click("#tasto")
        pg.wait_for_selector("#avviso:not([hidden])")
        assert "microfono" in pg.inner_text("#avviso")
        assert pg.inner_text("#tasto") == "Ascolta" and pg.is_enabled("#tasto")
        b.close()
