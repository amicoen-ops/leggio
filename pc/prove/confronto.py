#!/usr/bin/env python
"""Prova comparativa dei modelli di Leggio (spike, codice di prova, non di prodotto).

Uso (dalla cartella pc/):
    .venv/bin/python prove/confronto.py prove/canzoni --fasi sep,accordi,voce,testo
    .venv/bin/python prove/confronto.py prove/canzoni --completo dove_e_quando --sep-scelto roformer_bs

Per ogni canzone salva in prove/risultati/<canzone>/ : stem (WAV), accordi (.lab:
"inizio fine simbolo"), melodia (MIDI + f0 .npy), testo (.json con tempi per parola)
e aggiunge una riga per passo a prove/risultati/tempi.csv.
Per ogni passo che fallisce (es. modello non scaricabile) registra l'errore in
prove/risultati/errori.csv e prosegue con gli altri candidati.
"""
from __future__ import annotations

import argparse
import collections
import collections.abc
import csv
import glob
import json
import os
import shutil
import subprocess
import sys
import time
import traceback
import warnings
from pathlib import Path

import numpy as np

warnings.filterwarnings("ignore")

# --- compatibilita' madmom 0.16.1 con Python >= 3.10 e numpy >= 1.24 -------------
for _n in ("MutableSequence", "Iterable", "Callable", "Mapping", "MutableMapping"):
    if not hasattr(collections, _n):
        setattr(collections, _n, getattr(collections.abc, _n))
for _n, _t in (("float", float), ("int", int), ("bool", bool), ("object", object)):
    if not hasattr(np, _n):
        setattr(np, _n, _t)

PC = Path(__file__).resolve().parent.parent  # .../pc
sys.path.insert(0, str(PC))
MODELLI = PC / "modelli"
RISULTATI = PC / "prove" / "risultati"

# candidati di separazione: tag -> nome modello di audio-separator
# tag -> (modello, sovrapposizione dei blocchi). Con sovrapposizione 4
# la qualita' e' massima ma il tempo su CPU esplode; 2 e' il compromesso da verificare.
# None = valore predefinito del file di configurazione del modello (BS-Roformer: 4, MelBand Kim: 1).
SEPARATORI = {
    "roformer_bs": ("model_bs_roformer_ep_317_sdr_12.9755.ckpt", None),
    "roformer_bs_o2": ("model_bs_roformer_ep_317_sdr_12.9755.ckpt", 2),
    "roformer_mel_o2": ("vocals_mel_band_roformer.ckpt", 2),
    "roformer_mel": ("vocals_mel_band_roformer.ckpt", None),
    "htdemucs": ("htdemucs.yaml", None),
}

DURATA_ESTRATTO = 60.0
INIZIO_ESTRATTO = 60.0


# ------------------------------------------------------------------ utilita'
def registra_tempo(canzone: str, passo: str, candidato: str, secondi: float, audio_s: float, nota: str = ""):
    RISULTATI.mkdir(parents=True, exist_ok=True)
    f = RISULTATI / "tempi.csv"
    nuovo = not f.exists()
    with open(f, "a", newline="") as fh:
        w = csv.writer(fh)
        if nuovo:
            w.writerow(["canzone", "passo", "candidato", "secondi", "audio_s", "x_tempo_reale", "nota"])
        w.writerow([canzone, passo, candidato, f"{secondi:.1f}", f"{audio_s:.1f}", f"{secondi / max(audio_s, 1e-9):.2f}", nota])
    print(f"  [tempo] {canzone} {passo} {candidato}: {secondi:.1f}s ({secondi / max(audio_s, 1e-9):.2f}x)", flush=True)


def registra_errore(canzone: str, passo: str, candidato: str, errore: str):
    RISULTATI.mkdir(parents=True, exist_ok=True)
    f = RISULTATI / "errori.csv"
    nuovo = not f.exists()
    with open(f, "a", newline="") as fh:
        w = csv.writer(fh)
        if nuovo:
            w.writerow(["canzone", "passo", "candidato", "errore"])
        w.writerow([canzone, passo, candidato, errore.replace("\n", " | ")[:600]])
    print(f"  [ERRORE] {canzone} {passo} {candidato}: {errore[:200]}", flush=True)


class Cronometro:
    def __init__(self, canzone, passo, candidato, audio_s, nota=""):
        self.args = (canzone, passo, candidato)
        self.audio_s, self.nota = audio_s, nota

    def __enter__(self):
        self.t0 = time.perf_counter()
        return self

    def __exit__(self, tipo, val, tb):
        dt = time.perf_counter() - self.t0
        if tipo is None:
            registra_tempo(*self.args, dt, self.audio_s, self.nota)
        else:
            registra_errore(*self.args, "".join(traceback.format_exception_only(tipo, val)))
        return True  # non interrompe: si prosegue con gli altri candidati


def prepara_wav(mp3: Path, dest: Path, completo: bool) -> float:
    """Decodifica in WAV 44.1 kHz stereo (estratto 1:00-2:00 oppure intero). Ritorna la durata."""
    dest.parent.mkdir(parents=True, exist_ok=True)
    if not dest.exists():
        cmd = ["ffmpeg", "-v", "error", "-y"]
        if not completo:
            cmd += ["-ss", str(INIZIO_ESTRATTO), "-t", str(DURATA_ESTRATTO)]
        cmd += ["-i", str(mp3), "-ar", "44100", "-ac", "2", str(dest)]
        subprocess.run(cmd, check=True)
    import soundfile as sf

    info = sf.info(str(dest))
    return info.frames / info.samplerate


def scrivi_lab(righe, percorso: Path):
    with open(percorso, "w") as fh:
        for a, b, s in righe:
            fh.write(f"{a:.3f} {b:.3f} {s}\n")


# ------------------------------------------------------------------ separazione
_sep_cache: dict = {}


def separa(wav: Path, outdir: Path, tag: str, canzone: str, audio_s: float):
    if (outdir / f"sep_{tag}_voce.wav").exists():
        return
    from audio_separator.separator import Separator

    with Cronometro(canzone, "separazione", tag, audio_s):
        tmp = outdir / f"_tmp_{tag}"
        shutil.rmtree(tmp, ignore_errors=True)
        tmp.mkdir(parents=True)
        # il caricamento del modello e' escluso dal confronto di velocita' per canzone?
        # No: lo includiamo solo la prima volta (e' un costo una tantum); qui lo teniamo in cache.
        if tag not in _sep_cache:
            t0 = time.perf_counter()
            modello, ovl = SEPARATORI[tag]
            kw = {"mdxc_params": {"segment_size": 256, "override_model_segment_size": False,
                                  "batch_size": 1, "overlap": ovl, "pitch_shift": 0}} if ovl else {}
            s = Separator(output_dir=str(tmp), output_format="WAV", log_level=40,
                          model_file_dir=str(MODELLI / "separatori"), **kw)
            s.load_model(modello)
            registra_tempo(canzone, "separazione_caricamento_modello", tag, time.perf_counter() - t0, 0, "una tantum")
            _sep_cache[tag] = s
        s = _sep_cache[tag]
        s.output_dir = str(tmp)
        if hasattr(s, "model_instance") and s.model_instance is not None:
            s.model_instance.output_dir = str(tmp)
        t0 = time.perf_counter()
        usciti = s.separate(str(wav))
        files = [Path(f) if os.path.isabs(f) else tmp / f for f in usciti]
        import soundfile as sf

        voce, altri = None, []
        for f in files:
            if "(vocals)" in f.name.lower():
                voce = f
            else:
                altri.append(f)
        if voce is None:
            raise RuntimeError(f"nessuno stem Vocals tra {[f.name for f in files]}")
        v, sr = sf.read(str(voce))
        base = None
        for f in altri:
            x, _ = sf.read(str(f))
            n = min(len(x), len(v))
            base = x[:n] if base is None else base[:n] + x[:n]
        sf.write(str(outdir / f"sep_{tag}_voce.wav"), v, sr)
        sf.write(str(outdir / f"sep_{tag}_base.wav"), base, sr)
        shutil.rmtree(tmp, ignore_errors=True)
        # nel tempo registrato dal cronometro e' compreso solo separate()+scrittura


# ------------------------------------------------------------------ battiti
def _dbn_numpy2(proc, act):
    """madmom 0.16.1 con numpy 2: np.asarray(results)[:,1] fallisce (forma irregolare).
    Rifacciamo la scelta dell'HMM migliore a mano; il resto e' identico (correct=True)."""
    import itertools as it

    from madmom.features.downbeats import _process_dbn

    act = np.asarray(act)
    risultati = list(map(_process_dbn, zip(proc.hmms, it.repeat(act))))
    best = int(np.argmax([r[1] for r in risultati]))
    path = risultati[best][0]
    st = proc.hmms[best].transition_model.state_space
    om = proc.hmms[best].observation_model
    nb = st.state_positions[path].astype(int) + 1
    in_battito = (om.pointers[path] >= 1).astype(int)
    idx = np.nonzero(np.diff(in_battito))[0] + 1
    if in_battito[0]:
        idx = np.r_[0, idx]
    if in_battito[-1]:
        idx = np.r_[idx, in_battito.size]
    beats = [int(np.argmax(act[a:b])) // 2 + a for a, b in idx.reshape((-1, 2))]
    beats = np.array(beats, dtype=int)
    return np.vstack((beats / float(proc.fps), nb[beats])).T


def battiti(wav: Path, outdir: Path, canzone: str, audio_s: float, sorgente: str):
    import librosa

    if not (outdir / "beat_madmom.txt").exists():
        with Cronometro(canzone, "ritmo", "madmom_dbn_downbeat", audio_s, sorgente):
            from madmom.features.downbeats import DBNDownBeatTrackingProcessor, RNNDownBeatProcessor

            act = RNNDownBeatProcessor()(str(wav))
            proc = DBNDownBeatTrackingProcessor(beats_per_bar=[3, 4], fps=100)
            ris = _dbn_numpy2(proc, act)  # (tempo, posizione nella battuta)
            np.savetxt(outdir / "beat_madmom.txt", ris, fmt="%.3f")
    if not (outdir / "beat_librosa.txt").exists():
        with Cronometro(canzone, "ritmo", "librosa_beat_track", audio_s, sorgente):
            y, sr = librosa.load(str(wav), sr=22050, mono=True)
            tempo, b = librosa.beat.beat_track(y=y, sr=sr, units="time")
            np.savetxt(outdir / "beat_librosa.txt", b, fmt="%.3f")


# ------------------------------------------------------------------ accordi
def accordi_chordino(wav: Path, lab: Path, canzone: str, audio_s: float, nota: str):
    if lab.exists():
        return
    with Cronometro(canzone, "accordi", "chordino", audio_s, nota):
        from chord_extractor.extractors import Chordino

        cambi = Chordino(roll_on=1).extract(str(wav))
        righe = []
        for i, c in enumerate(cambi):
            fine = cambi[i + 1].timestamp if i + 1 < len(cambi) else audio_s
            righe.append((c.timestamp, fine, c.chord))
        scrivi_lab(righe, lab)


def accordi_madmom(wav: Path, lab: Path, canzone: str, audio_s: float, nota: str):
    if lab.exists():
        return
    with Cronometro(canzone, "accordi", "madmom_cnn_crf", audio_s, nota):
        from madmom.features.chords import CNNChordFeatureProcessor, CRFChordRecognitionProcessor

        feat = CNNChordFeatureProcessor()(str(wav))
        ris = CRFChordRecognitionProcessor()(feat)
        scrivi_lab([(float(a), float(b), str(s)) for a, b, s in ris], lab)


_btc: dict = {}


def accordi_btc(wav: Path, lab: Path, canzone: str, audio_s: float, nota: str, voca: bool = True):
    if lab.exists():
        return
    nome = "btc_large_voca" if voca else "btc_majmin"
    with Cronometro(canzone, "accordi", nome, audio_s, nota):
        import torch

        from leggio.vendor.btc.btc_model import BTC_model
        from leggio.vendor.btc.utils.hparams import HParams
        from leggio.vendor.btc.utils.mir_eval_modules import audio_file_to_features, idx2chord, idx2voca_chord

        if nome not in _btc:
            cfg = HParams.load(str(PC / "leggio/vendor/btc/run_config.yaml"))
            if voca:
                cfg.feature["large_voca"] = True
                cfg.model["num_chords"] = 170
                ck = MODELLI / "btc_model_large_voca.pt"
                idx = idx2voca_chord()
            else:
                ck = MODELLI / "btc_model.pt"
                idx = idx2chord
            m = BTC_model(config=cfg.model)
            c = torch.load(str(ck), map_location="cpu", weights_only=False)
            m.load_state_dict(c["model"])
            m.eval()
            _btc[nome] = (cfg, m, c["mean"], c["std"], idx)
        cfg, m, mean, std, idx = _btc[nome]
        feature, fps, _ = audio_file_to_features(str(wav), cfg)
        feature = (feature.T - mean) / std
        T = cfg.model["timestep"]
        pad = T - (feature.shape[0] % T)
        feature = np.pad(feature, ((0, pad), (0, 0)))
        n = feature.shape[0] // T
        x = torch.tensor(feature, dtype=torch.float32).unsqueeze(0)
        pred = []
        with torch.no_grad():
            for t in range(n):
                att, _ = m.self_attn_layers(x[:, T * t:T * (t + 1), :])
                p, _ = m.output_layer(att)
                pred.extend(p.squeeze().tolist())
        righe, start, prev = [], 0.0, pred[0]
        for i in range(1, len(pred)):
            if pred[i] != prev:
                righe.append((start, i * fps, idx[prev]))
                start, prev = i * fps, pred[i]
        righe.append((start, len(pred) * fps, idx[prev]))
        scrivi_lab(righe, lab)


# ------------------------------------------------------------------ altezza della voce
def f0_a_midi(f0: np.ndarray, hop_s: float, midi_path: Path):
    """Segmentazione semplice f0 -> note (solo per il confronto, non e' la pipeline di prodotto)."""
    import pretty_midi
    from scipy.signal import medfilt

    voiced = f0 > 0
    m = np.zeros_like(f0)
    m[voiced] = 69 + 12 * np.log2(f0[voiced] / 440.0)
    mr = np.round(medfilt(np.where(voiced, m, 0), 5))
    mr[~voiced] = 0
    pm = pretty_midi.PrettyMIDI()
    st = pretty_midi.Instrument(program=65)  # sax contralto, solo per l'ascolto
    i, n = 0, len(mr)
    while i < n:
        if mr[i] == 0:
            i += 1
            continue
        j = i
        while j + 1 < n and mr[j + 1] == mr[i]:
            j += 1
        if (j - i + 1) * hop_s >= 0.08:
            st.notes.append(pretty_midi.Note(velocity=90, pitch=int(mr[i]), start=i * hop_s, end=(j + 1) * hop_s))
        i = j + 1
    pm.instruments.append(st)
    pm.write(str(midi_path))


_rmvpe = {}


def voce_rmvpe(voce: Path, outdir: Path, canzone: str, audio_s: float, nota: str):
    if (outdir / "f0_rmvpe.npy").exists():
        return
    with Cronometro(canzone, "altezza_voce", "rmvpe", audio_s, nota):
        import librosa

        from leggio.vendor.rmvpe import RMVPE

        if "m" not in _rmvpe:
            _rmvpe["m"] = RMVPE(str(MODELLI / "rmvpe.pt"), hop_length=160)
        y, _ = librosa.load(str(voce), sr=16000, mono=True)
        f0 = _rmvpe["m"].infer_from_audio(y, sample_rate=16000, device="cpu", thred=0.03)
        np.save(outdir / "f0_rmvpe.npy", f0)
        f0_a_midi(f0, 0.01, outdir / "melodia_rmvpe.mid")


def voce_crepe(voce: Path, outdir: Path, canzone: str, audio_s: float, nota: str):
    if (outdir / "f0_torchcrepe.npy").exists():
        return
    with Cronometro(canzone, "altezza_voce", "torchcrepe_full", audio_s, nota):
        import librosa
        import torch
        import torchcrepe

        y, _ = librosa.load(str(voce), sr=16000, mono=True)
        x = torch.from_numpy(y).float().unsqueeze(0)
        f0, per = torchcrepe.predict(x, 16000, hop_length=160, fmin=65.0, fmax=1100.0, model="full",
                                     batch_size=512, device="cpu", return_periodicity=True,
                                     decoder=torchcrepe.decode.viterbi)
        per = torchcrepe.filter.median(per, 3)
        per = torchcrepe.threshold.Silence(-60.0)(per, x, 16000, 160)
        f0 = torchcrepe.threshold.At(0.21)(f0, per)  # sotto soglia -> nan
        f0 = f0.squeeze(0).numpy()
        f0 = np.nan_to_num(f0, nan=0.0)
        np.save(outdir / "f0_torchcrepe.npy", f0)
        f0_a_midi(f0, 0.01, outdir / "melodia_torchcrepe.mid")


# ------------------------------------------------------------------ testo
_whisper = {}


def testo_whisper(voce: Path, outdir: Path, canzone: str, audio_s: float, nome: str, nota: str):
    out = outdir / f"testo_{nome}.json"
    if out.exists():
        return
    with Cronometro(canzone, "testo", f"faster-whisper_{nome}_int8", audio_s, nota):
        from faster_whisper import WhisperModel

        if nome not in _whisper:
            t0 = time.perf_counter()
            _whisper[nome] = WhisperModel(nome, device="cpu", compute_type="int8", cpu_threads=4,
                                          download_root=str(MODELLI / "whisper"))
            registra_tempo(canzone, "testo_caricamento_modello", nome, time.perf_counter() - t0, 0, "una tantum")
        segs, info = _whisper[nome].transcribe(str(voce), word_timestamps=True, vad_filter=True, beam_size=5)
        dati = {"lingua": info.language, "prob_lingua": info.language_probability, "segmenti": []}
        for s in segs:
            dati["segmenti"].append({"inizio": s.start, "fine": s.end, "testo": s.text,
                                     "parole": [{"p": w.word, "i": w.start, "f": w.end, "prob": w.probability}
                                                for w in (s.words or [])]})
        out.write_text(json.dumps(dati, ensure_ascii=False, indent=1))


# ------------------------------------------------------------------ principale
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cartella", type=Path)
    ap.add_argument("--fasi", default="sep,ritmo,accordi,voce,testo")
    ap.add_argument("--solo", default=None, help="nome canzone (senza .mp3)")
    ap.add_argument("--completo", default=None, help="canzone da elaborare intera (tempi end-to-end)")
    ap.add_argument("--sep-scelto", default="roformer_bs_o2", help="separatore usato per i passi successivi")
    ap.add_argument("--sep", default="roformer_mel_o2,roformer_bs_o2,htdemucs", help="separatori da provare")
    a = ap.parse_args()
    fasi = set(a.fasi.split(","))
    import torch

    torch.set_num_threads(os.cpu_count() or 4)

    mp3s = sorted(a.cartella.glob("*.mp3"))
    if a.completo:
        mp3s = [m for m in mp3s if m.stem == a.completo]
    elif a.solo:
        mp3s = [m for m in mp3s if m.stem == a.solo]
    for mp3 in mp3s:
        completo = bool(a.completo)
        nome = mp3.stem + ("__completo" if completo else "")
        out = RISULTATI / nome
        out.mkdir(parents=True, exist_ok=True)
        print(f"== {nome}", flush=True)
        orig = out / "originale.wav"
        dur = prepara_wav(mp3, orig, completo)
        sc = a.sep_scelto
        if "sep" in fasi:
            for tag in a.sep.split(","):
                if completo and tag != sc:
                    continue
                separa(orig, out, tag, nome, dur)
        voce = out / f"sep_{sc}_voce.wav"
        base = out / f"sep_{sc}_base.wav"
        if "ritmo" in fasi and base.exists():
            battiti(base, out, nome, dur, f"su base {sc}")
        if "accordi" in fasi:
            # sull'originale (mix completo) e sulla base separata
            accordi_chordino(orig, out / "accordi_chordino_mix.lab", nome, dur, "su mix")
            if base.exists():
                accordi_chordino(base, out / "accordi_chordino_base.lab", nome, dur, f"su base {sc}")
                accordi_madmom(base, out / "accordi_madmom_base.lab", nome, dur, f"su base {sc}")
                accordi_btc(base, out / "accordi_btc_base.lab", nome, dur, f"su base {sc}")
            accordi_madmom(orig, out / "accordi_madmom_mix.lab", nome, dur, "su mix")
            accordi_btc(orig, out / "accordi_btc_mix.lab", nome, dur, "su mix")
        if "voce" in fasi and voce.exists():
            voce_rmvpe(voce, out, nome, dur, f"su voce {sc}")
            voce_crepe(voce, out, nome, dur, f"su voce {sc}")
        if "testo" in fasi and voce.exists():
            testo_whisper(voce, out, nome, dur, "large-v3-turbo", f"su voce {sc}")
            testo_whisper(voce, out, nome, dur, "small", f"su voce {sc}")


if __name__ == "__main__":
    main()
