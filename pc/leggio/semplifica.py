"""Versione «semplice» di una canzone per sax e tromba: tonalità comoda, base trasposta.

Si sposta tutta la canzone (note, accordi, tonalità e la base mp3) di qualche
semitono, quanto basta perché lo spartito scritto per Si♭ e per Mi♭ abbia meno
alterazioni in chiave possibile. Una sola base vale per tutti e due gli strumenti.
Lo spartito usa la griglia 1/4 (al massimo una nota per quarto).
"""
from __future__ import annotations

from dataclasses import replace
from pathlib import Path

from .armonia import STRUMENTI, trasporta, tonalita_scritta
from .modello import Accordo, Nota, Riga, Song

MASSIMO = 3          # semitoni al massimo, su o giù: oltre la base suona innaturale
GRIGLIA_SEMPLICE = 4
_DIESIS_IN_CHIAVE = {"C": 0, "G": 1, "D": 2, "A": 3, "E": 4, "B": 5, "F#": 6, "C#": 7,
                     "F": -1, "Bb": -2, "Eb": -3, "Ab": -4, "Db": -5, "Gb": -6, "Cb": -7}


def alterazioni(tonalita: str) -> int:
    """Quante alterazioni in chiave (diesis o bemolli) ha la tonalità. Le minori
    hanno l'armatura della relativa maggiore."""
    minore = tonalita.endswith("m")
    tonica = tonalita[:-1] if minore else tonalita
    if minore:
        tonica = tonalita_scritta(tonica, 3)  # relativa maggiore, nella grafia giusta
    if tonica not in _DIESIS_IN_CHIAVE:
        tonica = tonalita_scritta(tonica, 0)
    return abs(_DIESIS_IN_CHIAVE[tonica])


def costo(tonalita: str, spostamento: int) -> int:
    """Alterazioni in chiave di Si♭ più quelle di Mi♭, con la canzone spostata."""
    concert = tonalita_scritta(tonalita, spostamento)
    return sum(alterazioni(tonalita_scritta(concert, STRUMENTI[s])) for s in ("sib", "mib"))


def trasposizione_comoda(tonalita: str, massimo: int = MASSIMO) -> int:
    """Semitoni (−massimo…+massimo) che rendono lo spartito più facile per Si♭ e Mi♭.

    A parità di alterazioni vince lo spostamento più piccolo, poi quello verso il
    basso (la base trasposta in giù suona più naturale)."""
    return min(range(-massimo, massimo + 1), key=lambda s: (costo(tonalita, s), abs(s), s))


def trasporta_song(song: Song, semitoni: int) -> Song:
    """Tutta la canzone spostata di `semitoni`: note, accordi (anche nelle righe),
    tonalità. Griglia semplice; ottave dello spartito di nuovo automatiche."""
    if semitoni == 0:
        return replace(song, griglia=GRIGLIA_SEMPLICE, ottave={})
    nuova = tonalita_scritta(song.tonalita, semitoni)

    def simbolo(s: str) -> str:
        return s if s == "N" else trasporta(s, semitoni, nuova)

    return replace(
        song,
        tonalita=nuova,
        accordi=[Accordo(a.inizio, a.fine, simbolo(a.simbolo)) for a in song.accordi],
        righe=[Riga(list(r.parole), {k: simbolo(v) for k, v in r.accordi.items()},
                    [simbolo(s) for s in r.strumentale]) for r in song.righe],
        note=[Nota(n.midi + semitoni, n.inizio, n.fine) for n in song.note],
        griglia=GRIGLIA_SEMPLICE,
        ottave={},
    )


def trasporta_audio(sorgente: Path, destinazione: Path, semitoni: int) -> None:
    """Base mp3 spostata di `semitoni` senza cambiare velocità (Rubber Band, via pedalboard).
    Con 0 semitoni la base si copia com'è."""
    import shutil

    if semitoni == 0:
        shutil.copyfile(sorgente, destinazione)
        return
    from pedalboard import time_stretch
    from pedalboard.io import AudioFile

    with AudioFile(str(sorgente)) as f:
        audio, sr = f.read(f.frames), f.samplerate
    spostato = time_stretch(audio, sr, stretch_factor=1.0, pitch_shift_in_semitones=float(semitoni),
                            high_quality=True)
    with AudioFile(str(destinazione), "w", sr, spostato.shape[0], quality="V0") as f:
        f.write(spostato)
