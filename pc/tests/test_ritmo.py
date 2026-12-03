import numpy as np
import pytest

from leggio.modello import Ritmo
from leggio.ritmo import dimezza_se_veloce, estendi_indietro, metro_da_battiti


def _veloce():
    beats = [i * 0.33 for i in range(32)]
    return Ritmo(182.0, beats, [beats[i] for i in range(0, 32, 4)], 4)


def test_dimezza_tempo_doppio_conserva_i_downbeat():
    r = dimezza_se_veloce(_veloce())
    assert r.bpm == 91.0
    assert len(r.beats) == 16
    assert r.beats[:3] == [0.0, 0.66, 1.32]
    assert all(d in r.beats for d in r.downbeats)
    assert set(r.downbeats) <= set(_veloce().downbeats)


def test_dimezza_sceglie_la_fase_dei_downbeat():
    beats = [i * 0.33 for i in range(32)]
    r0 = Ritmo(182.0, beats, [beats[i] for i in range(1, 32, 4)], 4)
    r = dimezza_se_veloce(r0)
    assert r.beats[0] == beats[1]
    assert r.metro == 4
    assert all(d in r.beats for d in r.downbeats)


def test_tempo_normale_non_cambia():
    r = Ritmo(120.0, [i * 0.5 for i in range(8)], [0.0, 2.0], 4)
    assert dimezza_se_veloce(r) == r


def test_metro_e_la_moda_dei_battiti_tra_downbeat():
    beats = [i * 0.5 for i in range(12)]
    assert metro_da_battiti(beats, [0.0, 1.5, 3.0, 4.5]) == 3
    assert metro_da_battiti(beats, [0.0, 2.0, 4.0]) == 4
    assert metro_da_battiti(beats, []) == 4


def test_metro_due_dopo_dimezzamento_diventa_quattro():
    # downbeat ogni 4 battiti veloci = 2 battiti reali: si tiene un downbeat su due
    r = dimezza_se_veloce(_veloce())
    assert r.bpm == 91.0
    assert r.metro == 4
    assert r.downbeats == _veloce().downbeats[::2]
    assert all(d in r.beats for d in r.downbeats)


def _quattro(inizio=5.0, passo=0.5, n=16, primo_forte=0):
    beats = [inizio + i * passo for i in range(n)]
    return Ritmo(60 / passo, beats, beats[primo_forte::4], 4)


def test_estendi_indietro_nessun_cambio_se_gia_prima():
    r = _quattro()
    assert estendi_indietro(r, 5.0) == r
    assert estendi_indietro(r, 6.0) == r


def test_estendi_indietro_aggiunge_battute_intere():
    r = estendi_indietro(_quattro(), 2.5)  # battuta = 2 s: servono 2 battute
    assert r.downbeats[0] == pytest.approx(1.0)
    assert r.downbeats[:3] == pytest.approx([1.0, 3.0, 5.0])
    assert r.beats[:9] == pytest.approx([1.0 + 0.5 * i for i in range(9)])
    assert r.downbeats[2:] == _quattro().downbeats
    assert r.beats[8:] == _quattro().beats
    assert (r.bpm, r.metro) == (120.0, 4)


def test_estendi_indietro_usa_i_beat_prima_del_downbeat():
    # beat rilevati prima del primo downbeat (levare): non si duplicano
    r0 = _quattro(inizio=5.0, primo_forte=2)  # primo downbeat a 6,0
    r = estendi_indietro(r0, 4.5)
    assert r.downbeats[0] == pytest.approx(4.0)
    assert r.beats[:4] == pytest.approx([4.0, 4.5, 5.0, 5.5])
    assert len(r.beats) == len(r0.beats) + 2


def test_estendi_indietro_usa_il_primo_intervallo():
    beats = [5.0, 5.6, 6.1, 6.6, 7.1, 7.6, 8.1, 8.6]
    r = estendi_indietro(Ritmo(120.0, beats, [5.0, 7.1], 4), 4.0)
    assert r.downbeats[0] == pytest.approx(5.0 - 4 * 0.6)
    assert r.beats[:4] == pytest.approx([5.0 - 2.4, 5.0 - 1.8, 5.0 - 1.2, 5.0 - 0.6])


@pytest.mark.parametrize("battiti", [np.zeros((0, 2)), np.array([[1.0, 1]]), np.array([[1.0, 2], [1.5, 3]])])
def test_nessun_battito_errore_in_italiano(monkeypatch, battiti):
    from leggio import compat
    from leggio.audio import ErroreLeggio
    from leggio.ritmo import analizza_ritmo
    monkeypatch.setattr(compat, "battiti_madmom", lambda wav: battiti)
    with pytest.raises(ErroreLeggio, match="Non trovo il tempo"):
        analizza_ritmo("base.wav")


def test_estendi_indietro_puo_dare_tempi_negativi():
    r = Ritmo(120.0, [0.4 + 0.5 * i for i in range(12)], [0.4 + 2.0 * i for i in range(3)], 4)
    e = estendi_indietro(r, 0.1)
    assert e.downbeats[0] == pytest.approx(-1.6) and e.beats[0] == pytest.approx(-1.6)
    assert np.allclose(np.diff(e.beats), 0.5)  # griglia regolare, nessun tempo schiacciato a 0
