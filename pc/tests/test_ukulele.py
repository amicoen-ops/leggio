"""Test dei diagrammi per ukulele (corde G C E A)."""
import pytest

from leggio.ukulele import diagramma

CORDE = [7, 0, 4, 9]  # classi di altezza G4 C4 E4 A4 a vuoto
RADICI = ["C", "C#", "D", "Eb", "E", "F", "F#", "G", "Ab", "A", "Bb", "B"]
NOTE = {"C": 0, "C#": 1, "D": 2, "Eb": 3, "E": 4, "F": 5, "F#": 6, "G": 7,
        "Ab": 8, "A": 9, "Bb": 10, "B": 11}
QUALITA = {"": (0, 4, 7), "m": (0, 3, 7), "7": (0, 4, 7, 10), "maj7": (0, 4, 7, 11),
           "m7": (0, 3, 7, 10), "sus2": (0, 2, 7), "sus4": (0, 5, 7),
           "dim": (0, 3, 6), "aug": (0, 4, 8)}
CARATTERISTICA = {"": 4, "m": 3, "7": 4, "maj7": 4, "m7": 3, "sus2": 2,
                  "sus4": 5, "dim": 3, "aug": 4}

FORME = {
    "C": [0, 0, 0, 3], "G": [0, 2, 3, 2], "Am": [2, 0, 0, 0], "F": [2, 0, 1, 0],
    "D": [2, 2, 2, 0], "A": [2, 1, 0, 0], "G7": [0, 2, 1, 2], "C7": [0, 0, 0, 1],
    "D7": [2, 2, 2, 3], "E7": [1, 2, 0, 2], "Bb": [3, 2, 1, 1], "Bm": [4, 2, 2, 2],
    "A7": [0, 1, 0, 0], "Cmaj7": [0, 0, 0, 2], "Dm": [2, 2, 1, 0],
    "Em": [0, 4, 3, 2], "E": [4, 4, 4, 2],
}


@pytest.mark.parametrize("simbolo,tasti", FORME.items())
def test_forme_note(simbolo, tasti):
    assert diagramma(simbolo) == tasti


def test_non_riconosciuti():
    assert diagramma("N") is None
    assert diagramma("xyz") is None
    assert diagramma("C9") is None


def test_basso_ignorato():
    assert diagramma("C/E") == diagramma("C")


def test_tutti_gli_accordi_suonano_le_note_giuste():
    visti = 0
    for radice in RADICI:
        for q, intervalli in QUALITA.items():
            tasti = diagramma(radice + q)
            assert tasti is not None and len(tasti) == 4, radice + q
            r = NOTE[radice]
            ammesse = {(r + i) % 12 for i in intervalli}
            classi = [(c + t) % 12 for c, t in zip(CORDE, tasti)]
            assert all(t >= 0 for t in tasti), radice + q
            assert set(classi) <= ammesse, radice + q
            assert r in classi, radice + q
            assert (r + CARATTERISTICA[q]) % 12 in classi, radice + q
            assert max(tasti) <= 7, radice + q
            visti += 1
    assert visti == 108
