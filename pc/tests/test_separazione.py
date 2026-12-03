"""Test della separazione voce/base."""
from pathlib import Path

import numpy as np
import pytest
import soundfile as sf

from leggio.separazione import separa

SR = 44100


def _mix_sintetico(percorso: Path) -> tuple[np.ndarray, np.ndarray]:
    """Accordo sostenuto + 'voce' con vibrato a tratti. Ritorna (mix, maschera voce)."""
    t = np.arange(int(SR * 20)) / SR
    accordo = sum(np.sin(2 * np.pi * f * t) for f in (220, 277.18, 329.63)) * 0.15
    vibrato = np.sin(2 * np.pi * 440 * t + 3 * np.sin(2 * np.pi * 5 * t))
    attiva = ((t % 10) < 5) & (t >= 0)  # voce nei primi 5 s di ogni 10
    voce = 0.4 * vibrato * attiva
    mix = (accordo + voce).astype(np.float32)
    sf.write(str(percorso), np.stack([mix, mix], axis=1), SR)
    return mix, attiva


@pytest.mark.modelli
def test_separa_mix_sintetico(tmp_path):
    mix_wav = tmp_path / "mix.wav"
    _, attiva = _mix_sintetico(mix_wav)
    chiamate = []
    base, voce = separa(mix_wav, tmp_path / "out", qualita="veloce", progresso=chiamate.append)
    assert base.name == "base.wav" and voce.name == "voce.wav"
    v, sr = sf.read(str(voce))
    v = v.mean(axis=1) if v.ndim > 1 else v
    attiva = attiva[: len(v)]
    margine = SR // 2  # scarto di 0,5 s attorno ai passaggi
    from scipy.ndimage import binary_erosion
    dentro = binary_erosion(attiva, iterations=margine)
    fuori = binary_erosion(~attiva, iterations=margine)
    e_dentro = np.mean(v[dentro] ** 2)
    e_fuori = np.mean(v[fuori] ** 2)
    assert e_fuori < 0.10 * e_dentro
    assert chiamate[0] == 0.0 and chiamate[-1] == 1.0
    assert chiamate == sorted(chiamate)
    # niente file temporanei lasciati
    assert sorted(p.name for p in (tmp_path / "out").iterdir()) == ["base.wav", "voce.wav"]


def test_qualita_sconosciuta(tmp_path):
    with pytest.raises(ValueError, match="qualita"):
        separa(tmp_path / "x.wav", tmp_path, qualita="boh")


class _SeparatoreFinto:
    """Scrive come voce l'audio ricevuto e come base il silenzio."""

    def __init__(self, cartella):
        self.cartella = cartella

    def separate(self, percorso):
        x, sr = sf.read(percorso, dtype="float32")
        sf.write(str(self.cartella / "p_(Vocals)_m.wav"), x, sr, subtype="FLOAT")
        sf.write(str(self.cartella / "p_(Instrumental)_m.wav"), x * 0, sr, subtype="FLOAT")
        return ["p_(Vocals)_m.wav", "p_(Instrumental)_m.wav"]


def test_pezzi_ricomposti_senza_buchi(tmp_path, monkeypatch):
    import leggio.separazione as sez

    monkeypatch.setattr(sez, "_crea_separatore", lambda q, c: _SeparatoreFinto(c))
    sr = 8000
    x = np.random.default_rng(0).uniform(-0.5, 0.5, (sr * 150, 2)).astype(np.float32)
    sf.write(str(tmp_path / "in.wav"), x, sr)
    chiamate = []
    base, voce = separa(tmp_path / "in.wav", tmp_path / "out", progresso=chiamate.append)
    v, _ = sf.read(str(voce), dtype="float32")
    assert len(v) == len(x)
    assert np.max(np.abs(v - x)) < 1e-3  # solo l'errore di 16 bit
    assert chiamate[0] == 0.0 and chiamate[-1] == 1.0 and chiamate == sorted(chiamate)
    assert len(chiamate) > 3


class _SeparatoreChePerPezzo(_SeparatoreFinto):
    """Come il vero audio-separator con soglia 0.9: riduce un pezzo se il picco supera la soglia.

    Qui la soglia e' letta dal parametro con cui viene creato il separatore.
    """

    def __init__(self, cartella, soglia):
        super().__init__(cartella)
        self.soglia = soglia

    def separate(self, percorso):
        x, sr = sf.read(percorso, dtype="float32")
        picco = float(np.max(np.abs(x)))
        if picco > self.soglia:
            x = x * (self.soglia / picco)
        sf.write(str(self.cartella / "p_(Vocals)_m.wav"), x, sr, subtype="FLOAT")
        sf.write(str(self.cartella / "p_(Instrumental)_m.wav"), x * 0.5, sr, subtype="FLOAT")
        return ["p_(Vocals)_m.wav", "p_(Instrumental)_m.wav"]


def test_nessuno_scalino_di_livello_e_nessun_clipping(tmp_path, monkeypatch):
    import leggio.separazione as sez

    soglie = []

    class Finto:
        def __init__(self, output_dir, **kw):
            soglie.append(kw["normalization_threshold"])
            self.interno = _SeparatoreChePerPezzo(Path(output_dir), kw["normalization_threshold"])

        def load_model(self, nome):
            pass

        def separate(self, percorso):
            return self.interno.separate(percorso)

    import audio_separator.separator as modulo
    monkeypatch.setattr(modulo, "Separator", Finto)
    sr = 8000
    t = np.arange(sr * 130) / sr
    # brano forte: picco 0.98 nel primo pezzo, 0.6 nei successivi (diversa normalizzazione per pezzo)
    x = (0.6 * np.sin(2 * np.pi * 220 * t)).astype(np.float32)
    x[: sr * 20] *= 0.98 / 0.6
    x = np.stack([x, x], axis=1)
    sf.write(str(tmp_path / "in.wav"), x, sr)
    base, voce = sez.separa(tmp_path / "in.wav", tmp_path / "out", qualita="veloce")
    assert soglie[0] == 1.0  # normalizzazione per pezzo praticamente spenta
    v, _ = sf.read(str(voce), dtype="float32")
    b, _ = sf.read(str(base), dtype="float32")
    assert np.max(np.abs(v)) <= 1.0 and np.max(np.abs(b)) <= 1.0
    assert np.max(np.abs(v - x)) < 1e-3
    assert np.max(np.abs(b - 0.5 * x)) < 1e-3
    # RMS prima e dopo la giunzione a 56 s
    j = 56 * sr
    r1 = np.sqrt(np.mean(v[j - 3 * sr:j - sr] ** 2)); r2 = np.sqrt(np.mean(v[j + sr:j + 3 * sr] ** 2))
    assert r1 == pytest.approx(r2, rel=0.02)


def test_guadagno_globale_se_supera_il_fondo_scala(tmp_path, monkeypatch):
    import leggio.separazione as sez

    class Forte(_SeparatoreFinto):
        def separate(self, percorso):
            x, sr = sf.read(percorso, dtype="float32")
            sf.write(str(self.cartella / "p_(Vocals)_m.wav"), x * 1.5, sr, subtype="FLOAT")
            sf.write(str(self.cartella / "p_(Instrumental)_m.wav"), x * 0.3, sr, subtype="FLOAT")
            return ["p_(Vocals)_m.wav", "p_(Instrumental)_m.wav"]

    monkeypatch.setattr(sez, "_crea_separatore", lambda q, c: Forte(c))
    sr = 8000
    x = np.random.default_rng(1).uniform(-0.8, 0.8, (sr * 100, 2)).astype(np.float32)
    sf.write(str(tmp_path / "in.wav"), x, sr)
    base, voce = sez.separa(tmp_path / "in.wav", tmp_path / "out")
    v, _ = sf.read(str(voce), dtype="float32"); b, _ = sf.read(str(base), dtype="float32")
    assert np.max(np.abs(v)) <= 1.0
    # un solo guadagno: il rapporto voce/base resta 5 ovunque
    m = np.abs(b) > 0.05
    assert np.allclose(v[m] / b[m], 5.0, rtol=0.02)


class _SeparatoreGenerico:
    """Separatore finto con stem e fattore configurabili; `taglio` accorcia lo stem principale."""

    def __init__(self, cartella, stem, fattore=1.0, taglio=0):
        self.cartella, self.stem, self.fattore, self.taglio = cartella, stem, fattore, taglio

    def separate(self, percorso):
        x, sr = sf.read(percorso, dtype="float32")
        nome = f"p_({self.stem})_m.wav"
        sf.write(str(self.cartella / nome), (x * self.fattore)[: len(x) - self.taglio], sr, subtype="FLOAT")
        return [nome]


def _ingresso(tmp_path, secondi=10, sr=8000):
    x = np.random.default_rng(2).uniform(-0.4, 0.4, (sr * secondi, 2)).astype(np.float32)
    sf.write(str(tmp_path / "in.wav"), x, sr)
    return x


def test_separa_cori_somma_uguale_ingresso(tmp_path, monkeypatch):
    import leggio.separazione as sez

    monkeypatch.setattr(sez, "_crea_separatore", lambda l, c: _SeparatoreGenerico(c, "Vocals", 0.25))
    x = _ingresso(tmp_path)
    solista, cori = sez.separa_cori(tmp_path / "in.wav", tmp_path / "out")
    assert solista.name == "voce_solista.wav" and cori.name == "cori.wav"
    s, _ = sf.read(str(solista), dtype="float32")
    c, _ = sf.read(str(cori), dtype="float32")
    assert np.allclose(s + c, x, atol=1e-3)
    # lo stem "(Vocals)" del karaoke e' la solista, il resto sono i cori
    assert np.allclose(s, 0.25 * x, atol=1e-3)
    assert np.allclose(c, 0.75 * x, atol=1e-3)


def test_sottrazione_oltre_fondo_scala_somma_esatta(tmp_path, monkeypatch):
    import leggio.separazione as sez

    # il modello sbaglia fase: lo stem principale supera il fondo scala, il resto anche
    monkeypatch.setattr(sez, "_crea_separatore", lambda l, c: _SeparatoreGenerico(c, "Vocals", -1.5))
    sr = 8000
    x = np.random.default_rng(3).uniform(-0.6, 0.6, (sr * 10, 2)).astype(np.float32)
    sf.write(str(tmp_path / "in.wav"), x, sr)
    solista, cori = sez.separa_cori(tmp_path / "in.wav", tmp_path / "out")
    s, _ = sf.read(str(solista), dtype="float32")
    c, _ = sf.read(str(cori), dtype="float32")
    assert np.max(np.abs(c)) > 1.0
    assert np.allclose(s + c, x, atol=1e-4)


def test_togli_sax_sceglie_woodwinds_non_no_woodwinds(tmp_path, monkeypatch):
    import leggio.separazione as sez

    class Sax:
        def __init__(self, cartella):
            self.cartella = cartella

        def separate(self, percorso):
            x, sr = sf.read(percorso, dtype="float32")
            sf.write(str(self.cartella / "x_(No Woodwinds)_m.wav"), x, sr, subtype="FLOAT")
            sf.write(str(self.cartella / "x_(Woodwinds)_m.wav"), x * 0, sr, subtype="FLOAT")
            return ["x_(No Woodwinds)_m.wav", "x_(Woodwinds)_m.wav"]

    monkeypatch.setattr(sez, "_crea_separatore", lambda l, c: Sax(c))
    x = _ingresso(tmp_path)
    sax, senza = sez.togli_sax(tmp_path / "in.wav", tmp_path / "out")
    s, _ = sf.read(str(sax), dtype="float32")
    b, _ = sf.read(str(senza), dtype="float32")
    assert np.max(np.abs(s)) < 1e-3
    assert np.allclose(b, x, atol=1e-3)


def test_stem_principale_mancante_errore_italiano(tmp_path, monkeypatch):
    import leggio.separazione as sez

    monkeypatch.setattr(sez, "_crea_separatore", lambda l, c: _SeparatoreGenerico(c, "Instrumental"))
    _ingresso(tmp_path)
    with pytest.raises(RuntimeError, match="Nessuna traccia") as e:
        sez.togli_sax(tmp_path / "in.wav", tmp_path / "out")
    assert "p_(Instrumental)_m.wav" in str(e.value)


def test_pesi_richiesti_cori_sax():
    import leggio.separazione as sez

    assert [p.name for p in sez.pesi_richiesti("cori")] == [
        "mel_band_roformer_karaoke_aufr33_viperx_sdr_10.1956.ckpt",
        "mel_band_roformer_karaoke_aufr33_viperx_sdr_10.1956_config.yaml"]
    assert [p.name for p in sez.pesi_richiesti("sax")] == ["17_HP-Wind_Inst-UVR.pth"]
    assert sez.STEM_PRINCIPALE["sax"] == "(woodwinds)"


def test_lunghezze_diverse_allineate(tmp_path, monkeypatch):
    import leggio.separazione as sez

    monkeypatch.setattr(sez, "_crea_separatore",
                        lambda l, c: _SeparatoreGenerico(c, "Vocals", 0.5, taglio=100))
    x = _ingresso(tmp_path)
    solista, cori = sez.separa_cori(tmp_path / "in.wav", tmp_path / "out")
    for p in (solista, cori):
        assert len(sf.read(str(p))[0]) == len(x)
