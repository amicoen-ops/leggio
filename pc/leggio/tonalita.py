"""Tonalità: profili di Krumhansl-Schmuckler su accordi e melodia."""
import numpy as np

from .armonia import analizza, tonalita_scritta
from .modello import Accordo, Nota

_MAGGIORE = np.array([6.35, 2.23, 3.48, 2.33, 4.38, 4.09, 2.52, 5.19, 2.39, 3.66, 2.29, 2.88])
_MINORE = np.array([6.33, 2.68, 3.52, 5.38, 2.60, 3.53, 2.54, 4.75, 3.98, 2.69, 3.34, 3.17])
_NOMI = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]


def _terza(qualita: str) -> int | None:
    """Semitoni della terza sopra la radice (None se non c'è)."""
    if qualita.startswith("sus"):
        return None
    if qualita.startswith("m") and not qualita.startswith("maj"):
        return 3
    if qualita.startswith("dim"):
        return 3
    return 4


def stima_tonalita(accordi: list[Accordo], note: list[Nota]) -> str:
    """Ritorna "C"..."B" o "Am"... nella grafia più semplice."""
    istogramma = np.zeros(12)
    for a in accordi:
        radice, qualita, _ = analizza(a.simbolo)
        if qualita == "N":
            continue
        d = max(a.fine - a.inizio, 0.0)
        istogramma[radice] += d
        terza = _terza(qualita)
        if terza is not None:
            istogramma[(radice + terza) % 12] += d
    for n in note:
        istogramma[n.midi % 12] += max(n.fine - n.inizio, 0.0)
    if istogramma.sum() <= 0 or np.ptp(istogramma) == 0:
        return "C"

    migliore, punteggio = ("C", -2.0)
    for tonica in range(12):
        for profilo, suffisso in ((_MAGGIORE, ""), (_MINORE, "m")):
            c = np.corrcoef(istogramma, np.roll(profilo, tonica))[0, 1]
            if c > punteggio:
                migliore, punteggio = _NOMI[tonica] + suffisso, c
    return tonalita_scritta(migliore, 0)
