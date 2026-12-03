"""Decodifica audio con ffmpeg e conversione in MP3."""
from __future__ import annotations

import subprocess
from pathlib import Path

import imageio_ffmpeg
import soundfile as sf

DURATA_MINIMA = 10.0


class ErroreAudio(Exception):
    """Errore con messaggio in italiano, pronto da mostrare all'utente."""


def _ffmpeg(argomenti: list[str]) -> subprocess.CompletedProcess:
    # ffmpeg viene dal pacchetto imageio-ffmpeg: non serve installarlo a mano
    exe = imageio_ffmpeg.get_ffmpeg_exe()
    return subprocess.run([exe, "-y", "-loglevel", "error", *argomenti],
                          capture_output=True, encoding="utf-8", errors="replace")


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
