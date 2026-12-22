"""La band e il menu «Suoni e loop» nel browser vero. Serve prima `npm run prepara`.

Il catalogo si legge dalla cartella catalogo/ del progetto al posto di GitHub.
"""
import json
import os
from pathlib import Path

import numpy as np
import pytest
import soundfile as sf
from test_e2e_ascolta import APP, CHROMIUM, sito  # noqa: F401

pytestmark = [pytest.mark.e2e, pytest.mark.skipif(not (APP / "vendor/soundtouch/soundtouch.js").exists(), reason="manca «npm run prepara»")]
CATALOGO = APP.parent / "catalogo"

# tutto quello che va all'altoparlante passa anche da un misuratore
MISURA = """
const vecchio = AudioNode.prototype.connect;
AudioNode.prototype.connect = function (dove, ...a) {
  if (dove instanceof AudioDestinationNode && this.context instanceof AudioContext) {
    const m = window.misuratore = new AnalyserNode(this.context, { fftSize: 32768 }); vecchio.call(this, m);
  }
  return vecchio.call(this, dove, ...a);
};
window.livello = () => { const x = new Float32Array(32768); misuratore.getFloatTimeDomainData(x);
  return [Math.max(...x.map(Math.abs)), Math.sqrt(x.reduce((t, v) => t + v * v, 0) / x.length)]; };
"""


def test_band_menu_e_loop(sito, tmp_path):  # noqa: F811
    from playwright.sync_api import sync_playwright

    foto = Path(os.environ.get("LEGGIO_SCREENSHOT", tmp_path))
    foto.mkdir(parents=True, exist_ok=True)
    t = np.arange(int(44100 * 8 * 60 / 90)) / 44100
    sf.write(tmp_path / "Mio_loop_90bpm.wav", 0.3 * np.sin(2 * np.pi * 220 * t) * np.exp(-9 * (t % (60 / 90))), 44100)
    (tmp_path / "rotto.wav").write_bytes(b"non sono un audio")
    brano = {"nome": "Prova", "quando": 1, "tonalita": {"tonica": 9, "minore": False, "relativa": 9}, "bpm": 110,
             "giri": [[{"accordo": a, "battiti": 4} for a in (9, 18, 2, 4)], [{"accordo": a, "battiti": 4} for a in (2, 4)]]}
    richieste = []

    def risponde(r):
        nome = r.request.url.split("/main/catalogo/")[1]
        richieste.append(nome)
        r.fulfill(path=CATALOGO / nome, headers={"access-control-allow-origin": "*"})

    with sync_playwright() as p:
        b = p.chromium.launch(executable_path=CHROMIUM, args=["--autoplay-policy=no-user-gesture-required"])
        cx = b.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2)
        cx.route("https://raw.githubusercontent.com/**", risponde)
        pg = cx.new_page()
        errori = []
        pg.on("pageerror", lambda e: errori.append(str(e)))
        pg.on("console", lambda m: errori.append(m.text) if m.type == "error" else None)
        pg.add_init_script(MISURA)
        pg.goto(f"{sito}/ascolta.html")
        pg.evaluate("b => localStorage.setItem('leggio.ascolta.salvati', JSON.stringify([b]))", brano)
        pg.reload()
        pg.click("#elenco .voce")
        pg.click("#tasto")
        pg.wait_for_selector(".casella.adesso", timeout=8000)
        livelli = {}
        for stile in pg.eval_on_selector_all("#stile option", "o => o.map(x => x.value)"):
            pg.select_option("#stile", stile)
            pg.wait_for_timeout(1700)
            livelli[stile] = [round(v, 2) for v in pg.evaluate("livello()")]
        print(livelli)
        assert all(0.1 < picco <= 1.0 and 0.03 < medio < 0.4 for picco, medio in livelli.values()), livelli
        # spegnendo tutto resta il silenzio
        for x in ("batteria", "basso", "chitarra"):
            pg.click(f"#band [data-parte={x}]")
        pg.wait_for_timeout(1300)
        assert pg.evaluate("livello()")[1] < 0.005
        pg.select_option("#stile", "bossa")

        # menu: si ascolta, si scarica, si usa
        pg.select_option("#loop", "altri")
        pg.wait_for_selector("#lista-suoni .suono")
        assert pg.locator("#lista-suoni .suono").count() == 21
        pg.screenshot(path=foto / "menu-loop.png")
        pg.click("[aria-label='Ascolta Conga tumbao']")
        pg.wait_for_function("window.livello()[1] > 0.02", timeout=5000)
        assert pg.inner_text("#tasto") == "Suona"  # la band si ferma per far sentire l'anteprima
        pg.click("[aria-label='Ferma Conga tumbao']")
        pg.click("[aria-label='Scarica Conga tumbao']")
        pg.click("[aria-label='Usa Conga tumbao']")
        pg.click("[data-scheda=strumento]")
        assert pg.locator("#lista-suoni .suono").count() == 4
        pg.click("[aria-label='Scarica Contrabbasso']")
        pg.click("[aria-label='Usa Contrabbasso']")
        pg.screenshot(path=foto / "menu-strumenti.png")
        # un loop proprio, e un file che non è audio
        pg.click("[data-scheda=loop]")
        pg.set_input_files("#file-loop", tmp_path / "rotto.wav")
        pg.wait_for_function("document.querySelector('#stato-suoni').textContent.includes('non è un audio')")
        pg.set_input_files("#file-loop", tmp_path / "Mio_loop_90bpm.wav")
        pg.wait_for_function("document.querySelector('#stato-suoni').textContent.includes('90 bpm, 8 battiti')")
        assert "Mio loop 90bpm" in pg.locator("#lista-suoni .suono").first.inner_text()
        pg.screenshot(path=foto / "menu-mio.png")
        pg.click("#chiudi-suoni")

        # senza rete, dopo aver riaperto: stile, loop e strumento ci sono ancora e suonano a tempo
        pg.reload()
        cx.unroute("https://raw.githubusercontent.com/**")
        cx.route("https://raw.githubusercontent.com/**", lambda r: r.abort())
        pg.click("#elenco .voce")
        assert pg.input_value("#stile") == "bossa" and pg.input_value("#loop") == "lg-conga"
        pg.click("#tasto")
        pg.wait_for_selector(".casella.adesso", timeout=8000)
        pg.wait_for_timeout(1200)
        assert pg.evaluate("livello()")[1] > 0.02  # solo il loop: la band è spenta
        pg.click("#band [data-parte=basso]")
        pg.click("#veloce")
        pg.wait_for_timeout(2500)
        assert pg.evaluate("livello()")[1] > 0.03
        pg.click("#volumi summary")
        pg.screenshot(path=foto / "band.png")
        pg.set_viewport_size({"width": 844, "height": 390})
        assert pg.evaluate("document.documentElement.scrollWidth <= innerWidth")
        pg.set_viewport_size({"width": 390, "height": 844})
        # chi suona il basso non ha il basso della band
        pg.click("button[data-strumento=basso]")
        assert pg.is_disabled("#band [data-parte=basso]")
        pg.click("#apri-suoni")
        pg.wait_for_function("document.querySelector('#stato-suoni').textContent.includes('Senza rete')")
        pg.click("[aria-label='Togli Conga tumbao']")
        pg.wait_for_selector("[aria-label='Scarica Conga tumbao']")
        pg.click("#chiudi-suoni")
        assert pg.input_value("#loop") == ""
        assert [e for e in errori if "ERR_FAILED" not in e] == []
        assert "loop/conga.ogg" in richieste
        b.close()
    print(json.dumps(livelli))
