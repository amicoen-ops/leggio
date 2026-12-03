"""Decodifica audio con ffmpeg e conversione in MP3."""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path

import imageio_ffmpeg
import soundfile as sf

DURATA_MINIMA = 10.0


class ErroreLeggio(Exception):
    """Errore previsto, con messaggio in italiano pronto da mostrare all'utente
    (il comando lo stampa senza traceback)."""


class ErroreAudio(ErroreLeggio):
    """File audio non leggibile, troppo corto o MP3 non scrivibile."""


def _ffmpeg(argomenti: list[str]) -> subprocess.CompletedProcess:
    # ffmpeg viene dal pacchetto imageio-ffmpeg: non serve installarlo a mano
    exe = imageio_ffmpeg.get_ffmpeg_exe()
    return subprocess.run([exe, "-y", "-loglevel", "error", *argomenti],
                          capture_output=True, encoding="utf-8", errors="replace")


def cartella_cache() -> Path:
    """Cartella dei file di appoggio di Leggio fuori dal repository
    (Windows: %LOCALAPPDATA%\\Leggio; altrove: ~/.cache/leggio)."""
    if os.name == "nt":
        base = os.environ.get("LOCALAPPDATA") or str(Path.home() / "AppData" / "Local")
        return Path(base) / "Leggio"
    return Path(os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache") / "leggio"


def assicura_ffmpeg(cartella: Path | None = None) -> Path:
    """Rende `ffmpeg` raggiungibile da PATH anche dove non è installato.

    Alcune librerie (audio-separator, pydub, stable-ts) cercano un programma
    chiamato `ffmpeg` sul PATH. Si usa quello del pacchetto imageio-ffmpeg: lo si
    collega (o copia) come `ffmpeg.exe` / `ffmpeg` nella cartella `cartella`
    (predefinita: `cartella_cache()/ffmpeg`), messa in testa a PATH. Si può
    chiamare più volte. Ritorna il percorso del programma."""
    nome = "ffmpeg.exe" if os.name == "nt" else "ffmpeg"
    cartella = Path(cartella) if cartella is not None else cartella_cache() / "ffmpeg"
    sorgente = Path(imageio_ffmpeg.get_ffmpeg_exe())
    dest = cartella / nome
    if not (dest.is_file() and dest.stat().st_size == sorgente.stat().st_size):
        cartella.mkdir(parents=True, exist_ok=True)
        provvisorio = cartella / (nome + ".parziale")
        provvisorio.unlink(missing_ok=True)
        try:
            os.link(sorgente, provvisorio)  # nessuna copia se sono sullo stesso disco
        except OSError:
            shutil.copy2(sorgente, provvisorio)
        os.replace(provvisorio, dest)
    altri = [p for p in os.environ.get("PATH", "").split(os.pathsep)
             if p and os.path.normcase(p) != os.path.normcase(str(cartella))]
    os.environ["PATH"] = os.pathsep.join([str(cartella)] + altri)
    # pydub cerca ffmpeg una volta sola, quando viene importato
    pydub = sys.modules.get("pydub")
    if pydub is not None:
        pydub.AudioSegment.converter = str(dest)
    return dest


def decodifica(sorgente: Path, dest_wav: Path) -> float:
    """Converte qualunque audio in WAV 44,1 kHz stereo 16 bit. Ritorna la durata in secondi."""
    sorgente, dest_wav = Path(sorgente), Path(dest_wav)
    esito = _ffmpeg(["-i", str(sorgente), "-vn", "-ar", "44100", "-ac", "2",
                     "-c:a", "pcm_s16le", str(dest_wav)])
    if esito.returncode != 0 or not dest_wav.exists():
        dest_wav.unlink(missing_ok=True)
        dettaglio = esito.stderr.strip().splitlines()[-1] if esito.stderr.strip() else "errore sconosciuto"
        raise ErroreAudio(f"File audio non leggibile: {sorgente.name} ({dettaglio})")
    durata = sf.info(str(dest_wav)).duration
    if durata < DURATA_MINIMA:
        dest_wav.unlink(missing_ok=True)
        raise ErroreAudio("Canzone troppo corta (meno di 10 secondi)")
    return float(durata)


def in_mp3(wav: Path, mp3: Path, kbps: int = 192) -> None:
    """Converte un WAV in MP3 con il bitrate dato."""
    esito = _ffmpeg(["-i", str(wav), "-vn", "-c:a", "libmp3lame", "-b:a", f"{kbps}k", str(mp3)])
    if esito.returncode != 0 or not Path(mp3).exists():
        Path(mp3).unlink(missing_ok=True)
        raise ErroreAudio(f"Impossibile creare il file MP3 da {Path(wav).name}")
