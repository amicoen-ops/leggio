"""Prepara i campioni della band (app/ascolta/suoni/) da raccolte CC0 di sfzinstruments.

Si lancia a mano, solo per rifarli: `python scripts/prepara-suoni.py <cartella-di-lavoro>`
(servono numpy, scipy, soundfile e ffmpeg). I file pronti stanno nel repository.
Ogni suono: mono, tagliato all'attacco, volume uniforme, sfumato in coda, Ogg Vorbis.
"""
import io
import json
import subprocess
import sys
import threading
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
import soundfile as sf
from scipy.signal import resample_poly

SR = 44100
BASE = "https://raw.githubusercontent.com/sfzinstruments/"
DRUMS = BASE + "virtuosity_drums/HEAD/Samples/"
BASS = BASE + "karoryfer.growlybass/HEAD/sustain/"
GUITAR = BASE + "karoryfer.black-and-green-guitars/HEAD/Samples/green/ord/"
USCITA = Path(__file__).resolve().parents[1] / "app/ascolta/suoni"
NOTE = {"c": 0, "db": 1, "d": 2, "eb": 3, "e": 4, "f": 5, "gb": 6, "g": 7, "ab": 8, "a": 9, "bb": 10, "b": 11}


def batteria(cartella, nome, pesi):
    return [(DRUMS + f"{m}/{cartella}/{m}_{nome}.flac", p) for m, p in pesi.items()]


CASSA = {"kickmic": 1.0, "mid": 0.35, "oh": 0.25}
PELLI = {"mid": 1.0, "oh": 0.7}
PIATTI = {"oh": 1.0, "mid": 0.3}
perc = lambda c, n: [(DRUMS + f"perc/close/{c}/{n}_Close.wav", 1.0)]

# nome: (sorgenti da sommare, secondi, soglia d'attacco)
SUONI = {}
for i in (1, 2):
    SUONI[f"cassa{i}"] = (batteria("kick", f"kick_snon_vl4_rr{i}", CASSA), 0.6, 0.05)
    SUONI[f"chiuso{i}"] = (batteria("hh", f"hh_closed_vl3_rr{i}", PIATTI), 0.35, 0.05)
    SUONI[f"ride{i}"] = (batteria("ride", f"ride_ride_vl2_rr{i}", PIATTI), 1.8, 0.05)
    SUONI[f"shaker{i}"] = (perc("shaker", f"LShaker_Shake1{'DU'[i - 1]}_rr2"), 0.3, 0.3)
    SUONI[f"tamburello{i}"] = (perc("tambourine", f"Tamb1_Shake_rr{i}"), 0.4, 0.3)
SUONI |= {
    "rullante1": (batteria("snare", "snare_center_vl28", PELLI), 0.7, 0.05),
    "rullante2": (batteria("snare", "snare_center_vl31", PELLI), 0.7, 0.05),
    "leggero": (batteria("snare", "snare_center_vl10", PELLI), 0.4, 0.05),
    "bordo": (batteria("snare", "snare_crossstick_vl12", PELLI), 0.4, 0.05),
    "aperto": (batteria("hh", "hh_open_vl3_rr1", PIATTI), 1.2, 0.05),
    "pedale": (batteria("hh", "hh_pedal_vl3_rr1", PIATTI), 0.3, 0.05),
    "crash": (batteria("crash", "crash_crash_vl3_rr1", PIATTI), 2.8, 0.05),
    "tomalto": (batteria("htom", "htom_center_vl13", PELLI), 0.9, 0.05),
    "tombasso": (batteria("ltom", "ltom_center_vl13", PELLI), 1.0, 0.05),
    "conga": (perc("conga", "Conga_22_HitN_101_127_rr1"), 0.7, 0.05),
    "congamuta": (perc("conga", "Conga_17_HitHM1_71_127_rr1"), 0.4, 0.05),
}
# i nomi delle note di queste raccolte sono un'ottava sopra: e2 del basso è il Mi grave (MIDI 28)
for n in ("e2", "gb2", "a2", "c3", "eb3", "gb3", "a3"):
    SUONI[f"basso{12 * int(n[-1]) + NOTE[n[:-1]]}"] = ([(BASS + f"{n}_f_rr1.wav", 1.0)], 2.6, 0.03)
for n in ("e3", "g3", "bb3", "db4", "e4", "g4", "bb4", "db5", "e5", "g5", "bb5"):
    SUONI[f"chitarra{12 * int(n[-1]) + NOTE[n[:-1]]}"] = ([(GUITAR + f"twang_{n}_mf_rr1.wav", 1.0)], 2.6, 0.03)


def scarica(url, dove):
    f = dove / url.split(".com/")[1].replace("/", "_").replace("%20", "_")
    if not f.exists():
        with urllib.request.urlopen(url, timeout=60) as r:
            provvisorio = f.with_name(f"{f.name}.{threading.get_ident()}")
            provvisorio.write_bytes(r.read())
            provvisorio.replace(f)  # più suoni possono volere lo stesso file insieme
    x, sr = sf.read(io.BytesIO(f.read_bytes()), always_2d=True)
    x = x.mean(axis=1)
    return x if sr == SR else resample_poly(x, SR, sr)


def pronto(pezzi, secondi, soglia):
    n = min(len(x) for x, _ in pezzi)
    x = sum(p * y[:n] for y, p in pezzi)
    x = x - x.mean()
    picco = np.abs(x).max()
    inizio = max(0, int(np.argmax(np.abs(x) > soglia * picco)) - 44)
    x = x[inizio:inizio + int(secondi * SR)] / picco * 0.89
    x[:44] *= np.linspace(0, 1, 44)
    coda = min(len(x), int(min(0.4, secondi / 2) * SR))
    x[-coda:] *= np.linspace(1, 0, coda) ** 2
    return x


def main():
    lavoro = Path(sys.argv[1])
    lavoro.mkdir(parents=True, exist_ok=True)
    USCITA.mkdir(parents=True, exist_ok=True)

    def uno(voce):
        nome, (fonti, secondi, soglia) = voce
        x = pronto([(scarica(u, lavoro), p) for u, p in fonti], secondi, soglia)
        wav = lavoro / f"{nome}.pronto.wav"
        sf.write(wav, x, SR, subtype="PCM_16")
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", wav, "-map_metadata", "-1", "-fflags", "+bitexact", "-flags:a", "+bitexact",
                        "-c:a", "libvorbis", "-q:a", "3", USCITA / f"{nome}.ogg"], check=True)
        return nome

    with ThreadPoolExecutor(8) as p:
        nomi = sorted(p.map(uno, SUONI.items()))
    (USCITA / "elenco.json").write_text(json.dumps(nomi) + "\n")


if __name__ == "__main__":
    main()
