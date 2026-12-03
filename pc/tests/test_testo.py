"""Test di testo.py: righe, soglia di livello e (marcati) modelli Whisper."""
import numpy as np
import pytest
import soundfile as sf

from leggio.modello import Parola
from leggio.testo import (calcola_a_capo, frase_inventata, in_righe, parola_udibile,
                         regioni_cantate, rms_db_a_finestre, segmento_valido,
                         unisci_elisioni)


def _testi(righe):
    return [[w.testo for w in r] for r in righe]


def test_righe_per_pausa():
    p = [Parola("ciao", 0, 0.4), Parola("amore", 0.5, 1.0), Parola("mio", 2.0, 2.4)]
    assert _testi(in_righe(p)) == [["ciao", "amore"], ["mio"]]


def test_pausa_sotto_soglia_non_spezza():
    p = [Parola("a", 0, 0.4), Parola("b", 1.1, 1.5)]  # pausa 0,7 s
    assert _testi(in_righe(p)) == [["a", "b"]]


def test_righe_max_9_parole():
    p = [Parola(f"w{i}", i * 0.5, i * 0.5 + 0.4) for i in range(20)]
    righe = in_righe(p)
    assert [len(r) for r in righe] == [9, 9, 2]


def test_righe_da_testo_incollato():
    p = [Parola("a", 0, 0.4), Parola("b", 0.5, 0.9), Parola("c", 1.0, 1.4)]
    assert _testi(in_righe(p, a_capo=[2])) == [["a", "b"], ["c"]]


def test_a_capo_ignora_indici_fuori_intervallo():
    p = [Parola("a", 0, 0.4), Parola("b", 0.5, 0.9)]
    assert _testi(in_righe(p, a_capo=[0, 2, 7])) == [["a", "b"]]


def test_in_righe_vuoto():
    assert in_righe([]) == []


def test_soglia_livello():
    sr = 1000
    y = np.concatenate([np.full(sr, 0.1), np.full(sr, 0.0001)])  # -20 dB, poi -80 dB
    rms = rms_db_a_finestre(y, sr)
    assert abs(rms[0] - (-20.0)) < 0.5
    assert parola_udibile(rms, 0.2, 0.8)
    assert not parola_udibile(rms, 1.2, 1.8)
    # piu' di meta' della parola in zona forte -> udibile
    assert parola_udibile(rms, 0.5, 1.2)
    # parola che parte nel silenzio prima dell'attacco: basta un quarto sopra soglia
    y2 = np.concatenate([np.full(sr, 0.0001), np.full(sr, 0.1)])
    rms2 = rms_db_a_finestre(y2, sr)
    assert parola_udibile(rms2, 0.4, 1.2)       # 0,2 s su 0,8 sopra soglia (25%)
    assert not parola_udibile(rms2, 0.2, 1.1)   # 0,1 s su 0,9 (11%)
    # parola piu' corta di una finestra e fuori dall'audio
    assert not parola_udibile(rms, 5.0, 5.01)


@pytest.mark.modelli
def test_silenzio_nessuna_parola(tmp_path):
    from leggio.testo import trascrivi
    sr = 16000
    rng = np.random.default_rng(0)
    y = rng.standard_normal(20 * sr) * 10 ** (-60 / 20)
    f = tmp_path / "silenzio.wav"
    sf.write(f, y.astype(np.float32), sr)
    assert trascrivi(f) == []


def _P(*testi):
    return [Parola(t, i * 0.5, i * 0.5 + 0.4) for i, t in enumerate(testi)]


def test_a_capo_caso_semplice():
    assert calcola_a_capo(["ciao amore", "mio bene"], _P("ciao", "amore", "mio", "bene")) == [2]


def test_a_capo_trattino_isolato_unito_alla_parola():
    righe = ["uno due", "- di notte", "fine"]
    assert calcola_a_capo(righe, _P("uno", "due", "- di", "notte", "fine")) == [2, 4]


def test_a_capo_trattino_e_puntini_e_lineetta():
    righe = ["uno ...", "– due - tre", "quattro"]
    parole = _P("uno", "...", "–", "due", "-", "tre", "quattro")
    assert calcola_a_capo(righe, parole) == [2, 6]


def test_a_capo_apostrofo():
    righe = ["dell'anima mia", "senza te"]
    assert calcola_a_capo(righe, _P("dell'anima", "mia", "senza", "te")) == [2]
    assert calcola_a_capo(righe, _P("dell'", "anima", "mia", "senza", "te")) == [3]


def test_a_capo_parola_divisa_dall_allineatore():
    assert calcola_a_capo(["ciao amore", "mio"], _P("ci", "ao", "amore", "mio")) == [3]


def test_a_capo_parola_unita_oltre_il_confine():
    # l'allineatore ha fuso "amore mio": a capo all'inizio della parola piu' vicina
    r = calcola_a_capo(["ciao amore", "mio bene"], _P("ciao", "amoremio", "bene"))
    assert r in ([1], [2])


def test_a_capo_impossibile_avvisa(caplog):
    with caplog.at_level("WARNING", logger="leggio.testo"):
        assert calcola_a_capo(["a", "b", "c"], _P("solo")) == []
    # una sola parola: nessun avviso richiesto, ma con 2 parole e 3 righe si'
    with caplog.at_level("WARNING", logger="leggio.testo"):
        calcola_a_capo(["a", "b", "c"], _P("a", "bc"))
    assert "a capo" in caplog.text


def test_elisioni():
    g = [(" l", 0.0, 0.1, 0.9), ("'ultimo", 0.1, 0.4, 0.5)]
    assert unisci_elisioni(g) == [("l'ultimo", 0.0, 0.4, 0.5)]
    g = [(" dell'", 0.0, 0.2, 0.9), ("anima", 0.2, 0.5, 0.8)]
    assert unisci_elisioni(g) == [("dell'anima", 0.0, 0.5, 0.8)]
    g = [(" po'", 0.0, 0.2, 0.9), (" che", 0.3, 0.5, 0.8)]
    assert [t for t, *_ in unisci_elisioni(g)] == ["po'", "che"]
    g = [(" ciao", 0.0, 0.2, 0.9), (" amore", 0.3, 0.5, 0.8)]
    assert len(unisci_elisioni(g)) == 2


def _rms(*tratti, finestra=0.05):
    """Livelli a finestre: tratti (secondi, dB) consecutivi."""
    return np.concatenate([np.full(int(round(d / finestra)), db, dtype=float)
                           for d, db in tratti])


def test_regioni_silenzio():
    assert regioni_cantate(_rms((10, -80))) == []


def test_regioni_margine_e_bordi():
    # voce 2-4 s su 10 s: allargata di 0,25 s per lato
    assert regioni_cantate(_rms((2, -80), (2, -20), (6, -80))) == [(1.75, 4.25)]
    # voce dall'inizio alla fine: il margine non esce dall'audio
    assert regioni_cantate(_rms((3, -20))) == [(0.0, 3.0)]


def test_regioni_unisce_buchi_brevi():
    # buco di 0,5 s: un solo tratto
    assert regioni_cantate(_rms((1, -80), (2, -20), (0.5, -80), (2, -20), (5, -80))) \
        == [(0.75, 5.75)]
    # buco di 3 s: due tratti
    assert regioni_cantate(_rms((1, -80), (2, -20), (3, -80), (2, -20), (5, -80))) \
        == [(0.75, 3.25), (5.75, 8.25)]


def test_regioni_margini_che_si_toccano():
    # buco di 1,2 s (> unione) ma i margini lo coprono quasi: restano separati
    r = regioni_cantate(_rms((1, -80), (2, -20), (1.2, -80), (2, -20), (5, -80)))
    assert r == [(0.75, 3.25), (3.95, 6.45)]
    # con margine di 0,7 s si sovrappongono e si uniscono
    r = regioni_cantate(_rms((1, -80), (2, -20), (1.2, -80), (2, -20), (5, -80)),
                        margine=0.7)
    assert r == [(0.3, 6.9)]


def test_regioni_scarta_tratti_brevi():
    # 0,1 s di rumore sopra soglia: scartato
    assert regioni_cantate(_rms((2, -80), (0.1, -30), (3, -80))) == []
    # sotto soglia di poco: non e' voce
    assert regioni_cantate(_rms((2, -80), (2, -46), (3, -80))) == []


def test_frase_inventata():
    assert frase_inventata(" We'll be right back.")
    assert frase_inventata("Thank you.")
    assert frase_inventata(" Transcription by CastingWords")
    assert frase_inventata("Sottotitoli creati dalla comunità Amara.org")
    assert frase_inventata("Grazie per la visione!")
    assert frase_inventata(" Music")
    assert frase_inventata(" ♪ ♪")
    assert not frase_inventata(" Thank you for the music, the songs I'm singing")
    assert not frase_inventata(" Goddess on the mountaintop")
    assert not frase_inventata(" Dimmi dove e quando")


def test_segmento_valido():
    assert segmento_valido(" Goddess on the mountaintop", -0.3)
    assert not segmento_valido(" I don't know.", -1.05)       # decodifica fallita
    assert not segmento_valido(" We'll be right back.", -0.66)  # frase inventata
