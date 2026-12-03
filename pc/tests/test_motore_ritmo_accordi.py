"""Prova con i modelli veri su un estratto di 20 s (le canzoni non si committano)."""
from pathlib import Path

import pytest

PC = Path(__file__).resolve().parents[1]


@pytest.mark.modelli
def test_ritmo_e_accordi_su_estratto(tmp_path):
    import soundfile as sf

    from leggio.accordi import PESI_BTC, pulisci_accordi, riconosci_accordi
    from leggio.ritmo import analizza_ritmo

    stem = PC / "prove" / "risultati" / "heart_of_glass" / "sep_htdemucs_base.wav"
    if not stem.exists() or not PESI_BTC.exists():
        pytest.skip("stem o pesi BTC assenti")
    y, sr = sf.read(stem)
    wav = tmp_path / "estratto.wav"
    sf.write(wav, y[20 * sr:40 * sr], sr)

    ritmo = analizza_ritmo(wav)
    gap = [b - a for a, b in zip([0.0] + ritmo.downbeats, ritmo.downbeats + [20.0])]
    assert max(gap) <= 2.5
    accordi = pulisci_accordi(riconosci_accordi(wav), ritmo)
    assert accordi
