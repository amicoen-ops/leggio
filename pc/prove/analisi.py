#!/usr/bin/env python
"""Misure oggettive per il confronto dei modelli (non sostituiscono l'ascolto).

Uso (dalla cartella pc/):  .venv/bin/python prove/analisi.py [sep|accordi|voce|tutto]
Scrive i risultati in prove/risultati/analisi_*.csv e li stampa.
"""
from __future__ import annotations

import csv
import itertools
import sys
import warnings
from pathlib import Path

import numpy as np

warnings.filterwarnings("ignore")
PC = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PC))
sys.path.insert(0, str(Path(__file__).resolve().parent))
RIS = PC / "prove" / "risultati"

import confronto  # noqa: E402,F401  (applica anche le correzioni per madmom)

PAVIMENTO_DB = -60.0
SEPS = ["roformer_bs", "roformer_bs_o2", "roformer_mel_o2", "htdemucs"]


def canzoni():
    return sorted(d for d in RIS.iterdir() if d.is_dir() and not d.name.startswith("_") and not d.name.endswith("__completo"))


def scrivi(nome, righe, intest):
    with open(RIS / nome, "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(intest)
        w.writerows(righe)
    print(f"\n# {nome}")
    print(" | ".join(intest))
    for r in righe:
        print(" | ".join(str(x) for x in r))


# ------------------------------------------------------------------ separazione
def rms_frames(x, hop=2048, win=4096):
    import librosa

    if x.ndim > 1:
        x = x.mean(axis=1)
    return librosa.feature.rms(y=x, frame_length=win, hop_length=hop)[0]


def analisi_sep():
    import librosa
    import soundfile as sf

    righe = []
    for d in canzoni():
        voci, basi = {}, {}
        for t in SEPS:
            if (d / f"sep_{t}_voce.wav").exists():
                voci[t], sr = sf.read(str(d / f"sep_{t}_voce.wav"))
                basi[t], _ = sf.read(str(d / f"sep_{t}_base.wav"))
        if len(voci) < 2:
            continue
        orig, _ = sf.read(str(d / "originale.wav"))
        n = min(len(orig), *[len(v) for v in voci.values()])
        rv = {t: rms_frames(v[:n]) for t, v in voci.items()}
        ro = rms_frames(orig[:n])
        m = min(len(r) for r in rv.values())
        # "passaggi senza voce": i fotogrammi in cui TUTTI i modelli danno una voce debole
        # (< -25 dB rispetto al mix); "passaggi cantati": tutti i modelli concordano che c'e' voce (> -12 dB).
        # I livelli sono limitati in basso a PAVIMENTO_DB: sotto quel valore la traccia e' silenzio digitale
        # e la differenza tra modelli non e' significativa (prima il pavimento era 1e-9, cioe' -180 dB, e
        # la media "-88 dB" misurava soprattutto il silenzio).
        rel = np.stack([np.maximum(20 * np.log10((r[:m] + 1e-9) / (ro[:m] + 1e-9)), PAVIMENTO_DB) for r in rv.values()])
        senza = (rel.max(0) < -25) & (ro[:m] > 1e-3)
        cantato = rel.min(0) > -12
        for t in voci:
            v, b = voci[t][:n], basi[t][:n]
            # 1) fuga di strumenti nella voce: energia della voce, in dB rispetto al mix, nei passaggi senza voce
            fuga = float(np.mean(rel[list(voci).index(t)][senza])) if senza.any() else float("nan")
            # 2) residuo di voce nella base: energia della base nei passaggi cantati vs nei passaggi senza voce non e'
            #    confrontabile; usiamo l'energia di (base) proiettata sulla voce di riferimento in banda 200-4000 Hz:
            #    correlazione fra inviluppi spettrali (log-mel) di base e della voce di un ALTRO modello
            Sb = librosa.feature.melspectrogram(y=b.mean(1), sr=sr, n_fft=4096, hop_length=2048, n_mels=64, fmin=200, fmax=4000)
            altri = [u for u in voci if u != t]
            Sv = np.mean([librosa.feature.melspectrogram(y=voci[u][:n].mean(1), sr=sr, n_fft=4096, hop_length=2048, n_mels=64, fmin=200, fmax=4000) for u in altri], axis=0)
            mm = min(Sb.shape[1], Sv.shape[1], m)
            lb, lv = np.log(Sb[:, :mm] + 1e-8), np.log(Sv[:, :mm] + 1e-8)
            cs = cantato[:mm]
            corr = float(np.mean([np.corrcoef(lb[:, i], lv[:, i])[0, 1] for i in np.where(cs)[0]])) if cs.any() else float("nan")
            # 3) coerenza: voce + base ~ originale (SNR in dB)
            ric = v + b
            snr = 10 * np.log10(np.sum(orig[:n] ** 2) / (np.sum((orig[:n] - ric) ** 2) + 1e-12))
            i_t = list(voci).index(t)
            fuga_med = float(np.median(rel[i_t][senza])) if senza.any() else float("nan")
            al_pavimento = float(np.mean(rel[i_t][senza] <= PAVIMENTO_DB + 0.01)) * 100 if senza.any() else float("nan")
            # 4) PERDITA DI VOCE (recupero): nei passaggi cantati, energia della voce in banda 200-4000 Hz del modello
            #    rispetto al massimo tra i modelli (0 dB = non perde niente rispetto al migliore; negativo = perde voce)
            band = lambda x: librosa.feature.melspectrogram(y=x.mean(1), sr=sr, n_fft=4096, hop_length=2048, n_mels=64, fmin=200, fmax=4000).sum(0)
            ev = {u: band(voci[u][:n]) for u in voci}
            mm2 = min(min(len(e) for e in ev.values()), m)
            mx = np.max([ev[u][:mm2] for u in ev], axis=0)
            cs2 = cantato[:mm2]
            recupero = float(np.mean(10 * np.log10((ev[t][:mm2][cs2] + 1e-12) / (mx[cs2] + 1e-12)))) if cs2.any() else float("nan")
            # 5) VOCE RESIDUA NELLA BASE: nei passaggi cantati, quota dell'energia in banda 200-4000 Hz che sta nella base
            #    invece che nella voce, in dB (piu' basso = meno voce lasciata nella base; dipende anche dagli strumenti,
            #    quindi si confronta solo tra modelli sulla stessa canzone)
            eb = band(b)
            resid = float(np.mean(10 * np.log10((eb[:mm2][cs2] + 1e-12) / (eb[:mm2][cs2] + ev[t][:mm2][cs2] + 1e-12)))) if cs2.any() else float("nan")
            righe.append([d.name, t, f"{fuga:.1f}", f"{fuga_med:.1f}", f"{al_pavimento:.0f}%", f"{corr:.3f}", f"{snr:.1f}",
                          f"{recupero:.1f}", f"{resid:.1f}", int(senza.sum()), int(cantato.sum())])
    scrivi("analisi_separazione.csv", righe,
           ["canzone", "modello", "fuga_media_dB(piu_basso=meglio)", "fuga_mediana_dB", "fotogr_al_pavimento", "somiglianza_base_con_voce(piu_basso=meglio)", "voce+base_vs_mix_SNR_dB", "recupero_voce_dB(0=meglio)", "voce_residua_in_base_dB(piu_basso=meglio)", "n_fotogr_senza_voce", "n_fotogr_cantati"])
    # media per modello
    med = {}
    for r in righe:
        med.setdefault(r[1], []).append([float(r[2]), float(r[3]), float(r[5]), float(r[6]), float(r[7]), float(r[8])])
    ris = [[t, len(v), *[f"{x:.2f}" for x in np.nanmean(np.array(v), axis=0)]] for t, v in med.items()]
    scrivi("analisi_separazione_medie.csv", ris, ["modello", "n_canzoni", "fuga_media_dB", "fuga_mediana_dB", "somiglianza_base_voce", "SNR_ricostruzione_dB", "recupero_voce_dB", "voce_residua_in_base_dB"])


def accordo_base(sym: str):
    """Normalizza etichette (Chordino, madmom, BTC) in (radice 0-11, qualita' 'maj'/'min'/'altro') o None per N."""
    if sym in ("N", "X", "", "None"):
        return None
    note = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}
    s = sym.split("/")[0]
    if ":" in s:
        rad, q = s.split(":", 1)
    else:
        rad, q = s, "maj"
        # Chordino: 'Cm', 'C7', 'Cmaj7', 'Cdim' ...
        if len(rad) > 1 and rad[1] in "#b":
            rad, q = s[:2], s[2:] or "maj"
        else:
            rad, q = s[:1], s[1:] or "maj"
    r = note[rad[0]] + (1 if "#" in rad[1:] else -1 if "b" in rad[1:] else 0)
    ql = q.lower()
    if ql.startswith("min") or (ql.startswith("m") and not ql.startswith("maj")):
        quale = "min"
    elif ql.startswith("dim") or ql.startswith("hdim"):
        quale = "dim"
    elif ql.startswith("aug"):
        quale = "aug"
    else:
        quale = "maj"
    return r % 12, quale


def leggi_lab(p: Path):
    out = []
    for l in p.read_text().splitlines():
        a, b, s = l.split(maxsplit=2)
        out.append((float(a), float(b), s.strip()))
    return out


def frame_labels(lab, fps=10, durata=60.0):
    n = int(durata * fps)
    ris = [None] * n
    for a, b, s in lab:
        k = accordo_base(s)
        for i in range(int(a * fps), min(int(b * fps), n)):
            ris[i] = k
    return ris


def stima_tonalita(wav: Path):
    import librosa

    y, sr = librosa.load(str(wav), sr=22050, mono=True)
    ch = librosa.feature.chroma_cqt(y=y, sr=sr).mean(1)
    maj = np.array([6.35, 2.23, 3.48, 2.33, 4.38, 4.09, 2.52, 5.19, 2.39, 3.66, 2.29, 2.88])
    mnr = np.array([6.33, 2.68, 3.52, 5.38, 2.60, 3.53, 2.54, 4.75, 3.98, 2.69, 3.34, 3.17])
    best = (-2, None)
    for k in range(12):
        for nome, prof in (("maj", maj), ("min", mnr)):
            c = np.corrcoef(ch, np.roll(prof, k))[0, 1]
            if c > best[0]:
                best = (c, (k, nome))
    return best[1]


def diatonici(tonica, modo):
    sc = [0, 2, 4, 5, 7, 9, 11] if modo == "maj" else [0, 2, 3, 5, 7, 8, 10]
    qual = ["maj", "min", "min", "maj", "maj", "min", "dim"] if modo == "maj" else ["min", "dim", "maj", "min", "min", "maj", "maj"]
    ins = {((tonica + s) % 12, q) for s, q in zip(sc, qual)}
    # in tonalita' minore si accettano anche V maggiore (armonica) e in maggiore/minore la relativa:
    if modo == "min":
        ins.add(((tonica + 7) % 12, "maj"))
    return ins


NOMI = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]


def analisi_accordi():
    righe, righe2, righe3 = [], [], []
    for d in canzoni():
        base = d / "sep_roformer_mel_o2_base.wav"
        k, modo = stima_tonalita(base)
        ins = diatonici(k, modo)
        labs = {}
        for nome in ("chordino_mix", "chordino_base", "madmom_mix", "madmom_base", "btc_mix", "btc_base"):
            p = d / f"accordi_{nome}.lab"
            if p.exists():
                labs[nome] = leggi_lab(p)
        fl = {n: frame_labels(l) for n, l in labs.items()}
        for n, l in labs.items():
            f = fl[n]
            tot = [x for x in f if x is not None]
            dia = sum(1 for x in tot if x in ins or (x[1] in ("maj", "min") and (x[0], x[1]) in ins))
            # accordi 'altro' (dim, aug) li contiamo non diatonici a meno che coincidano
            cambi = sum(1 for i in range(1, len(f)) if f[i] != f[i - 1])
            distinti = len({x for x in tot})
            righe.append([d.name, f"{NOMI[k]} {modo}", n, f"{100 * dia / max(len(tot), 1):.0f}%", len(l), cambi, distinti,
                          f"{100 * len(tot) / len(f):.0f}%"])
        for a, b in itertools.combinations(sorted(fl), 2):
            fa, fb = fl[a], fl[b]
            acc = [(x is not None and y is not None and x[0] == y[0] and (x[1] == y[1])) for x, y in zip(fa, fb)]
            rad = [(x is not None and y is not None and x[0] == y[0]) for x, y in zip(fa, fb)]
            righe2.append([d.name, a, b, f"{100 * np.mean(acc):.0f}%", f"{100 * np.mean(rad):.0f}%"])
    scrivi("analisi_accordi.csv", righe,
           ["canzone", "tonalita_stimata", "candidato", "accordi_diatonici", "n_segmenti", "cambi_in_60s", "accordi_distinti", "copertura_non_N"])
    scrivi("analisi_accordi_accordo.csv", righe2, ["canzone", "A", "B", "accordo_uguale(radice+maj/min)", "radice_uguale"])


# ------------------------------------------------------------------ altezza voce
def analisi_voce():
    righe = []
    for d in canzoni():
        pr, pc = d / "f0_rmvpe.npy", d / "f0_torchcrepe.npy"
        if not (pr.exists() and pc.exists()):
            continue
        fr, fc = np.load(pr), np.load(pc)
        n = min(len(fr), len(fc))
        fr, fc = fr[:n], fc[:n]

        def midi(f):
            m = np.full_like(f, np.nan)
            m[f > 0] = 69 + 12 * np.log2(f[f > 0] / 440)
            return m

        mr, mc = midi(fr), midi(fc)
        for nome, m in (("rmvpe", mr), ("torchcrepe_full", mc)):
            v = ~np.isnan(m)
            salti = 0
            coppie = 0
            for i in range(1, n):
                if v[i] and v[i - 1]:
                    coppie += 1
                    if abs(m[i] - m[i - 1]) >= 10:  # salto di circa un'ottava in 10 ms: quasi certamente un errore
                        salti += 1
            # instabilita': deviazione media del fotogramma da mediana su 5 fotogrammi (in centesimi)
            dev = []
            for i in range(2, n - 2):
                w = m[i - 2:i + 3]
                if not np.isnan(w).any():
                    dev.append(abs(m[i] - np.median(w)) * 100)
            righe.append([d.name, nome, f"{100 * v.mean():.0f}%", f"{1000 * salti / max(coppie, 1):.1f}", f"{np.mean(dev):.0f}" if dev else "-",
                          f"{np.nanmedian(m):.1f}", f"{np.nanpercentile(m, 5):.1f}-{np.nanpercentile(m, 95):.1f}"])
        both = ~np.isnan(mr) & ~np.isnan(mc)
        diff = np.abs(mr[both] - mc[both])
        stesso = float(np.mean(diff < 0.5)) if both.any() else float("nan")
        ottava = float(np.mean(np.abs(diff - 12) < 0.7)) if both.any() else float("nan")
        righe.append([d.name, "ACCORDO rmvpe/crepe", f"{100 * both.mean():.0f}% (entrambi voce)", "-", "-",
                      f"entro 50 cent: {100 * stesso:.0f}%", f"a un'ottava: {100 * ottava:.1f}%"])
    scrivi("analisi_voce.csv", righe, ["canzone", "candidato", "fotogrammi_con_voce", "salti_ottava_ogni_1000", "instabilita_cent", "mediana_midi", "estensione_5-95%"])


if __name__ == "__main__":
    cosa = sys.argv[1] if len(sys.argv) > 1 else "tutto"
    if cosa in ("sep", "tutto"):
        analisi_sep()
    if cosa in ("accordi", "tutto"):
        analisi_accordi()
    if cosa in ("voce", "tutto"):
        analisi_voce()
