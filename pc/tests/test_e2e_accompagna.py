"""Dal microfono all'accompagnamento con un tocco, e «Crea un giro», nel browser vero."""
import os
from pathlib import Path

import numpy as np
import pytest
import soundfile as sf
from test_e2e_ascolta import APP, CHROMIUM, sito  # noqa: F401
from test_e2e_banda import CATALOGO, MISURA

pytestmark = [pytest.mark.e2e, pytest.mark.skipif(not (APP / "vendor/onnxruntime/ort.wasm").exists(), reason="manca «npm run prepara»")]
SR = 48000
NOMI = "[...document.querySelectorAll('#giro .casella > .nome')].map(n => n.textContent)"


def _brano(percorso: Path, bpm: float) -> None:
    """Am F C G, 4 battiti l'uno a `bpm`, accordi e un colpo di tamburo per battito."""
    n = int(SR * 60 / bpm)
    t = np.arange(n) / SR
    pezzi = []
    for k in range(4 * 4 * 5):
        note = [(45, 57, 60, 64), (41, 57, 60, 65), (48, 60, 64, 67), (43, 59, 62, 67)][k // 4 % 4]
        x = sum(np.sin(2 * np.pi * 440 * 2 ** ((m - 69) / 12) * h * t) / h ** 1.5 for m in note for h in range(1, 6)) * np.exp(-2 * t)
        pezzi.append(x + 3 * np.random.default_rng(k).normal(size=n) * np.exp(-60 * t))
    x = np.concatenate(pezzi)
    sf.write(percorso, (0.06 * x / np.abs(x).max()).astype(np.float32), SR, subtype="PCM_16")


def test_accompagnami_e_crea(sito, tmp_path):  # noqa: F811
    from playwright.sync_api import sync_playwright

    foto = Path(os.environ.get("LEGGIO_SCREENSHOT", tmp_path))
    foto.mkdir(parents=True, exist_ok=True)
    _brano(tmp_path / "brano.wav", 126)
    with sync_playwright() as p:
        b = p.chromium.launch(executable_path=CHROMIUM, args=[
            "--use-fake-ui-for-media-stream", "--use-fake-device-for-media-stream", "--autoplay-policy=no-user-gesture-required",
            f"--use-file-for-fake-audio-capture={tmp_path / 'brano.wav'}"])
        cx = b.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2, permissions=["microphone"])
        cx.route("https://raw.githubusercontent.com/**", lambda r: r.fulfill(
            path=CATALOGO / r.request.url.split("/main/catalogo/")[1], headers={"access-control-allow-origin": "*"}))
        pg = cx.new_page()
        errori = []
        pg.on("pageerror", lambda e: errori.append(str(e)))
        pg.on("console", lambda m: errori.append(m.text) if m.type == "error" else None)
        pg.add_init_script(MISURA)
        pg.goto(f"{sito}/ascolta.html")
        pg.click("#tasto")
        pg.wait_for_function(f"{NOMI}.length === 4 && document.querySelector('#tonalita').textContent.includes('bpm')", timeout=50000)
        pg.screenshot(path=foto / "sentito.png")
        # un tocco: il microfono si spegne e parte la band
        pg.click("#accompagna")
        pg.wait_for_selector(".casella.adesso", timeout=8000)
        assert abs(int(pg.inner_text("#bpm").split()[0]) - 126) <= 1
        assert pg.input_value("#stile") in ("disco", "pop")
        assert set(pg.evaluate(NOMI)) == {"Am", "F", "C", "G"}
        assert pg.locator("#giro .casella").first.locator(".durata i").count() == 4
        pg.wait_for_timeout(1500)
        assert pg.evaluate("livello()")[1] > 0.03
        pg.screenshot(path=foto / "accompagna.png")
        pg.click("#bpm")  # letto al doppio? si dimezza, e i battiti con lui
        assert pg.inner_text("#bpm") == "63 bpm" and pg.locator("#giro .casella").first.locator(".durata i").count() == 2
        pg.click("#bpm")
        assert pg.inner_text("#bpm") == "126 bpm"
        assert pg.evaluate("localStorage.getItem('leggio.ascolta.salvati')") is None  # è una bozza
        # chiudendo si ritrova il giro sentito; riaprendo si salva con un nome, senza smettere di suonare
        pg.click("#nuova")
        assert len(pg.evaluate(NOMI)) == 4 and pg.is_visible("#accompagna")
        pg.click("#accompagna")
        pg.wait_for_selector(".casella.adesso", timeout=8000)
        pg.click("#salva")
        pg.fill("#nome-giro", "Sentito")
        pg.click("#finestra button[type=submit]")
        assert pg.inner_text("#titolo-giro") == "Sentito" and pg.is_visible("#gestione") and pg.inner_text("#tasto") == "Ferma"
        pg.click("#nuova")

        # si costruisce da tonalità, velocità e accordi
        pg.click("#apri-crea")
        pg.select_option("#crea-tonica", "9")
        pg.click("#crea-proposte button:has-text(\"Anni '60\")")
        assert pg.eval_on_selector_all("#crea-giro button", "n => n.map(x => x.textContent)") == ["A · 8", "F♯m · 8", "D · 4", "E · 4"]
        pg.screenshot(path=foto / "crea.png")
        assert pg.evaluate("document.querySelector('#crea-tonica').getBoundingClientRect().width > 90")
        pg.set_viewport_size({"width": 844, "height": 390})
        pg.screenshot(path=foto / "crea-orizzontale.png")
        assert pg.evaluate("document.querySelector('#crea-suona').getBoundingClientRect().bottom <= innerHeight")
        pg.set_viewport_size({"width": 390, "height": 844})
        pg.select_option("#crea-tonica", "7")
        assert pg.eval_on_selector_all("#crea-giro button", "n => n.map(x => x.textContent)") == ["G · 8", "Em · 8", "C · 4", "D · 4"]
        pg.click("#crea-minore")
        pg.click("#crea-svuota")
        assert pg.is_disabled("#crea-suona")
        for a in ("Gm", "E♭", "F"):
            pg.click(f"[aria-label='Aggiungi {a}']")
        for _ in range(4):
            pg.click("#crea-batti")
            pg.wait_for_timeout(600)
        pg.click("#crea-suona")
        pg.wait_for_selector(".casella.adesso", timeout=9000)
        assert pg.evaluate(NOMI) == ["Gm", "E♭", "F"] and 70 <= int(pg.inner_text("#bpm").split()[0]) <= 101
        pg.click("#nuova")
        assert pg.evaluate(NOMI) == []

        # da un loop: il giro nasce alla sua velocità
        pg.click("#apri-suoni")
        pg.click("[aria-label='Scarica Hip hop lento']")
        pg.click("[aria-label='Usa Hip hop lento']")
        assert pg.inner_text("#crea-bpm") == "86 bpm" and "Hip hop lento" in pg.inner_text("#crea-loop")
        pg.click("#crea-suona")
        pg.wait_for_selector(".casella.adesso", timeout=9000)
        assert pg.input_value("#loop") == "lg-hiphop"

        # su file: brano MP3 con finale, e loop WAV di battiti interi che si ripete senza stacchi
        def crea(nome):
            with pg.expect_download(timeout=40000) as d:
                pg.click("#file-crea")
            d.value.save_as(tmp_path / nome)
            pg.wait_for_function("document.querySelector('#file-stato').textContent.startsWith('Salvato')")
            return d.value.suggested_filename, *sf.read(tmp_path / nome)

        battiti, bpm = 12, 86  # Gm E♭ F, rimasto dalla volta prima
        pg.click("#esporta")
        pg.fill("#nome-file", "Mio: giro/1")
        assert pg.evaluate("document.querySelector('#file-audio').scrollWidth <= document.querySelector('#file-audio').clientWidth")
        pg.click("#file-volte button:text-is('2')")
        nome, x, sr = crea("a.mp3")
        assert nome == "Mio giro 1.mp3" and sr == 44100 and x.shape[1] == 2
        assert abs(len(x) / sr - (2 * battiti * 60 / bpm + 4)) < 0.3
        assert 0.8 < np.abs(x).max() <= 1.05 and np.sqrt((x ** 2).mean()) > 0.03
        assert np.abs(x[-sr // 10:]).max() < 0.05  # si spegne da solo
        pg.screenshot(path=foto / "file.png")
        pg.click("#file-tipo button[data-esatto='1']")
        nome, w, sr = crea("b.wav")
        assert nome.endswith(".wav") and len(w) == round(2 * battiti * 60 / bpm * sr)
        # il punto di ripetizione non scatta più di quanto la musica faccia già da sola
        salti = np.abs(np.diff(w, axis=0)).max(axis=1)
        assert np.abs(w[0] - w[-1]).max() <= salti.max()
        # le code della fine sono già all'inizio: niente silenzio nei primi 20 ms
        assert np.sqrt((w[:sr // 50] ** 2).mean()) > 0.003
        pg.click("#file-chiudi")

        # nell'app Android: a pezzi verso il telefono, poi si condivide
        pg.evaluate("""() => { window.chiamate = []; window.Capacitor = { isNativePlatform: () => true, nativePromise: async (p, m, o) => {
            chiamate.push([p, m, o.dati ? atob(o.dati).length : o.nome]); return m === 'finisci' ? { dove: 'Musica/Leggio/x.wav' } : {}; } }; }""")
        pg.click("#esporta")
        pg.click("#file-crea")
        pg.wait_for_function("document.querySelector('#file-stato').textContent.includes('Musica/Leggio/x.wav')", timeout=40000)
        pg.click("#file-condividi")
        c = pg.evaluate("chiamate")
        assert [m for _, m, _ in c if m != "scrivi"] == ["inizia", "finisci", "condividi"]
        assert sum(q for _, m, q in c if m == "scrivi") == 44 + len(w) * 4
        assert errori == []
        b.close()
