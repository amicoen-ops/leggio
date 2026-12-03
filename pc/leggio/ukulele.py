"""Diagrammi d'accordo per ukulele (accordatura GCEA, G alta)."""
from itertools import product

from .armonia import analizza

_CORDE = (7, 0, 4, 9)  # classi di altezza delle corde a vuoto: G C E A
_MAX_TASTO = 5

# qualità -> (intervalli dell'accordo, intervallo caratteristico: terza o nota sus)
_QUALITA: dict[str, tuple[tuple[int, ...], int]] = {
    "": ((0, 4, 7), 4), "m": ((0, 3, 7), 3), "7": ((0, 4, 7, 10), 4),
    "maj7": ((0, 4, 7, 11), 4), "m7": ((0, 3, 7, 10), 3),
    "sus2": ((0, 2, 7), 2), "sus4": ((0, 5, 7), 5),
    "dim": ((0, 3, 6), 3), "aug": ((0, 4, 8), 4),
}

# Forme di riferimento (radice, qualità) -> tasti G C E A.
_NOTE = {
    (0, ""): [0, 0, 0, 3], (7, ""): [0, 2, 3, 2], (9, "m"): [2, 0, 0, 0],
    (5, ""): [2, 0, 1, 0], (2, ""): [2, 2, 2, 0], (9, ""): [2, 1, 0, 0],
    (7, "7"): [0, 2, 1, 2], (0, "7"): [0, 0, 0, 1], (2, "7"): [2, 2, 2, 3],
    (4, "7"): [1, 2, 0, 2], (10, ""): [3, 2, 1, 1], (11, "m"): [4, 2, 2, 2],
    (9, "7"): [0, 1, 0, 0], (0, "maj7"): [0, 0, 0, 2], (2, "m"): [2, 2, 1, 0],
    (4, "m"): [0, 4, 3, 2], (4, ""): [4, 4, 4, 2],
}

_cache: dict[tuple[int, str], list[int]] = {}


def _cerca(radice: int, qualita: str) -> list[int]:
    intervalli, speciale = _QUALITA[qualita]
    ammesse = {(radice + i) % 12 for i in intervalli}
    migliore = None
    for tasti in product(range(_MAX_TASTO + 1), repeat=4):
        classi = [(c + t) % 12 for c, t in zip(_CORDE, tasti)]
        if not set(classi) <= ammesse or radice not in classi \
                or (radice + speciale) % 12 not in classi:
            continue
        mancanti = len(ammesse - set(classi))
        premuti = [t for t in tasti if t]
        ingombro = (max(premuti) - min(premuti)) if premuti else 0
        voto = (mancanti, ingombro, max(tasti), sum(tasti))
        if migliore is None or voto < migliore[0]:
            migliore = (voto, list(tasti))
    return migliore[1]


def diagramma(simbolo: str) -> list[int] | None:
    """Tasti per le corde G C E A (0 vuota, -1 muta), o None se non si sa disegnare.

    Un eventuale basso (C/E) si ignora. Le forme comuni sono in tabella; le altre
    si trovano cercando entro il 5° tasto una diteggiatura con tutte le corde
    dentro l'accordo, fondamentale e terza (o nota sus) presenti."""
    try:
        radice, qualita, _ = analizza(simbolo)
    except ValueError:
        return None
    if qualita not in _QUALITA:
        return None
    chiave = (radice, qualita)
    if chiave in _NOTE:
        return list(_NOTE[chiave])
    if chiave not in _cache:
        _cache[chiave] = _cerca(radice, qualita)
    return list(_cache[chiave])
