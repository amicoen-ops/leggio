"""Test di componi_righe: accordi sopra le parole e righe strumentali."""
from leggio.aggancio import componi_righe
from leggio.modello import Accordo, Parola, Ritmo


def ritmo(fine=40.0):
    """120 bpm, 4/4: un beat ogni 0,5 s, una battuta ogni 2 s."""
    n = int(fine / 0.5)
    return Ritmo(120.0, [i * 0.5 for i in range(n)], [i * 2.0 for i in range(n // 4)], 4)


def P(t, i, f=None):
    return Parola(t, i, f if f is not None else i + 0.3)


def test_cambio_su_parola_vicina():
    parole = [[P("a", 1.6), P("b", 2.0), P("c", 2.4)]]
    acc = [Accordo(0.0, 2.05, "C"), Accordo(2.05, 6.0, "G")]
    righe = componi_righe(parole, acc, ritmo())
    assert len(righe) == 1
    assert righe[0].accordi == {0: "C", 1: "G"}


def test_cambio_senza_parola_entro_un_beat_va_sulla_piu_vicina():
    parole = [[P("a", 1.0), P("b", 1.5), P("c", 5.0, 5.3)]]
    acc = [Accordo(0.0, 3.4, "C"), Accordo(3.4, 8.0, "G")]
    righe = componi_righe(parole, acc, ritmo())
    assert righe[0].accordi == {0: "C", 2: "G"}  # mai scartato


def test_due_cambi_sulla_stessa_parola_resta_l_ultimo():
    parole = [[P("a", 1.0), P("b", 2.0, 4.0)]]
    acc = [Accordo(0.0, 1.9, "C"), Accordo(1.9, 2.1, "F"), Accordo(2.1, 6.0, "G")]
    righe = componi_righe(parole, acc, ritmo())
    assert righe[0].accordi == {0: "C", 1: "G"}


def test_primo_accordo_ripetuto_a_inizio_riga():
    parole = [[P("a", 0.5), P("b", 1.0)], [P("c", 2.5), P("d", 3.0)]]
    acc = [Accordo(0.0, 6.0, "C")]
    righe = componi_righe(parole, acc, ritmo())
    assert [r.accordi for r in righe] == [{0: "C"}, {0: "C"}]


def test_intro_strumentale():
    parole = [[P("a", 8.0), P("b", 8.5)]]
    acc = [Accordo(0.0, 2.0, "C"), Accordo(2.0, 4.0, "G"),
           Accordo(4.0, 6.0, "Am"), Accordo(6.0, 10.0, "F")]
    righe = componi_righe(parole, acc, ritmo())
    assert righe[0].parole == [] and righe[0].accordi == {}
    assert righe[0].strumentale == ["C", "G", "Am", "F"]
    assert righe[1].accordi == {0: "F"}


def test_accordo_che_dura_piu_battute_si_ripete():
    parole = [[P("a", 8.0)]]
    acc = [Accordo(0.0, 4.0, "C"), Accordo(4.0, 10.0, "G")]
    righe = componi_righe(parole, acc, ritmo())
    assert righe[0].strumentale == ["C", "C", "G", "G"]


def test_buco_corto_non_produce_righe():
    parole = [[P("a", 0.0)], [P("b", 3.0)]]  # buco di meno di 2 battute
    acc = [Accordo(0.0, 4.0, "C")]
    righe = componi_righe(parole, acc, ritmo())
    assert len(righe) == 2 and all(r.strumentale == [] for r in righe)


def test_buco_tra_righe_e_ordine_cronologico():
    parole = [[P("a", 0.0)], [P("b", 10.0)]]
    acc = [Accordo(0.0, 10.0, "C"), Accordo(10.0, 14.0, "G")]
    righe = componi_righe(parole, acc, ritmo())
    assert [bool(r.parole) for r in righe] == [True, False, True]
    assert righe[1].strumentale == ["C", "C", "C", "C"]  # battute a 2, 4, 6, 8


def test_strumentale_lungo_diviso_in_righe_da_4():
    acc = [Accordo(0.0, 20.0, "C")]
    righe = componi_righe([[P("a", 20.0)]], acc, ritmo())
    assert [len(r.strumentale) for r in righe[:-1]] == [4, 4, 2]
    assert righe[-1].parole


def test_canzone_senza_parole():
    acc = [Accordo(0.0, 4.0, "C"), Accordo(4.0, 8.0, "G")]
    righe = componi_righe([], acc, ritmo())
    assert len(righe) == 1
    assert righe[0].parole == [] and righe[0].strumentale == ["C", "C", "G", "G"]


def test_nessun_dato():
    assert componi_righe([], [], ritmo()) == []


def test_N_mai_mostrato():
    # intro tutta "N": nessuna riga; battute "N" saltate; riga che parte su "N"
    parole = [[P("a", 8.0), P("b", 9.0), P("c", 10.0)]]
    acc = [Accordo(0.0, 4.0, "N"), Accordo(4.0, 8.0, "G"),
           Accordo(8.0, 9.0, "N"), Accordo(9.0, 14.0, "C")]
    righe = componi_righe(parole, acc, ritmo())
    assert righe[0].strumentale == ["G", "G"]
    assert righe[1].accordi == {1: "C"}  # niente "N" sulla prima parola
    tutti = [s for r in righe for s in list(r.accordi.values()) + r.strumentale]
    assert "N" not in tutti


def test_intro_tutta_N_non_emessa():
    acc = [Accordo(0.0, 8.0, "N"), Accordo(8.0, 12.0, "C")]
    righe = componi_righe([[P("a", 8.0)]], acc, ritmo())
    assert len(righe) == 1 and righe[0].parole


def test_righe_attaccate_il_cambio_va_alla_riga_dopo():
    # la riga 1 comincia dove finisce la 0: il cambio a 2,5 s è della prima parola
    # della riga 1, non dell'ultima della riga 0 (dove cancellerebbe Em)
    ritmo = Ritmo(120.0, [k * 0.5 for k in range(12)], [0.0, 2.0, 4.0], 4)
    r0 = [Parola("Una", 0.0, 0.8), Parola("luna", 0.8, 1.6), Parola("piccola", 1.6, 2.5)]
    r1 = [Parola("sopra", 2.5, 3.3), Parola("il", 3.3, 4.1), Parola("tetto", 4.1, 5.0)]
    accordi = [Accordo(0.0, 1.6, "C"), Accordo(1.6, 2.5, "Em"), Accordo(2.5, 5.0, "G")]
    righe = componi_righe([r0, r1], accordi, ritmo)
    assert [r.accordi for r in righe] == [{0: "C", 2: "Em"}, {0: "G"}]
