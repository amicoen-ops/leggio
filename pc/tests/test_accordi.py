import pytest

from leggio.accordi import normalizza_simbolo, pulisci_accordi
from leggio.armonia import analizza
from leggio.modello import Accordo, Ritmo


@pytest.mark.parametrize("grezzo,atteso", [
    ("C", "C"), ("C:maj", "C"), ("A:min", "Am"), ("A:min7", "Am7"),
    ("G:7", "G7"), ("C:maj7", "Cmaj7"), ("F#:hdim7", "F#dim"),
    ("D:dim7", "Ddim"), ("D:dim", "Ddim"), ("C:aug", "Caug"),
    ("E:sus2", "Esus2"), ("E:sus4", "Esus4"), ("A:min6", "Am"),
    ("C:maj6", "C"), ("C:minmaj7", "Cm"), ("C:maj/3", "C"),
    ("G:7/5", "G7"), ("A#:min7", "A#m7"), ("N", "N"), ("X", "N"),
    ("C:maj9", "Cmaj7"), ("D:min9", "Dm7"), ("G:9", "G7"),
    ("G:7sus4", "Gsus4"),
])
def test_normalizza(grezzo, atteso):
    assert normalizza_simbolo(grezzo) == atteso
    analizza(normalizza_simbolo(grezzo))


def test_tutto_il_vocabolario_btc_passa_da_analizza():
    from leggio.vendor.btc.riconosci import simboli_large_voca
    vocab = {"", "m", "7", "maj7", "m7", "sus2", "sus4", "dim", "aug"}
    for s in simboli_large_voca().values():
        out = normalizza_simbolo(s)
        r, q, b = analizza(out)
        assert out == "N" or q in vocab and b is None


def _ritmo():
    return Ritmo(120, [i * 0.5 for i in range(40)], [i * 2.0 for i in range(10)], 4)


def test_aggancio_al_beat():
    out = pulisci_accordi([Accordo(0.1, 1.95, "C"), Accordo(1.95, 2.2, "F"),
                           Accordo(2.2, 4.02, "G")], _ritmo())
    assert [(a.inizio, a.simbolo) for a in out] == [(0.0, "C"), (2.0, "G")]
    assert [a.fine for a in out] == [2.0, 4.0]


def test_uguali_consecutivi_fusi():
    out = pulisci_accordi([Accordo(0.0, 2.0, "C"), Accordo(2.0, 4.0, "C"),
                           Accordo(4.0, 6.0, "G")], _ritmo())
    assert [(a.inizio, a.fine, a.simbolo) for a in out] == [(0.0, 4.0, "C"), (4.0, 6.0, "G")]


def test_corto_fuso_poi_uguali_fusi():
    out = pulisci_accordi([Accordo(0.0, 2.0, "C"), Accordo(2.0, 2.2, "F"),
                           Accordo(2.2, 4.0, "C")], _ritmo())
    assert [(a.inizio, a.fine, a.simbolo) for a in out] == [(0.0, 4.0, "C")]


def test_vuoto_e_senza_battiti():
    assert pulisci_accordi([], _ritmo()) == []
    g = [Accordo(0.0, 1.0, "C")]
    assert pulisci_accordi(g, Ritmo(0, [], [], 4)) == g


def test_corto_dopo_l_aggancio_fuso():
    # beat irregolare (2,0 poi 2,4): G dura 0,55 s prima dell'aggancio ma 0,4 s dopo
    beats = [0.0, 0.5, 1.0, 1.5, 2.0, 2.4, 3.0, 3.5, 4.0, 4.5, 5.0]
    r = Ritmo(120, beats, [0.0], 4)
    g = [Accordo(0.0, 1.9, "C"), Accordo(1.9, 2.45, "G"), Accordo(2.45, 5.0, "D")]
    out = pulisci_accordi(g, r)
    assert [(a.inizio, a.fine, a.simbolo) for a in out] == [(0.0, 2.4, "C"), (2.4, 5.0, "D")]
