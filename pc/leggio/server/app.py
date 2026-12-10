"""Server web di Leggio: libreria, file audio e pagina per il tablet."""
import dataclasses
import json
from pathlib import Path

import tempfile
import threading
from typing import Any

from fastapi import Body, FastAPI, File, Form, Request, Response, UploadFile
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from .. import modifica as modulo_modifica, pipeline, scarica_link, spartito, vista as modulo_vista
from ..audio import ErroreLeggio
from ..armonia import STRUMENTI
from . import coda as modulo_coda
from . import libreria

WWW = Path(__file__).resolve().parents[3] / "www"


def _non_trovata() -> JSONResponse:
    return JSONResponse({"errore": "Canzone non trovata"}, status_code=404)


def crea_app(cartella: Path | None = None, elabora=pipeline.elabora,
             scarica=scarica_link.scarica) -> FastAPI:
    app = FastAPI(title="Leggio")
    base = cartella if cartella is not None else libreria.cartella_canzoni()
    coda = modulo_coda.Coda(base, elabora, scarica)
    blocco_scrittura = threading.Lock()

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
        dati["id"] = id  # l'identità è il nome della cartella (song.json può avere un altro id)
        dati["modificata"] = libreria.modificata(id, cartella_attuale())
        mixer = percorso / "mixer.json"
        try:
            dati["mixer"] = json.loads(mixer.read_text(encoding="utf-8")) if mixer.is_file() else {}
        except (OSError, ValueError):
            dati["mixer"] = {}
        return dati

    def _strumento_errato() -> JSONResponse:
        return JSONResponse({"errore": "Strumento non valido"}, status_code=422)

    @app.get("/api/canzoni/{id}/vista")
    def vista(id: str, strumento: str = "concert", doremi: bool = False):
        if trova(id) is None:
            return _non_trovata()
        if strumento not in STRUMENTI:
            return _strumento_errato()
        song = libreria.carica(id, cartella_attuale())
        return modulo_vista.vista(song, strumento, doremi)

    @app.get("/api/canzoni/{id}/spartito")
    def spartito_xml(id: str, strumento: str = "concert"):
        if trova(id) is None:
            return _non_trovata()
        if strumento not in STRUMENTI:
            return _strumento_errato()
        song = libreria.carica(id, cartella_attuale())
        return Response(spartito.musicxml(song, strumento),
                        media_type="application/vnd.recordare.musicxml+xml")

    @app.get("/api/canzoni/{id}/spartito/battute")
    def spartito_battute(id: str):
        if trova(id) is None:
            return _non_trovata()
        song = libreria.carica(id, cartella_attuale())
        return {"battute": spartito.tempi_battute(song)}

    @app.get("/api/canzoni/{id}/spartito/impostazioni")
    def spartito_impostazioni(id: str, strumento: str = "concert"):
        if trova(id) is None:
            return _non_trovata()
        if strumento not in STRUMENTI:
            return _strumento_errato()
        song = libreria.carica(id, cartella_attuale())
        return {"griglia": song.griglia, **spartito.ottava_spartito(song, strumento)}

    @app.post("/api/canzoni/{id}/modifica")
    def modifica_canzone(id: str, corpo: Any = Body(None)):
        # funzione normale: FastAPI la esegue in un thread, così il ricalcolo dello
        # spartito (qualche secondo) non ferma le altre richieste
        if trova(id) is None:
            return _non_trovata()
        with blocco_scrittura:  # due modifiche insieme non si perdono a vicenda
            song = libreria.carica(id, cartella_attuale())
            try:
                nuova = modulo_modifica.applica(song, corpo)
            except modulo_modifica.ErroreModifica as e:
                return JSONResponse({"errore": str(e)}, status_code=422)
            libreria.salva_modificata(id, nuova, cartella_attuale())
        return {"modificata": True}

    @app.post("/api/canzoni/{id}/ripristina")
    def ripristina(id: str):
        if trova(id) is None:
            return _non_trovata()
        with blocco_scrittura:
            if not libreria.ripristina(id, cartella_attuale()):
                return JSONResponse({"errore": "La canzone non è stata modificata"},
                                    status_code=404)
        return {"modificata": False}

    @app.put("/api/canzoni/{id}/mixer")
    async def salva_mixer(id: str, richiesta: Request):
        percorso = trova(id)
        if percorso is None:
            return _non_trovata()
        try:
            corpo = await richiesta.json()
        except ValueError:
            corpo = None
        validi = {t.id for t in libreria.carica(id, cartella_attuale()).tracce} \
            or {"base", "voce"}
        if not isinstance(corpo, dict) or not corpo:
            return JSONResponse({"errore": "Volumi non validi"}, status_code=422)
        for traccia, volume in corpo.items():
            if traccia not in validi:
                return JSONResponse({"errore": f"Traccia sconosciuta: {traccia}"}, status_code=422)
            if isinstance(volume, bool) or not isinstance(volume, (int, float)) \
                    or not 0 <= volume <= 1:
                return JSONResponse({"errore": "Il volume va da 0 a 1"}, status_code=422)
        file = percorso / "mixer.json"
        try:
            attuale = json.loads(file.read_text(encoding="utf-8")) if file.is_file() else {}
        except (OSError, ValueError):
            attuale = {}
        attuale = {k: v for k, v in attuale.items() if k in validi} if isinstance(attuale, dict) else {}
        attuale.update({k: float(v) for k, v in corpo.items()})
        file.write_text(json.dumps(attuale), encoding="utf-8")
        return attuale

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

    @app.post("/api/canzoni", status_code=202)
    async def carica(file: UploadFile = File(...), togli_sax: bool = Form(False),
                     veloce: bool = Form(False), testo: str = Form(""),
                     senza_internet: bool = Form(False)):
        opzioni = pipeline.Opzioni(
            qualita="veloce" if veloce else "alta", testo_incollato=testo.strip() or None,
            testo_online=not senza_internet, togli_sax=togli_sax)
        totale = 0
        with tempfile.NamedTemporaryFile(dir=base, prefix=".carica-", delete=False) as tmp:
            temporaneo = Path(tmp.name)
            try:
                while blocco := await file.read(1024 * 1024):
                    totale += len(blocco)
                    if totale > modulo_coda.LIMITE_BYTE:
                        raise OverflowError
                    tmp.write(blocco)
            except OverflowError:
                tmp.close()
                temporaneo.unlink(missing_ok=True)
                return JSONResponse({"errore": "File troppo grande"}, status_code=413)
            except BaseException:
                temporaneo.unlink(missing_ok=True)
                raise
        return dataclasses.asdict(coda.aggiungi(temporaneo, file.filename or "canzone", opzioni))

    @app.post("/api/canzoni/link", status_code=202)
    def carica_link(corpo: dict = Body(...)):
        """Come il caricamento, ma da un link YouTube: l'audio lo scarica officina."""
        if not isinstance(corpo, dict) or not isinstance(corpo.get("url"), str):
            return JSONResponse({"errore": scarica_link.MSG_LINK}, status_code=400)
        testo = corpo.get("testo") if isinstance(corpo.get("testo"), str) else ""
        opzioni = pipeline.Opzioni(
            qualita="veloce" if corpo.get("veloce") is True else "alta",
            testo_incollato=testo.strip() or None,
            testo_online=corpo.get("senza_internet") is not True,
            togli_sax=corpo.get("togli_sax") is True)
        try:
            return dataclasses.asdict(coda.aggiungi_link(corpo["url"], opzioni))
        except ErroreLeggio as e:
            return JSONResponse({"errore": str(e)}, status_code=400)

    @app.get("/api/lavori")
    def lavori():
        return [dataclasses.asdict(l) for l in coda.lavori()]

    @app.delete("/api/lavori/{id}")
    def elimina_lavoro(id: str):
        esito = coda.elimina(id)
        if esito == "non_trovato":
            return JSONResponse({"errore": "Lavoro non trovato"}, status_code=404)
        if esito == "non_errore":
            return JSONResponse({"errore": "Si possono togliere solo i lavori con errore"}, status_code=409)
        return Response(status_code=204)

    app.mount("/", StaticFiles(directory=WWW, html=True), name="www")
    return app
