"""Riconoscimento accordi con BTC (Park et al., ISMIR 2019, modello large_voca, 170 accordi).

Solo inferenza: nessuna dipendenza oltre a torch, numpy, librosa e pyyaml.
Codice del modello copiato da https://github.com/jayg996/BTC-ISMIR19 (licenza MIT).
"""
from __future__ import annotations

from pathlib import Path

import librosa
import numpy as np
import torch

from .btc_model import BTC_model
from .utils.hparams import HParams

_QUI = Path(__file__).resolve().parent
_RADICI = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]
_QUALITA = ["min", "maj", "dim", "aug", "min6", "maj6", "min7", "minmaj7", "maj7", "7", "dim7", "hdim7", "sus2", "sus4"]


def simboli_large_voca() -> dict[int, str]:
    """Indice di uscita -> simbolo ('C', 'C:min7', ..., 'X' sconosciuto, 'N' nessun accordo)."""
    d = {169: "N", 168: "X"}
    for i in range(168):
        radice, q = _RADICI[i // 14], i % 14
        d[i] = radice if q == 1 else f"{radice}:{_QUALITA[q]}"
    return d


def _caratteristiche(wav: str, cfg) -> tuple[np.ndarray, float]:
    sr, durata = cfg.mp3["song_hz"], cfg.mp3["inst_len"]
    y, _ = librosa.load(wav, sr=sr, mono=True)
    passo = int(sr * durata)
    pezzi = []
    for a in range(0, len(y), passo):
        pezzo = y[a:a + passo]
        if len(pezzo) == 0:
            break
        pezzi.append(librosa.cqt(pezzo, sr=sr, n_bins=cfg.feature["n_bins"],
                                 bins_per_octave=cfg.feature["bins_per_octave"],
                                 hop_length=cfg.feature["hop_length"]))
    cqt = np.concatenate(pezzi, axis=1)
    return np.log(np.abs(cqt) + 1e-6), durata / cfg.model["timestep"]


def carica_modello(pesi: str | Path):
    """Carica `btc_model_large_voca.pt`. Ritorna (config, modello, media, dev_std)."""
    cfg = HParams.load(str(_QUI / "run_config.yaml"))
    cfg.feature["large_voca"] = True
    cfg.model["num_chords"] = 170
    ck = torch.load(str(pesi), map_location="cpu", weights_only=False)
    m = BTC_model(config=cfg.model)
    m.load_state_dict(ck["model"])
    m.eval()
    return cfg, m, ck["mean"], ck["std"]


def riconosci_accordi(wav: str | Path, pesi: str | Path, modello=None) -> list[tuple[float, float, str]]:
    """Ritorna [(inizio_s, fine_s, simbolo)]. `modello` = risultato di carica_modello (evita di ricaricare)."""
    cfg, m, media, dev = modello or carica_modello(pesi)
    feat, fps = _caratteristiche(str(wav), cfg)
    feat = (feat.T - media) / dev
    T = cfg.model["timestep"]
    feat = np.pad(feat, ((0, T - feat.shape[0] % T), (0, 0)))
    x = torch.tensor(feat, dtype=torch.float32).unsqueeze(0)
    previsti: list[int] = []
    with torch.no_grad():
        for t in range(feat.shape[0] // T):
            att, _ = m.self_attn_layers(x[:, T * t:T * (t + 1), :])
            p, _ = m.output_layer(att)
            previsti.extend(p.squeeze().tolist())
    nome = simboli_large_voca()
    righe, inizio, prec = [], 0.0, previsti[0]
    for i in range(1, len(previsti)):
        if previsti[i] != prec:
            righe.append((inizio, i * fps, nome[prec]))
            inizio, prec = i * fps, previsti[i]
    righe.append((inizio, len(previsti) * fps, nome[prec]))
    return righe
