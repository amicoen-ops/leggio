"""Separazione di voce e base con audio-separator (solo CPU).

Per stare in 8 GB di RAM il brano si separa a pezzi di 60 secondi, con 4 secondi
di sovrapposizione uniti con dissolvenza. Dentro ogni pezzo il modello lavora
a sua volta a segmenti (RoFormer: segment_size 256, batch 1, overlap 2).
"""
from __future__ import annotations

import shutil
import tempfile
from pathlib import Path
from typing import Callable

import numpy as np
import soundfile as sf

CARTELLA_MODELLI = Path(__file__).resolve().parents[1] / "modelli" / "separatori"
PEZZO_S = 60.0
SOVRAPPOSIZIONE_S = 4.0
# i pezzi entrano nel modello a meta' volume (guadagno unico, poi raddoppiato): cosi' le tracce
# separate non superano il fondo scala e la soglia 1.0 non le scala mai
GUADAGNO_INGRESSO = 0.5

# qualita -> nome del modello in audio-separator
MODELLI = {"alta": "vocals_mel_band_roformer.ckpt", "veloce": "htdemucs.yaml"}
# file che devono essere in CARTELLA_MODELLI (altrimenti audio-separator li scaricherebbe)
FILE_MODELLI = {"alta": ["vocals_mel_band_roformer.ckpt", "vocals_mel_band_roformer.yaml"],
                "veloce": ["htdemucs.yaml", "955717e8-8726e21a.th"]}


def pesi_richiesti(qualita: str) -> list[Path]:
    """File dei pesi del separatore per la qualità data."""
    return [CARTELLA_MODELLI / n for n in FILE_MODELLI[qualita]]


def _crea_separatore(qualita: str, cartella_uscita: Path):
    from audio_separator.separator import Separator

    kw = {}
    if qualita == "alta":
        kw["mdxc_params"] = {"segment_size": 256, "override_model_segment_size": False,
                             "batch_size": 1, "overlap": 2, "pitch_shift": 0}
    # soglia 1.0 (il massimo): audio-separator non deve cambiare il volume di un singolo pezzo,
    # darebbe scalini di livello tra un pezzo e l'altro
    sep = Separator(output_dir=str(cartella_uscita), output_format="WAV", log_level=40,
                    normalization_threshold=1.0,
                    model_file_dir=str(CARTELLA_MODELLI), **kw)
    sep.load_model(MODELLI[qualita])
    return sep


def _separa_pezzo(sep, pezzo_wav: Path, lavoro: Path) -> tuple[np.ndarray, np.ndarray]:
    """Separa un file e ritorna (voce, base) come array (campioni, canali)."""
    usciti = sep.separate(str(pezzo_wav))
    file = [Path(f) if Path(f).is_absolute() else lavoro / f for f in usciti]
    voce, altri = None, []
    for f in file:
        # il nome contiene "(vocals)" in minuscolo o "(Vocals)": si confronta senza maiuscole
        if "(vocals)" in f.name.lower():
            voce = sf.read(str(f), dtype="float32")[0]
        else:
            altri.append(sf.read(str(f), dtype="float32")[0])
        f.unlink(missing_ok=True)
    if voce is None:
        raise RuntimeError(f"Nessuna traccia della voce tra i risultati: {[f.name for f in file]}")
    n = min([len(voce)] + [len(a) for a in altri])
    base = sum(a[:n] for a in altri)
    return voce[:n], base


def separa(wav: Path, cartella: Path, qualita: str = "alta",
           progresso: Callable[[float], None] = lambda p: None) -> tuple[Path, Path]:
    """Separa il WAV in base e voce. Ritorna (base.wav, voce.wav) dentro `cartella`."""
    if qualita not in MODELLI:
        raise ValueError(f"qualita sconosciuta: {qualita!r} (usare 'alta' o 'veloce')")
    wav, cartella = Path(wav), Path(cartella)
    cartella.mkdir(parents=True, exist_ok=True)
    progresso(0.0)

    audio, sr = sf.read(str(wav), dtype="float32", always_2d=True)
    totale = len(audio)
    passo = int((PEZZO_S - SOVRAPPOSIZIONE_S) * sr)
    lunghezza = int(PEZZO_S * sr)
    sovr = int(SOVRAPPOSIZIONE_S * sr)
    inizi = list(range(0, max(totale - sovr, 1), passo))

    voce_tot = np.zeros_like(audio)
    base_tot = np.zeros_like(audio)
    lavoro = Path(tempfile.mkdtemp(prefix="leggio_sep_"))
    try:
        sep = _crea_separatore(qualita, lavoro)
        for i, inizio in enumerate(inizi):
            fine = min(inizio + lunghezza, totale)
            pezzo_wav = lavoro / "pezzo.wav"
            sf.write(str(pezzo_wav), audio[inizio:fine] * GUADAGNO_INGRESSO, sr, subtype="FLOAT")
            v, b = _separa_pezzo(sep, pezzo_wav, lavoro)
            v, b = v / GUADAGNO_INGRESSO, b / GUADAGNO_INGRESSO
            pezzo_wav.unlink(missing_ok=True)
            n = min(len(v), fine - inizio)
            # dissolvenza lineare nelle zone condivise con il pezzo prima e con quello dopo
            peso = np.ones(n, dtype=np.float32)
            if i > 0:
                k = min(sovr, n)
                peso[:k] = np.linspace(0.0, 1.0, k, dtype=np.float32)
            if i < len(inizi) - 1:
                k = min(sovr, n)
                peso[n - k:] *= np.linspace(1.0, 0.0, k, dtype=np.float32)
            voce_tot[inizio:inizio + n] += v[:n] * peso[:, None]
            base_tot[inizio:inizio + n] += b[:n] * peso[:, None]
            # l'ultimo 5% e' la scrittura dei file
            progresso(0.95 * (i + 1) / len(inizi))
        # se i pezzi uniti superano il fondo scala, un solo guadagno uguale per tutto il brano
        picco = max(float(np.max(np.abs(voce_tot))), float(np.max(np.abs(base_tot))))
        if picco > 0.999:
            guadagno = 0.999 / picco
            voce_tot *= guadagno
            base_tot *= guadagno
        base_wav, voce_wav = cartella / "base.wav", cartella / "voce.wav"
        sf.write(str(base_wav), base_tot, sr, subtype="PCM_16")
        sf.write(str(voce_wav), voce_tot, sr, subtype="PCM_16")
    finally:
        shutil.rmtree(lavoro, ignore_errors=True)
    progresso(1.0)
    return base_wav, voce_wav
