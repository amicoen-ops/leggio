"""Libreria delle canzoni: una cartella per canzone, con song.json dentro."""
import logging
import os
import re
import shutil
from pathlib import Path

from ..modello import Song, carica_json

_ID_VALIDO = re.compile(r"[a-z0-9-]+")
_log = logging.getLogger("leggio.libreria")


def cartella_canzoni() -> Path:
    """Cartella della libreria (LEGGIO_CANZONI, altrimenti ~/Documents/Leggio/canzoni); la crea."""
    valore = os.environ.get("LEGGIO_CANZONI")
    cartella = Path(valore) if valore else Path.home() / "Documents" / "Leggio" / "canzoni"
    cartella.mkdir(parents=True, exist_ok=True)
    return cartella


def _cartella_canzone(id: str, cartella: Path | None) -> Path:
    if not _ID_VALIDO.fullmatch(id):
        raise ValueError(f"Identificativo non valido: {id!r}")
    percorso = (cartella or cartella_canzoni()) / id
    if not (percorso / "song.json").is_file():
        raise KeyError(id)
    return percorso


def percorso_canzone(id: str, cartella: Path | None = None) -> Path:
    """Cartella di una canzone pronta. KeyError se manca, ValueError se l'id non è valido."""
    return _cartella_canzone(id, cartella)


def elenco(cartella: Path | None = None) -> list[dict]:
    voci = []
    for sotto in (cartella or cartella_canzoni()).iterdir():
        if not (sotto / "song.json").is_file():
            continue
        if not _ID_VALIDO.fullmatch(sotto.name):
            # non si potrebbe aprire né eliminare: meglio non mostrarla
            _log.warning("Cartella %r saltata: il nome deve avere solo minuscole, cifre e trattini",
                         sotto.name)
            continue
        try:
            song = carica_json(sotto / "song.json")
        except (OSError, ValueError, KeyError):
            continue  # file rovinato: non blocca l'elenco
        voci.append({
            "id": sotto.name,
            "titolo": song.titolo,
            "artista": song.artista,
            "durata": song.durata,
            "tonalita": song.tonalita,
            "fonte_testo": song.fonte_testo,
            "tracce": [t.id for t in song.tracce],
        })
    return sorted(voci, key=lambda v: (v["titolo"].casefold(), v["id"]))


def carica(id: str, cartella: Path | None = None) -> Song:
    return carica_json(_cartella_canzone(id, cartella) / "song.json")


def elimina(id: str, cartella: Path | None = None) -> None:
    shutil.rmtree(_cartella_canzone(id, cartella))
