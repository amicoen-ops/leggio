"""Scarica i pesi dei modelli che mancano in pc/modelli/ (comando `python -m leggio modelli`).

Ogni file si scarica in un file temporaneo accanto, si controlla con lo sha256
(tabella dei pesi in docs/prove/2026-12-confronto-modelli.md) e solo allora
prende il suo nome: un download interrotto non lascia mai un peso a metà.
I file già presenti non si riscaricano. I separatori li scarica audio-separator
(sa da dove prendere i file e la loro configurazione); Whisper lo scarica
faster-whisper da solo al primo uso.
"""
from __future__ import annotations

import hashlib
import os
import sys
import urllib.request
import zipfile
from pathlib import Path

from . import accordi, melodia, separazione

URL_BTC = "https://raw.githubusercontent.com/jayg996/BTC-ISMIR19/master/test/btc_model_large_voca.pt"
SHA_BTC = "1673d23f8f9a55ae7f9e8b80a51da616debb22675b8d8b67ea6ce0ef37b0ab51"
URL_RMVPE = "https://github.com/yxlllc/RMVPE/releases/download/230917/rmvpe.zip"
SHA_RMVPE_ZIP = "54ae40d9c066d998b94574f6ef0deea19ed1565bd655b3f0d9b1ad612fb5309c"
SHA_RMVPE = "19dc1809cf4cdb0a18db93441816bc327e14e5644b72eeaae5220560c6736fe2"
SHA_ROFORMER = "87201f4d31afb5bc79993230fc49446918425574db48c01c405e44f365c7559e"
BLOCCO = 1 << 20


class ErroreDownload(RuntimeError):
    """Download non riuscito o file diverso da quello atteso (messaggio in italiano)."""


def sha256(file: Path) -> str:
    h = hashlib.sha256()
    with open(file, "rb") as f:
        for pezzo in iter(lambda: f.read(BLOCCO), b""):
            h.update(pezzo)
    return h.hexdigest()


def scarica(url: str, dest: Path, sha: str, stampa=print) -> Path:
    """Scarica `url` in `dest` controllando lo sha256. Già presente e giusto: niente."""
    dest = Path(dest)
    if dest.is_file() and sha256(dest) == sha:
        stampa(f"  {dest.name}: già presente")
        return dest
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_name(f".{dest.name}.scarico")
    try:
        with urllib.request.urlopen(url, timeout=60) as r, open(tmp, "wb") as f:
            totale = int(r.headers.get("Content-Length") or 0)
            fatto, ultimo = 0, -1
            for pezzo in iter(lambda: r.read(BLOCCO), b""):
                f.write(pezzo)
                fatto += len(pezzo)
                if totale:
                    perc = fatto * 100 // totale
                    if perc // 10 != ultimo:
                        ultimo = perc // 10
                        stampa(f"  {dest.name}: {perc}% di {totale / 1048576:.0f} MB")
        trovato = sha256(tmp)
        if trovato != sha:
            raise ErroreDownload(
                f"{dest.name}: il file scaricato non è quello atteso (sha256 {trovato[:12]}…, "
                f"atteso {sha[:12]}…). Non lo uso: riprova più tardi.")
        os.replace(tmp, dest)
        stampa(f"  {dest.name}: scaricato e controllato")
        return dest
    except OSError as e:
        raise ErroreDownload(f"{dest.name}: download non riuscito da {url} ({e})") from e
    finally:
        tmp.unlink(missing_ok=True)


def estrai(zip_file: Path, interno: str, dest: Path, sha: str) -> Path:
    """Estrae il file `interno` (il primo con quel nome) dallo zip in `dest`, con sha256."""
    tmp = dest.with_name(f".{dest.name}.estraggo")
    try:
        with zipfile.ZipFile(zip_file) as z:
            nome = next((n for n in z.namelist() if n.rsplit("/", 1)[-1] == interno), None)
            if nome is None:
                raise ErroreDownload(f"{zip_file.name}: dentro non c'è {interno}")
            with z.open(nome) as sorgente, open(tmp, "wb") as f:
                for pezzo in iter(lambda: sorgente.read(BLOCCO), b""):
                    f.write(pezzo)
        if sha256(tmp) != sha:
            raise ErroreDownload(f"{dest.name}: il file estratto non è quello atteso")
        os.replace(tmp, dest)
        return dest
    finally:
        tmp.unlink(missing_ok=True)


def _separatori(lavori: list[str], stampa) -> None:
    """Separatori con audio-separator (scarica pesi e configurazione nella cartella)."""
    mancanti = [l for l in lavori if any(not p.is_file() for p in separazione.pesi_richiesti(l))]
    if not mancanti:
        stampa("  separatori: già presenti")
        return
    from .audio import assicura_ffmpeg
    assicura_ffmpeg()
    from audio_separator.separator import Separator
    separazione.CARTELLA_MODELLI.mkdir(parents=True, exist_ok=True)
    sep = Separator(model_file_dir=str(separazione.CARTELLA_MODELLI))
    for lavoro in mancanti:
        stampa(f"  separatore «{lavoro}»: {separazione.MODELLI[lavoro]} (può volerci un po')")
        sep.load_model(separazione.MODELLI[lavoro])
    roformer = separazione.CARTELLA_MODELLI / "vocals_mel_band_roformer.ckpt"
    if "alta" in mancanti and roformer.is_file() and sha256(roformer) != SHA_ROFORMER:
        roformer.unlink()
        raise ErroreDownload("vocals_mel_band_roformer.ckpt: il file scaricato non è quello atteso. "
                             "L'ho tolto: riprova più tardi.")


def scarica_tutto(sax: bool = False, veloce: bool = False, stampa=print) -> None:
    """Tutti i pesi per la qualità normale (voce e cori), più sax e veloce se chiesti."""
    stampa("Accordi (BTC, 12 MB)")
    scarica(URL_BTC, accordi.PESI_BTC, SHA_BTC, stampa)

    stampa("Melodia (RMVPE, 340 MB)")
    if melodia.PESI_RMVPE.is_file() and sha256(melodia.PESI_RMVPE) == SHA_RMVPE:
        stampa("  rmvpe.pt: già presente")
    else:
        zip_file = melodia.PESI_RMVPE.with_name("rmvpe.zip")
        scarica(URL_RMVPE, zip_file, SHA_RMVPE_ZIP, stampa)
        estrai(zip_file, "model.pt", melodia.PESI_RMVPE, SHA_RMVPE)
        zip_file.unlink(missing_ok=True)
        stampa("  rmvpe.pt: estratto e controllato")

    lavori = ["alta", "cori"] + (["sax"] if sax else []) + (["veloce"] if veloce else [])
    stampa("Separazione (voce 913 MB, cori" + (", sax" if sax else "") +
           (", veloce" if veloce else "") + ")")
    _separatori(lavori, stampa)
    stampa("Fatto. Il modello del testo (Whisper) si scarica da solo la prima volta che serve.")


def main(sax: bool = False, veloce: bool = False) -> int:
    try:
        scarica_tutto(sax, veloce)
    except ErroreDownload as e:
        print(f"Errore: {e}", file=sys.stderr)
        return 1
    return 0
