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

    punteggi = {}
    for tonica in range(12):
        for profilo, minore in ((_MAGGIORE, False), (_MINORE, True)):
            punteggi[(tonica, minore)] = np.corrcoef(istogramma, np.roll(profilo, tonica))[0, 1]
    (tonica, minore) = max(punteggi, key=punteggi.get)
    migliore = punteggi[(tonica, minore)]

    # relativa: se i punteggi sono vicini (10%) decide la radice dell'accordo più lungo
    rel = ((tonica + 3) % 12, False) if minore else ((tonica + 9) % 12, True)
    if punteggi[rel] >= migliore - 0.1 * abs(migliore):
        radice = _radice_dominante(accordi)
        if radice in (tonica, rel[0]):
            tonica, minore = (tonica, minore) if radice == tonica else rel
    return tonalita_scritta(_NOMI[tonica] + ("m" if minore else ""), 0)


def _radice_dominante(accordi: list[Accordo]) -> int | None:
    """Radice dell'accordo (simbolo) con più durata totale; a pari durata, quello più tardi."""
    durate: dict[str, float] = {}
    for a in accordi:
        if a.simbolo != "N":
            durate[a.simbolo] = durate.get(a.simbolo, 0.0) + (a.fine - a.inizio)
    if not durate:
        return None
    massimo = max(durate.values())
    for a in reversed(accordi):
        if a.simbolo in durate and abs(durate[a.simbolo] - massimo) < 1e-9:
            return analizza(a.simbolo)[0]
    return None
