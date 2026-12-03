from leggio.modello import Accordo, Nota
from leggio.tonalita import stima_tonalita


def _acc(simboli, durata=2.0):
    return [Accordo(i * durata, (i + 1) * durata, s) for i, s in enumerate(simboli)]


def _note(midi_lista, durata=0.5):
    return [Nota(m, i * durata, (i + 1) * durata) for i, m in enumerate(midi_lista)]


def test_tonalita_do_maggiore():
    acc = _acc(["C", "F", "G", "C", "Am", "F", "G", "C"])
    note = _note([60, 62, 64, 65, 67, 69, 67, 64, 62, 60])
    assert stima_tonalita(acc, note) == "C"


def test_tonalita_la_minore():
    assert stima_tonalita(_acc(["Am", "Dm", "E", "Am"]), []) == "Am"


def test_tonalita_bemolle():
    assert stima_tonalita(_acc(["Bb", "Eb", "F", "Bb"]), []) == "Bb"


def test_nessun_dato_da_do():
    assert stima_tonalita([Accordo(0, 1, "N")], []) == "C"


def test_solo_melodia():
    # scala di Sol maggiore con tonica insistita
    note = _note([67, 71, 74, 67, 69, 71, 67, 66, 67])
    assert stima_tonalita([], note) == "G"


def _pesati(coppie):
    out, t = [], 0.0
    for s, d in coppie:
        out.append(Accordo(t, t + d, s))
        t += d
    return out


def test_relativa_maggiore_decisa_dalla_radice_dominante():
    acc = _pesati([("E", 4), ("C#m", 2), ("A", 2), ("B", 2), ("E", 4)])
    assert stima_tonalita(acc, []) == "E"


def test_relativa_minore_decisa_dalla_radice_dominante():
    acc = _pesati([("Am", 4), ("F", 2), ("C", 2), ("G", 2), ("Am", 4)])
    assert stima_tonalita(acc, []) == "Am"
