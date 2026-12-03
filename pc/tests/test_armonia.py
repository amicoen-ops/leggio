import pytest

from leggio.armonia import STRUMENTI, analizza, in_doremi, tonalita_scritta, trasporta


def test_strumenti():
    assert STRUMENTI == {"concert": 0, "sib": 2, "mib": 9, "ukulele": 0}


def test_trasporto_sib_e_mib():
    assert trasporta("C", 2, "D") == "D"
    assert trasporta("Am7", 9, "A") == "F#m7"
    assert trasporta("F/A", 2, "G") == "G/B"


def test_ortografia_per_tonalita():
    assert trasporta("A#", 0, "F") == "Bb"
    assert tonalita_scritta("E", 9) == "Db"
    assert tonalita_scritta("Bb", 2) == "C"
    assert tonalita_scritta("F#m", 9) == "Ebm"


def test_nessun_accordo_resta_N():
    assert trasporta("N", 9, "A") == "N"


def test_doremi():
    assert in_doremi("Am7") == "Lam7"
    assert in_doremi("Bb") == "Si♭"
    assert in_doremi("F#m") == "Fa#m"


def test_simbolo_non_valido():
    with pytest.raises(ValueError):
        analizza("H7")


def test_analizza_qualita():
    assert analizza("C#m7") == (1, "m7", None)
    assert analizza("Bbmaj7") == (10, "maj7", None)
    assert analizza("F/A") == (5, "", 9)
    assert analizza("Gsus4") == (7, "sus4", None)
    assert analizza("Bdim") == (11, "dim", None)
    assert analizza("Caug") == (0, "aug", None)


def test_trasporto_dodici_e_identita():
    assert trasporta("G7", 12, "G") == "G7"
    assert trasporta("Bbmaj7", -2, "Ab") == "Abmaj7"


def test_trasporto_con_basso_e_bemolli():
    assert trasporta("D/F#", 3, "F") == "F/A"
    assert trasporta("Em", 3, "Gm") == "Gm"
    assert trasporta("A", 1, "Bb") == "Bb"


def test_doremi_slash_e_N():
    assert in_doremi("G/B") == "Sol/Si"
    assert in_doremi("N") == "N"
    assert in_doremi("Dsus4") == "Resus4"
