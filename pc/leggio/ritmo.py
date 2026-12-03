"""Ritmo: battiti, tempi forti e metro della base (madmom)."""
from collections import Counter
from dataclasses import replace
from pathlib import Path

import numpy as np

from .audio import ErroreLeggio
from .modello import Ritmo

SOGLIA_BPM = 150.0


def metro_da_battiti(beats: list[float], downbeats: list[float], predefinito: int = 4) -> int:
    """Metro = valore più frequente di battiti tra due tempi forti."""
    if len(downbeats) < 2 or not beats:
        return predefinito
    b = np.asarray(beats)
    conteggi = []
    for a, c in zip(downbeats[:-1], downbeats[1:]):
        n = int(np.sum((b >= a - 1e-6) & (b < c - 1e-6)))
        if n > 0:
            conteggi.append(n)
    if not conteggi:
        return predefinito
    return Counter(conteggi).most_common(1)[0][0]


def dimezza_se_veloce(ritmo: Ritmo, soglia: float = SOGLIA_BPM) -> Ritmo:
    """Se il tempo supera la soglia, tiene un battito su due e dimezza i bpm.

    Sceglie la fase che conserva più tempi forti. I tempi forti restano gli stessi, salvo il caso di battute di 2 battiti
    (metro < 3): allora se ne tiene uno su due e il metro raddoppia."""
    if ritmo.bpm <= soglia or len(ritmo.beats) < 2:
        return ritmo
    beats = ritmo.beats

    def persi(fase: int) -> int:
        tenuti = beats[fase::2]
        return sum(1 for d in ritmo.downbeats
                   if not any(abs(d - t) < 1e-6 for t in tenuti))

    fase = min((0, 1), key=persi)
    nuovi = beats[fase::2]
    downbeats = list(ritmo.downbeats)
    metro = metro_da_battiti(nuovi, downbeats, max(1, ritmo.metro // 2))
    if metro < 3 and len(downbeats) >= 2:
        # battute di 2 battiti: si tiene un tempo forte su due (fase: il primo)
        downbeats = downbeats[::2]
        metro = metro_da_battiti(nuovi, downbeats, metro * 2)
    return replace(ritmo, bpm=ritmo.bpm / 2, beats=nuovi, downbeats=downbeats, metro=metro)


def estendi_indietro(ritmo: Ritmo, t_inizio: float) -> Ritmo:
    """Estrapola battiti e tempi forti all'indietro (col primo intervallo fra
    battiti e il metro) finché il primo tempo forte cade a t_inizio o prima.

    Pura; se il primo tempo forte è già ≤ t_inizio restituisce il ritmo com'è.
    I battiti rilevati prima del primo tempo forte vengono riusati.

    I tempi estrapolati possono essere negativi (prima dell'inizio del file):
    succede quando si canta subito, prima del primo tempo forte. È voluto: la
    battuta d'attacco comincia "prima dell'audio" e la griglia resta regolare;
    portarli a 0 sposterebbe battiti e battute. Chi legge song.json deve
    accettare battiti e tempi forti < 0."""
    if not ritmo.beats or not ritmo.downbeats or ritmo.downbeats[0] <= t_inizio:
        return ritmo
    b = list(ritmo.beats)
    passo = b[1] - b[0] if len(b) > 1 else 60.0 / ritmo.bpm
    metro = max(1, ritmo.metro)
    k0 = int(np.argmin(np.abs(np.asarray(b) - ritmo.downbeats[0])))  # indice del 1° forte

    def tempo(i: int) -> float:  # tempo del battito di indice i (negativo = estrapolato)
        return b[i] if i >= 0 else b[0] + i * passo

    nuovi_forti = []
    k = k0
    while tempo(k) > t_inizio:
        k -= metro
        nuovi_forti.insert(0, tempo(k))
    nuovi_beats = [tempo(i) for i in range(min(k, 0), 0)]
    return replace(ritmo, beats=nuovi_beats + b,
                   downbeats=nuovi_forti + list(ritmo.downbeats))


def analizza_ritmo(base_wav: Path) -> Ritmo:
    """Trova battiti e tempi forti con madmom, poi corregge il tempo doppio."""
    from .compat import battiti_madmom

    m = battiti_madmom(base_wav)
    beats = [float(t) for t in m[:, 0]] if len(m) else []
    downbeats = [float(t) for t, n in m if int(n) == 1] if len(m) else []
    if len(beats) < 2 or not downbeats:
        raise ErroreLeggio(
            "Non trovo il tempo della canzone: nella base non si sentono battiti regolari "
            "(brano a cappella o a tempo libero?). Leggio per ora funziona solo con brani a tempo.")
    bpm = 60.0 / float(np.median(np.diff(beats)))
    metro = metro_da_battiti(beats, downbeats)
    return dimezza_se_veloce(Ritmo(bpm, beats, downbeats, metro))
