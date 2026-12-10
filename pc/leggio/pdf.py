"""PDF degli spartiti senza nessuno davanti: la stessa pagina «Stampa» dell'app,
aperta in un Chromium senza finestra e salvata in PDF (A4).

Così il PDF della cartella di lavoro su Drive è identico a quello che si fa a mano
dal menu ⋯ › Stampa / PDF. Serve Playwright con il suo Chromium
(`python -m playwright install chromium`, una volta) oppure un Chromium indicato
da LEGGIO_CHROMIUM.
"""
from __future__ import annotations

import os
import socket
import threading
import time
from pathlib import Path
from urllib.parse import quote

ATTESA_MS = 180_000  # uno spartito lungo, su un PC lento, può metterci un po'
_GUIDA_VISTA = ("try { localStorage.setItem('leggio.guida.libreria', '1');"
                " localStorage.setItem('leggio.guida.suona', '1'); } catch (e) {}")


class ErrorePdf(RuntimeError):
    """Il PDF non si è potuto fare (messaggio in italiano)."""


def _porta_libera() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


class _ServerLocale:
    """Il server di Leggio solo su 127.0.0.1, su una porta libera, in un thread."""

    def __init__(self, cartella: Path):
        import uvicorn

        from .server.app import crea_app
        self.porta = _porta_libera()
        config = uvicorn.Config(crea_app(cartella), host="127.0.0.1", port=self.porta,
                                log_level="warning")
        self.server = uvicorn.Server(config)
        self.thread = threading.Thread(target=self.server.run, daemon=True)

    def __enter__(self):
        self.thread.start()
        fine = time.monotonic() + 30
        while not self.server.started:
            if time.monotonic() > fine or not self.thread.is_alive():
                raise ErrorePdf("Il server interno per i PDF non è partito")
            time.sleep(0.05)
        return f"http://127.0.0.1:{self.porta}"

    def __exit__(self, *_):
        self.server.should_exit = True
        self.thread.join(timeout=10)


def spartiti_pdf(cartella: Path, id: str, uscite: dict[str, Path]) -> list[Path]:
    """Per ogni strumento in `uscite` (concert, sib, mib) salva il PDF dello spartito
    della canzone `id` della libreria `cartella` nel percorso indicato."""
    try:
        from playwright.sync_api import Error as ErrorePlaywright, sync_playwright
    except ImportError as e:
        raise ErrorePdf("Per i PDF serve Playwright: nella cartella pc, "
                        ".venv\\Scripts\\pip install playwright e poi "
                        ".venv\\Scripts\\python.exe -m playwright install chromium") from e
    fatti = []
    with _ServerLocale(Path(cartella)) as base, sync_playwright() as p:
        opzioni = {}
        if os.environ.get("LEGGIO_CHROMIUM"):
            opzioni["executable_path"] = os.environ["LEGGIO_CHROMIUM"]
        try:
            browser = p.chromium.launch(**opzioni)
        except ErrorePlaywright as e:
            raise ErrorePdf("Chromium per i PDF non trovato: nella cartella pc, "
                            ".venv\\Scripts\\python.exe -m playwright install chromium") from e
        try:
            pagina = browser.new_page(viewport={"width": 1100, "height": 1400})
            pagina.add_init_script(_GUIDA_VISTA)
            for strumento, destinazione in uscite.items():
                pagina.goto(f"{base}/#/stampa/{quote(id, safe='')}?tipo=spartito&strumento={strumento}")
                try:
                    pagina.wait_for_selector(f'[data-pronta="spartito:{strumento}"]', timeout=ATTESA_MS)
                except ErrorePlaywright as e:
                    avviso = pagina.locator(".vista-stampa > .avviso")
                    testo = avviso.inner_text() if avviso.count() and avviso.is_visible() else ""
                    raise ErrorePdf(f"Spartito {strumento} non pronto: {testo or 'tempo scaduto'}") from e
                Path(destinazione).parent.mkdir(parents=True, exist_ok=True)
                pagina.pdf(path=str(destinazione), format="A4", print_background=True,
                           prefer_css_page_size=True)
                fatti.append(Path(destinazione))
        finally:
            browser.close()
    return fatti
