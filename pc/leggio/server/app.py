"""Server web di Leggio: libreria, file audio e pagina per il tablet."""
import json
from pathlib import Path

from fastapi import FastAPI, Response
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from . import libreria

WWW = Path(__file__).resolve().parents[3] / "www"


def _non_trovata() -> JSONResponse:
    return JSONResponse({"errore": "Canzone non trovata"}, status_code=404)


def crea_app(cartella: Path | None = None) -> FastAPI:
    app = FastAPI(title="Leggio")

    def cartella_attuale() -> Path:
        return cartella if cartella is not None else libreria.cartella_canzoni()

    def trova(id: str) -> Path | None:
        try:
            return libreria.percorso_canzone(id, cartella_attuale())
        except (KeyError, ValueError):
            return None

    @app.get("/api/canzoni")
    def elenco():
        return libreria.elenco(cartella_attuale())

    @app.get("/api/canzoni/{id}")
    def dettaglio(id: str):
        percorso = trova(id)
        if percorso is None:
            return _non_trovata()
        dati = libreria.carica(id, cartella_attuale()).to_dict()
        mixer = percorso / "mixer.json"
        try:
            dati["mixer"] = json.loads(mixer.read_text(encoding="utf-8")) if mixer.is_file() else {}
        except (OSError, ValueError):
            dati["mixer"] = {}
        return dati

    @app.delete("/api/canzoni/{id}")
    def elimina(id: str):
        if trova(id) is None:
            return _non_trovata()
        libreria.elimina(id, cartella_attuale())
        return Response(status_code=204)

    @app.get("/api/canzoni/{id}/file/{nome}")
    def file(id: str, nome: str):
        percorso = trova(id)
        if percorso is None:
            return _non_trovata()
        if nome not in {f.name for f in percorso.iterdir() if f.is_file()}:
            return JSONResponse({"errore": "File non trovato"}, status_code=404)
        return FileResponse(percorso / nome)

    app.mount("/", StaticFiles(directory=WWW, html=True), name="www")
    return app
