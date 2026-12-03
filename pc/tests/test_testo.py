"""Test di testo.py: righe, soglia di livello e (marcati) modelli Whisper."""
import numpy as np
import pytest
import soundfile as sf

from leggio.modello import Parola
from leggio.testo import in_righe, parola_udibile, rms_db_a_finestre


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
    # mediana: piu' di meta' della parola in zona forte -> udibile
    assert parola_udibile(rms, 0.5, 1.2)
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
