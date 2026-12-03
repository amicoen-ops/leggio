from leggio.modello import Ritmo
from leggio.ritmo import dimezza_se_veloce, metro_da_battiti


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
