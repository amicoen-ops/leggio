"""Armonia: analisi, trasporto e ortografia degli accordi.

Gli accordi sono sempre in notazione anglo (C, Am, G7, Bb).
Il Do-Re-Mi serve solo per la visualizzazione.
"""
import re

STRUMENTI: dict[str, int] = {"concert": 0, "sib": 2, "mib": 9, "ukulele": 0}

_DIESIS = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]
_BEMOLLI = ["C", "Db", "D", "Eb", "E", "F", "Gb", "G", "Ab", "A", "Bb", "B"]
_NATURALI = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}
_DOREMI = {"C": "Do", "D": "Re", "E": "Mi", "F": "Fa", "G": "Sol", "A": "La", "B": "Si"}

# Tonalità maggiori (per classe di altezza) che si scrivono con i bemolli.
# A parità di alterazioni (6 contro 6) si scelgono i bemolli.
_MAGGIORI_A_BEMOLLI = {1, 3, 5, 6, 8, 10}

_RE_SIMBOLO = re.compile(r"^([A-G])([#b]?)([^/]*)(?:/([A-G])([#b]?))?$")
_RE_QUALITA = re.compile(r"^[A-Za-z0-9+()#-]*$")


def _altezza(lettera: str, alterazione: str) -> int:
    pc = _NATURALI[lettera]
    if alterazione == "#":
        pc += 1
    elif alterazione == "b":
        pc -= 1
    return pc % 12


def analizza(simbolo: str) -> tuple[int, str, int | None]:
    """Scompone un accordo in (radice 0-11, qualità, basso o None).

    Il simbolo "N" (nessun accordo) dà (0, "N", None).
    """
    if simbolo == "N":
        return (0, "N", None)
    m = _RE_SIMBOLO.match(simbolo)
    if not m or not _RE_QUALITA.match(m.group(3)):
        raise ValueError(f"Simbolo di accordo non valido: {simbolo!r}")
    radice = _altezza(m.group(1), m.group(2))
    basso = _altezza(m.group(4), m.group(5)) if m.group(4) else None
    return (radice, m.group(3), basso)


def _analizza_tonalita(tonalita: str) -> tuple[int, bool, str]:
    """Dà (altezza della tonica, è minore, alterazione scritta)."""
    m = re.match(r"^([A-G])([#b]?)(m?)$", tonalita)
    if not m:
        raise ValueError(f"Tonalità non valida: {tonalita!r}")
    return _altezza(m.group(1), m.group(2)), m.group(3) == "m", m.group(2)


def _usa_bemolli(tonalita: str) -> bool:
    """Dice se la tonalità si scrive con i bemolli."""
    pc, minore, alter = _analizza_tonalita(tonalita)
    if alter == "b":
        return True
    if alter == "#":
        return False
    maggiore = (pc + 3) % 12 if minore else pc
    return maggiore in _MAGGIORI_A_BEMOLLI


def _nome(pc: int, bemolli: bool) -> str:
    return (_BEMOLLI if bemolli else _DIESIS)[pc % 12]


def tonalita_scritta(tonalita: str, semitoni: int) -> str:
    """Tonalità di destinazione, nella grafia con meno alterazioni.

    A parità si scelgono i bemolli. Le tonalità minori seguono
    l'armatura della loro relativa maggiore.
    """
    pc, minore, _ = _analizza_tonalita(tonalita)
    nuova = (pc + semitoni) % 12
    maggiore = (nuova + 3) % 12 if minore else nuova
    nome = _nome(nuova, maggiore in _MAGGIORI_A_BEMOLLI)
    return nome + ("m" if minore else "")


_LETTERE = "CDEFGAB"
# Grado (semitoni dalla tonica) -> passi di lettera dalla tonica. Le note fuori
# scala si scrivono per la funzione più comune: bII, bIII, bVI, bVII con il
# bemolle, #IV con il diesis; in minore il III maggiore, il #VI e la sensibile
# vengono da soli con il diesis (stessa tabella).
_PASSI_PER_GRADO = [0, 1, 1, 2, 2, 3, 3, 4, 5, 5, 6, 6]


def _nome_nella_tonalita(pc: int, tonalita: str) -> str:
    """Nome della nota secondo il suo grado nella tonalità (senza doppie alterazioni)."""
    tonica, _, _ = _analizza_tonalita(tonalita)
    lettera = _LETTERE[(_LETTERE.index(tonalita[0]) + _PASSI_PER_GRADO[(pc - tonica) % 12]) % 7]
    diff = (pc - _NATURALI[lettera]) % 12
    nome = lettera + {0: "", 1: "#", 11: "b"}.get(diff, "?")
    if "?" in nome or nome in ("Cb", "Fb", "E#", "B#"):
        # doppie alterazioni e nomi rari: si torna alla grafia della tonalità
        return _nome(pc, _usa_bemolli(tonalita))
    return nome


def trasporta(simbolo: str, semitoni: int, tonalita_dest: str) -> str:
    """Trasporta un accordo, scrivendolo secondo la tonalità di destinazione."""
    radice, qualita, basso = analizza(simbolo)
    if qualita == "N":
        return "N"
    out = _nome_nella_tonalita(radice + semitoni, tonalita_dest) + qualita
    if basso is not None:
        out += "/" + _nome_nella_tonalita(basso + semitoni, tonalita_dest)
    return out


def _nota_doremi(nota: str) -> str:
    return _DOREMI[nota[0]] + nota[1:].replace("b", "♭")


def in_doremi(simbolo: str) -> str:
    """Scrive l'accordo in Do-Re-Mi (solo per mostrarlo)."""
    radice, qualita, basso = analizza(simbolo)
    if qualita == "N":
        return "N"
    m = _RE_SIMBOLO.match(simbolo)
    out = _nota_doremi(m.group(1) + m.group(2)) + qualita
    if basso is not None:
        out += "/" + _nota_doremi(m.group(4) + m.group(5))
    return out
