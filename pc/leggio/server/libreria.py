"""Libreria delle canzoni: una cartella per canzone, con song.json dentro."""
import json
import logging
import os
import re
import shutil
from pathlib import Path

from ..modello import Song, carica_json

_ID_VALIDO = re.compile(r"[a-z0-9-]+")
_log = logging.getLogger("leggio.libreria")


def _cartella_documenti() -> Path:
    """Cartella Documenti vera: su Windows la chiede al sistema (può essere su OneDrive)."""
    if os.name == "nt":
        try:
            import ctypes
            import uuid

            # FOLDERID_Documents
            guid = uuid.UUID("{FDD39AD0-238F-46AF-ADB4-6C85480369C7}")
            buf = (ctypes.c_byte * 16).from_buffer_copy(guid.bytes_le)
            percorso = ctypes.c_wchar_p()
            esito = ctypes.windll.shell32.SHGetKnownFolderPath(
                ctypes.byref(buf), 0, None, ctypes.byref(percorso))
            if esito == 0 and percorso.value:
                trovato = Path(percorso.value)
                ctypes.windll.ole32.CoTaskMemFree(percorso)
                return trovato
        except (OSError, AttributeError, ValueError):
            pass
    return Path.home() / "Documents"


def cartella_canzoni() -> Path:
    """Cartella della libreria: LEGGIO_CANZONI, altrimenti Documenti/Leggio/canzoni
    (se Documenti non si può usare, la cartella utente/Leggio/canzoni). La crea."""
    valore = os.environ.get("LEGGIO_CANZONI")
    if valore:
        cartella = Path(valore)
        cartella.mkdir(parents=True, exist_ok=True)
        return cartella
    cartella = _cartella_documenti() / "Leggio" / "canzoni"
    try:
        cartella.mkdir(parents=True, exist_ok=True)
    except OSError as e:
        ripiego = Path.home() / "Leggio" / "canzoni"
        _log.warning("Non riesco a usare %s (%s): uso %s", cartella, e, ripiego)
        ripiego.mkdir(parents=True, exist_ok=True)
        cartella = ripiego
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


ORIGINALE = "song.originale.json"


def _scrivi_sicuro(file: Path, testo: str) -> None:
    """Scrive in un file temporaneo accanto e poi lo sostituisce: mai un file a metà."""
    tmp = file.with_name(f".{file.name}.tmp")
    tmp.write_text(testo, encoding="utf-8")
    os.replace(tmp, file)


def salva_modificata(id: str, song: Song, cartella: Path | None = None) -> None:
    """Salva una canzone modificata a mano. Alla prima modifica tiene una copia
    di song.json com'era (song.originale.json), per «Torna all'originale».
    Riscrive anche melodia.musicxml (Concert), che segue la canzone."""
    from .. import spartito  # qui: music21 serve solo quando si modifica

    percorso = _cartella_canzone(id, cartella)
    originale = percorso / ORIGINALE
    if not originale.is_file():
        shutil.copyfile(percorso / "song.json", originale)
    _scrivi_sicuro(percorso / "song.json",
                   json.dumps(song.to_dict(), ensure_ascii=False, indent=2))
    try:
        _scrivi_sicuro(percorso / "melodia.musicxml", spartito.musicxml(song, "concert"))
    except Exception as e:  # lo spartito non è indispensabile: la modifica resta salvata
        _log.warning("melodia.musicxml non riscritto per %s: %s", id, e)


def modificata(id: str, cartella: Path | None = None) -> bool:
    return (_cartella_canzone(id, cartella) / ORIGINALE).is_file()


def ripristina(id: str, cartella: Path | None = None) -> bool:
    """Rimette la canzone com'era prima delle modifiche. False se non era modificata."""
    from .. import spartito

    percorso = _cartella_canzone(id, cartella)
    originale = percorso / ORIGINALE
    if not originale.is_file():
        return False
    os.replace(originale, percorso / "song.json")
    try:
        _scrivi_sicuro(percorso / "melodia.musicxml",
                       spartito.musicxml(carica_json(percorso / "song.json"), "concert"))
    except Exception as e:
        _log.warning("melodia.musicxml non riscritto per %s: %s", id, e)
    return True
