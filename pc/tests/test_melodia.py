"""Test della melodia: segmentazione su f0 sintetiche e quantizzazione sulla griglia."""
import numpy as np
import pytest

from leggio.melodia import battute, correggi_ottave, quantizza, segmenta
from leggio.modello import Nota, NotaQ, Ritmo

PASSO = 0.01


def _da_semitoni(s):
    """Curva in semitoni (nan = non sonoro) -> t, f0 (Hz, 0 = non sonoro), confidenza."""
    s = np.asarray(s, dtype=float)
    t = np.arange(len(s)) * PASSO
    f0 = np.where(np.isnan(s), 0.0, 440.0 * 2 ** ((np.nan_to_num(s) - 69) / 12))
    conf = np.where(np.isnan(s), 0.0, 0.9)
    return t, f0, conf


def _tenuta(midi, secondi):
    return [float(midi)] * int(round(secondi / PASSO))


def _silenzio(secondi):
    return [np.nan] * int(round(secondi / PASSO))


# --- segmenta ---------------------------------------------------------------

def test_vibrato_resta_una_nota():
    # 1 s di La4 con vibrato ±0,5 semitoni a 5,5 Hz
    tt = np.arange(100) * PASSO
    t, f0, conf = _da_semitoni(69 + 0.5 * np.sin(2 * np.pi * 5.5 * tt))
    assert [n.midi for n in segmenta(t, f0, conf)] == [69]


def test_vibrato_che_parte_dal_picco_resta_una_nota():
    tt = np.arange(150) * PASSO
    t, f0, conf = _da_semitoni(69 + 0.5 * np.cos(2 * np.pi * 5.5 * tt))
    assert [n.midi for n in segmenta(t, f0, conf)] == [69]


def test_portamento_due_note():
    # Do4 0,5 s, scivolata 80 ms, Mi4 0,5 s
    s = _tenuta(60, 0.5) + list(np.linspace(60, 64, 8)) + _tenuta(64, 0.5)
    note = segmenta(*_da_semitoni(s))
    assert [n.midi for n in note] == [60, 64]
    assert note[0].inizio == pytest.approx(0.0)
    assert note[1].fine == pytest.approx(1.08, abs=0.02)


def test_note_brevissime_scartate():
    # spunto di 50 ms isolato -> ignorato
    s = _tenuta(69, 0.5) + _silenzio(0.3) + _tenuta(72, 0.05) + _silenzio(0.3) + _tenuta(67, 0.4)
    assert [n.midi for n in segmenta(*_da_semitoni(s))] == [69, 67]


def test_spunto_dentro_una_nota_non_la_spezza():
    s = _tenuta(69, 0.4) + _tenuta(74, 0.05) + _tenuta(69, 0.4)
    assert [n.midi for n in segmenta(*_da_semitoni(s))] == [69]


def test_buco_breve_ricucito_buco_lungo_no():
    corto = _tenuta(69, 0.4) + _silenzio(0.1) + _tenuta(69, 0.4)
    note = segmenta(*_da_semitoni(corto))
    assert len(note) == 1
    assert note[0].fine == pytest.approx(0.9, abs=0.011)
    lungo = _tenuta(69, 0.4) + _silenzio(0.2) + _tenuta(69, 0.4)
    assert [n.midi for n in segmenta(*_da_semitoni(lungo))] == [69, 69]


def test_bassa_confidenza_non_sonoro():
    t, f0, conf = _da_semitoni(_tenuta(69, 0.5) + _tenuta(72, 0.5))
    conf[50:] = 0.2
    assert [n.midi for n in segmenta(t, f0, conf)] == [69]
    assert [n.midi for n in segmenta(t, f0, conf, soglia_conf=0.1)] == [69, 72]


def test_tempi_delle_note():
    s = _silenzio(0.2) + _tenuta(62, 0.3) + _silenzio(0.3) + _tenuta(65, 0.4)
    note = segmenta(*_da_semitoni(s))
    assert [(n.midi, round(n.inizio, 2), round(n.fine, 2)) for n in note] == [
        (62, 0.2, 0.5), (65, 0.8, 1.2)]


def test_niente_voce_niente_note():
    assert segmenta(*_da_semitoni(_silenzio(1.0))) == []


def _scivolata(ms):
    return _tenuta(60, 0.5) + list(np.linspace(60, 64, ms // 10)) + _tenuta(64, 0.5)


@pytest.mark.parametrize("ms", [150, 300])
def test_scivolata_lenta_niente_nota_di_passaggio(ms):
    assert [n.midi for n in segmenta(*_da_semitoni(_scivolata(ms)))] == [60, 64]


def test_scivolata_lenta_la_nota_dopo_parte_dalla_scivolata():
    note = segmenta(*_da_semitoni(_scivolata(300)))
    assert note[0].fine == pytest.approx(note[1].inizio)


def test_scala_vera_di_tre_note_resta():
    s = _tenuta(60, 0.25) + _tenuta(62, 0.25) + _tenuta(64, 0.25)
    assert [n.midi for n in segmenta(*_da_semitoni(s))] == [60, 62, 64]


def test_nota_breve_non_intermedia_resta():
    # 150 ms di Re fra due Mi: non è un passaggio fra le due, resta
    s = _tenuta(64, 0.4) + _tenuta(62, 0.15) + _tenuta(64, 0.4)
    assert [n.midi for n in segmenta(*_da_semitoni(s))] == [64, 62, 64]


# --- correzione di ottava ---------------------------------------------------

def test_ottava_spuria_corretta():
    # 50 ms un'ottava sopra dentro un La4 tenuto
    s = np.array(_tenuta(69, 0.5) + _tenuta(81, 0.05) + _tenuta(69, 0.5))
    c = correggi_ottave(s)
    assert np.allclose(c, 69)


def test_ottava_spuria_un_semitono_fuori_corretta():
    s = np.array(_tenuta(69, 0.5) + _tenuta(56.2, 0.05) + _tenuta(69, 0.5))
    c = correggi_ottave(s)
    assert np.allclose(c[50:55], 68.2)


def test_salto_di_ottava_vero_tenuto():
    s = np.array(_tenuta(69, 0.5) + _tenuta(81, 0.5))
    assert np.allclose(correggi_ottave(s), s)


def test_ottava_ignora_non_sonoro():
    s = np.array(_tenuta(69, 0.3) + _silenzio(0.05) + _tenuta(69, 0.2)
                 + _tenuta(81, 0.05) + _tenuta(69, 0.3))
    c = correggi_ottave(s)
    assert np.isnan(c[30:35]).all()
    assert np.allclose(c[55:60], 69)


def test_segmenta_pulisce_le_ottave():
    s = _tenuta(69, 0.5) + _tenuta(81, 0.08) + _tenuta(69, 0.5)
    assert [n.midi for n in segmenta(*_da_semitoni(s))] == [69]


# --- quantizza --------------------------------------------------------------

def _ritmo(metro=4, beats=None, inizio=1.0, passo=0.5, n=64):
    if beats is None:
        beats = [inizio + i * passo for i in range(n)]
    return Ritmo(60 / passo, beats, beats[::metro], metro)


def _somme(q):
    return {b[0].battuta: sum(n.durata for n in b) for b in battute(q)}


def test_battute_complete():
    ritmo = _ritmo()
    note = [Nota(69, 1.0, 1.5), Nota(71, 1.6, 2.1), Nota(72, 2.9, 4.4), Nota(67, 5.3, 5.55)]
    q = quantizza(note, ritmo, 8)
    for b in battute(q):
        assert sum(n.durata for n in b) == 8
    assert q[0] == NotaQ(69, 1, 0, 2)


def test_segue_il_rallentando():
    # beat che si allargano da 0,5 a 0,7 s; nota sul 3° beat della battuta 5
    durate = np.linspace(0.5, 0.7, 40)
    beats = list(np.concatenate([[1.0], 1.0 + np.cumsum(durate)]))
    ritmo = _ritmo(beats=beats)
    t = beats[4 * 4 + 2]
    q = quantizza([Nota(69, t, t + 0.3)], ritmo, 8)
    nota = [n for n in q if n.midi == 69][0]
    assert (nota.battuta, nota.pos) == (5, 4)


def test_griglia_16_piu_fine():
    # semicroma a 120 bpm = 0,125 s, sul secondo sedicesimo
    ritmo = _ritmo()
    note = [Nota(69, 1.125, 1.25), Nota(71, 1.25, 1.5)]
    q16 = [n for n in quantizza(note, ritmo, 16) if n.midi is not None]
    assert [(n.midi, n.pos, n.durata) for n in q16] == [(69, 1, 1), (71, 2, 2)]
    assert all(s == 16 for s in _somme(quantizza(note, ritmo, 16)).values())
    q8 = [n for n in quantizza(note, ritmo, 8) if n.midi is not None]
    assert all(n.durata >= 1 for n in q8)
    assert all(s == 8 for s in _somme(quantizza(note, ritmo, 8)).values())


def test_tre_quarti_battuta_di_6():
    ritmo = _ritmo(metro=3)
    q = quantizza([Nota(69, 1.0, 1.5), Nota(71, 2.5, 3.0)], ritmo, 8)
    assert [(n.midi, n.battuta, n.pos) for n in q if n.midi] == [(69, 1, 0), (71, 2, 0)]
    assert all(s == 6 for s in _somme(q).values())


def test_sei_ottavi_beat_di_croma():
    # 6/8: il beat è la croma (0,25 s), 1 unità per beat con griglia 8
    ritmo = _ritmo(metro=6, passo=0.25)
    q = quantizza([Nota(69, 1.0, 1.75), Nota(71, 2.5, 2.75)], ritmo, 8)
    assert [(n.midi, n.battuta, n.pos, n.durata) for n in q if n.midi] == [
        (69, 1, 0, 3), (71, 2, 0, 1)]
    assert all(s == 6 for s in _somme(q).values())


def test_nota_a_cavallo_della_stanghetta_divisa_e_legata():
    ritmo = _ritmo()
    q = quantizza([Nota(69, 2.5, 3.5)], ritmo, 8)  # dal 4° beat della 1 al 2° della 2
    suonate = [n for n in q if n.midi is not None]
    assert suonate == [NotaQ(69, 1, 6, 2, legata=True), NotaQ(69, 2, 0, 2, legata=False)]
    assert all(s == 8 for s in _somme(q).values())


def test_pause_non_legate():
    q = quantizza([Nota(69, 1.0, 1.5), Nota(71, 6.0, 6.5)], _ritmo(), 8)
    assert not any(n.legata for n in q if n.midi is None)


def test_levare_in_battuta_0():
    ritmo = _ritmo(inizio=1.0)
    beats = [0.5] + ritmo.beats  # il primo downbeat resta a 1,0
    ritmo = Ritmo(120.0, beats, [1.0, 3.0, 5.0], 4)
    q = quantizza([Nota(67, 0.75, 1.0), Nota(69, 1.0, 1.5)], ritmo, 8)
    zero = [n for n in q if n.battuta == 0]
    assert zero == [NotaQ(None, 0, 0, 1), NotaQ(67, 0, 1, 1)]
    assert q[2] == NotaQ(69, 1, 0, 2)
    assert all(s == 8 for b, s in _somme(q).items() if b >= 1)


def test_levare_prima_del_primo_beat_estrapolato():
    # nota prima del primo beat rilevato: estrapolata col primo intervallo
    q = quantizza([Nota(67, 0.5, 1.0), Nota(69, 1.0, 1.5)], _ritmo(inizio=1.0), 8)
    assert [(n.midi, n.battuta, n.pos, n.durata) for n in q if n.battuta == 0] == [(67, 0, 0, 2)]


def test_levare_di_una_battuta_intera_resta_battuta_0():
    q = quantizza([Nota(67, 0.0, 0.5), Nota(69, 1.0, 1.5)], _ritmo(inizio=2.0), 8)
    assert [n.battuta for n in q if n.midi == 67] == [0]
    assert sum(n.durata for n in q if n.battuta == 0) == 8


def test_canto_oltre_una_battuta_prima_del_downbeat_errore():
    with pytest.raises(ValueError, match="estendi_indietro"):
        quantizza([Nota(67, 0.0, 0.5), Nota(69, 3.0, 3.5)], _ritmo(inizio=3.0), 8)


def test_estrapola_dopo_l_ultimo_beat():
    ritmo = _ritmo(n=8)  # beat da 1,0 a 4,5
    q = quantizza([Nota(69, 5.0, 5.5)], ritmo, 8)  # beat 8 estrapolato
    nota = [n for n in q if n.midi == 69][0]
    assert (nota.battuta, nota.pos, nota.durata) == (3, 0, 2)


def test_durata_minima_una_unita():
    q = quantizza([Nota(69, 1.0, 1.05)], _ritmo(), 8)
    assert q[0] == NotaQ(69, 1, 0, 1)


def test_pausa_breve_assorbita_dalla_nota_precedente():
    # 0,2 s di pausa = 0,8 crome a 120 bpm
    q = quantizza([Nota(69, 1.0, 1.3), Nota(71, 1.5, 2.0)], _ritmo(), 8)
    assert [(n.midi, n.pos, n.durata) for n in q[:2]] == [(69, 0, 2), (71, 2, 2)]


def test_lettura_legata_pausa_sotto_il_beat_assorbita():
    # beat = 0,5 s: pausa di 0,4 beat (0,2 s) e di mezzo beat (1 unità) spariscono
    q = quantizza([Nota(69, 1.0, 1.3), Nota(71, 1.5, 1.75), Nota(72, 2.0, 2.5)], _ritmo(), 8)
    assert [(n.midi, n.pos, n.durata) for n in q[:3]] == [(69, 0, 2), (71, 2, 2), (72, 4, 2)]


def test_lettura_legata_pausa_di_un_beat_o_piu_resta():
    # pausa di 1,2 beat (0,6 s) resta; pausa di esattamente 1 beat resta
    q = quantizza([Nota(69, 1.0, 1.5), Nota(71, 2.1, 2.5), Nota(72, 3.0, 3.5)], _ritmo(), 8)
    assert [(n.midi, n.pos, n.durata) for n in q[:5]] == [
        (69, 0, 2), (None, 2, 2), (71, 4, 2), (None, 6, 2), (72, 0, 2)]


def test_lettura_legata_con_griglia_16():
    # pausa di 0,4 beat = 1,6 sedicesimi: assorbita anche se più lunga di 1 unità
    q = quantizza([Nota(69, 1.0, 1.3), Nota(71, 1.5, 2.0)], _ritmo(), 16)
    assert [(n.midi, n.pos, n.durata) for n in q[:2]] == [(69, 0, 4), (71, 4, 4)]


def test_nota_di_una_unita_fra_due_uguali_unita():
    ritmo = _ritmo()
    note = [Nota(69, 1.0, 1.5), Nota(71, 1.5, 1.75), Nota(69, 1.75, 2.5)]
    q = quantizza(note, ritmo, 8)
    assert [(n.midi, n.pos, n.durata) for n in q if n.midi] == [(69, 0, 6)]
    # con griglia 16 la nota è di 2 unità e resta
    q16 = quantizza(note, ritmo, 16)
    assert [n.midi for n in q16 if n.midi] == [69, 71, 69]


def test_note_uguali_ripetute_non_unite():
    note = [Nota(69, 1.0, 1.5), Nota(69, 1.5, 1.75), Nota(69, 1.75, 2.5)]
    q = quantizza(note, _ritmo(), 8)
    assert [n.durata for n in q if n.midi] == [2, 1, 3]


def test_note_sovrapposte_non_si_accavallano():
    q = quantizza([Nota(69, 1.0, 1.6), Nota(71, 1.4, 2.0)], _ritmo(), 8)
    suonate = [n for n in q if n.midi]
    assert [(n.pos, n.durata) for n in suonate] == [(0, 2), (2, 2)]


def test_quantizza_vuota():
    assert quantizza([], _ritmo(), 8) == []


@pytest.mark.modelli
def test_altezza_rmvpe_su_tono_sintetico(tmp_path):
    import soundfile as sf

    from leggio import melodia

    if not melodia.PESI_RMVPE.exists():
        pytest.skip("pesi di RMVPE assenti")
    sr = 44100
    tt = np.arange(int(1.5 * sr)) / sr
    # La4 con qualche armonica, come una voce molto semplice
    y = sum(0.3 / k * np.sin(2 * np.pi * 440 * k * tt) for k in (1, 2, 3))
    sf.write(str(tmp_path / "voce.wav"), np.stack([y, y], axis=1), sr)
    t, f0, conf = melodia.altezza(tmp_path / "voce.wav")
    assert len(t) == len(f0) == len(conf)
    assert t[1] - t[0] == pytest.approx(0.01)
    centro = slice(20, 130)
    assert np.median(f0[centro]) == pytest.approx(440, rel=0.02)
    assert np.median(conf[centro]) > 0.5
    assert [n.midi for n in segmenta(t, f0, conf)] == [69]


def test_pesi_rmvpe_mancanti_errore_in_italiano(tmp_path, monkeypatch):
    from leggio import melodia
    from leggio.audio import ErroreLeggio
    monkeypatch.setattr(melodia, "PESI_RMVPE", tmp_path / "rmvpe.pt")
    monkeypatch.setattr(melodia, "_modelli", {})
    with pytest.raises(ErroreLeggio, match="rmvpe.pt") as e:
        melodia._rmvpe()
    assert str(tmp_path) in str(e.value)


def test_passaggio_fitto_una_nota_per_casella_senza_spingere_avanti():
    # 8 semicrome in un battito (0,0625 s l'una) e poi una nota sul battito dopo:
    # con griglia 8 restano al massimo 2 note nel battito e la nota dopo resta al suo posto
    ritmo = _ritmo()
    corse = [Nota(60 + k, 1.0 + k * 0.0625, 1.0 + (k + 1) * 0.0625) for k in range(8)]
    q = quantizza(corse + [Nota(72, 1.5, 2.0)], ritmo, 8)
    suonate = [(n.midi, n.pos, n.durata) for n in q if n.midi is not None]
    assert len([s for s in suonate if s[1] < 2]) <= 2
    assert (72, 2, 2) in suonate
    assert all(s == 8 for s in _somme(q).values())


def test_griglia_4_un_quarto_per_casella():
    ritmo = _ritmo()
    note = [Nota(69, 1.0, 1.25), Nota(71, 1.25, 1.5), Nota(72, 1.5, 2.5)]
    q = quantizza(note, ritmo, 4)
    assert [(n.midi, n.pos, n.durata) for n in q if n.midi] == [(69, 0, 1), (72, 1, 2)]
    assert all(s == 4 for s in _somme(q).values())
