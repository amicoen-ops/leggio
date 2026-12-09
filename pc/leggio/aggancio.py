"""Accordi sopra le parole: unisce righe di parole e accordi sulla griglia dei beat."""
from __future__ import annotations

import bisect

from leggio.modello import Accordo, Parola, Riga, Ritmo

BATTUTE_MIN_STRUMENTALE = 2   # un buco più corto non diventa una riga
BATTUTE_PER_RIGA = 4          # massimo di battute in una riga strumentale
EPS = 1e-6


def _beat_locale(t: float, ritmo: Ritmo) -> float:
    """Durata del beat attorno al tempo t (altrimenti 60/bpm)."""
    b = ritmo.beats
    if len(b) < 2:
        return 60.0 / ritmo.bpm
    i = min(max(bisect.bisect_right(b, t) - 1, 0), len(b) - 2)
    return b[i + 1] - b[i]


def _battuta(ritmo: Ritmo) -> float:
    """Durata di una battuta: dai downbeat, o metro per durata del beat."""
    d = ritmo.downbeats
    if len(d) >= 2:
        return (d[-1] - d[0]) / (len(d) - 1)
    return ritmo.metro * (60.0 / ritmo.bpm)


def _simbolo_a(t: float, accordi: list[Accordo]) -> str:
    """Accordo che suona al tempo t ("N" se nessuno)."""
    for a in accordi:
        if a.inizio <= t + EPS < a.fine:
            return a.simbolo
    return "N"


def _righe_strumentali(inizio: float, fine: float, accordi: list[Accordo],
                       ritmo: Ritmo) -> list[Riga]:
    """Righe di soli accordi per un buco senza voce, se dura almeno 2 battute."""
    if fine - inizio < BATTUTE_MIN_STRUMENTALE * _battuta(ritmo) - EPS:
        return []
    simboli = []
    for d in ritmo.downbeats:
        if inizio - EPS <= d < fine - EPS:
            s = _simbolo_a(d, accordi)
            if s != "N":
                simboli.append(s)
    return [Riga([], {}, simboli[i:i + BATTUTE_PER_RIGA])
            for i in range(0, len(simboli), BATTUTE_PER_RIGA)]


def _riga_cantata(parole: list[Parola], accordi: list[Accordo], cambi: list[Accordo]) -> Riga:
    """Scrive gli accordi sulle parole: quello di inizio riga e i cambi."""
    mappa: dict[int, str] = {}
    inizio = _simbolo_a(parole[0].inizio, accordi)
    if inizio != "N":
        mappa[0] = inizio
    for a in cambi:
        if a.simbolo == "N":
            continue
        i = min(range(len(parole)), key=lambda k: abs(parole[k].inizio - a.inizio))
        mappa[i] = a.simbolo  # con due cambi sulla stessa parola resta l'ultimo
    return Riga(list(parole), mappa)


def componi_righe(righe_parole: list[list[Parola]], accordi: list[Accordo],
                  ritmo: Ritmo) -> list[Riga]:
    """Mette gli accordi sopra le parole e crea le righe strumentali.

    Un cambio d'accordo dentro una riga cantata (da 1 beat prima della prima
    parola alla fine dell'ultima) va sulla parola con l'inizio più vicino.
    Se nessuna parola è entro 1 beat, il cambio va comunque sulla più vicina:
    non viene mai scartato. L'accordo che suona all'inizio della riga è scritto
    sulla prima parola. I buchi senza voce lunghi almeno 2 battute (prima,
    tra e dopo le righe) diventano righe strumentali con un simbolo per
    battuta, al massimo 4 battute per riga. "N" non compare mai. Le righe
    escono in ordine cronologico.
    """
    cantate = sorted((r for r in righe_parole if r), key=lambda r: r[0].inizio)
    cambi = accordi[1:] if accordi else []
    # ogni cambio va alla riga cantata che lo contiene; se lo contengono due righe
    # (righe attaccate: il cambio cade alla fine di una e all'inizio dell'altra)
    # va a quella con la parola che comincia più vicino, a parità la prima
    per_riga: list[list[Accordo]] = [[] for _ in cantate]
    for a in cambi:
        beat = _beat_locale(a.inizio, ritmo)
        dentro = [k for k, r in enumerate(cantate)
                  if r[0].inizio - beat - EPS <= a.inizio <= r[-1].fine + EPS]
        if dentro:
            k = min(dentro, key=lambda k: (min(abs(p.inizio - a.inizio) for p in cantate[k]), k))
            per_riga[k].append(a)

    risultato: list[Riga] = []
    fine_prec = 0.0
    for k, r in enumerate(cantate):
        risultato += _righe_strumentali(fine_prec, r[0].inizio, accordi, ritmo)
        risultato.append(_riga_cantata(r, accordi, per_riga[k]))
        fine_prec = r[-1].fine
    if accordi:
        risultato += _righe_strumentali(fine_prec, accordi[-1].fine, accordi, ritmo)
    return risultato
