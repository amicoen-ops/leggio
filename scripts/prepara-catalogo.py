"""Prepara il catalogo «Suoni e loop» (cartella catalogo/, scaricata dall'app a richiesta).

`python scripts/prepara-catalogo.py <cartella-di-lavoro>`. Solo materiale CC0:
- loop di Sonic Pi (campioni di Freesound in CC0; esclusi i loop «amen», di origine dubbia);
- loop di percussioni e batteria suonati qui, dai colpi di Virtuosity Drums;
- strumenti alternativi per basso e accompagnamento.
Uno strumento è un file solo: gli Ogg uno dopo l'altro, con l'indice in elenco.json.
"""
import hashlib
import importlib.util
import json
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
import soundfile as sf

s = importlib.util.spec_from_file_location("suoni", Path(__file__).with_name("prepara-suoni.py"))
S = importlib.util.module_from_spec(s)
s.loader.exec_module(S)
SR, NOTE = S.SR, S.NOTE
USCITA = Path(__file__).resolve().parents[1] / "catalogo"
LAVORO = Path(sys.argv[1])
SONIC = "https://raw.githubusercontent.com/sonic-pi-net/sonic-pi/HEAD/etc/samples/loop_"
VIRT = "Virtuosity Drums (CC0)"

SONIC_PI = [  # file, nome, descrizione, battiti
    ("breakbeat", "Breakbeat", "batteria spezzata, veloce", 4),
    ("compus", "Compus", "batteria elettronica", 16),
    ("garzul", "Garzul", "ritmo elettronico con basso", 16),
    ("mika", "Mika", "ritmo elettronico", 16),
    ("industrial", "Industrial", "ritmo duro e metallico", 2),
    ("safari", "Safari", "percussioni", 16),
    ("tabla", "Tabla", "percussioni indiane", 16),
    ("electric", "Electric", "ritmo elettrico", 4),
    ("weirdo", "Weirdo", "ritmo strano", 8),
]

p = lambda c, n: ([(S.DRUMS + f"perc/close/{c}/{n}_Close.wav", 1.0)], 0.6, 0.05)
b = S.batteria
COLPI = {
    "C": p("conga", "Conga_22_HitN_101_127_rr2"), "m": p("conga", "Conga_17_HitHM1_71_127_rr2"), "T": p("tumba", "Tumba_24_HitN_101_127_rr1"),
    "H": p("bongoh", "BongoH_Hit1_v3_rr1"), "h": p("bongoh", "BongoH_Hit1_v1_rr2"), "L": p("bongol", "BongoL_Hit1_v3_rr1"),
    "D": (p("shaker", "LShaker_Shake1D_rr3")[0], 0.3, 0.3), "U": (p("shaker", "LShaker_Shake1U_rr3")[0], 0.3, 0.3),
    "J": (p("tambourine", "Tamb1_Shake_rr3")[0], 0.4, 0.3), "K": p("claves", "Claves1_Hit_v2_rr1"),
    "B": (p("cabasa", "Cabasa1_Rub_v2_rr1")[0], 0.3, 0.3), "b": (p("cabasa", "Cabasa1_Rub_v1_rr2")[0], 0.3, 0.3),
    "A": p("agogo", "Agogo_High_v2_rr1"), "a": p("agogo", "Agogo_Low_v2_rr1"), "W": p("cowbell", "Cowbell1_Normal_v2_rr1"),
    "G": (p("guiro", "Guiro_Med_rr1")[0], 0.5, 0.2), "g": (p("guiro", "Guiro_Fast_rr1")[0], 0.25, 0.2),
    "1": S.SUONI["cassa1"], "2": S.SUONI["rullante1"], "3": S.SUONI["leggero"], "4": S.SUONI["chiuso1"], "5": S.SUONI["aperto"],
    "6": S.SUONI["bordo"], "7": S.SUONI["ride1"], "8": S.SUONI["tomalto"], "9": S.SUONI["tombasso"],
}
FORZA = {"m": .5, "h": .35, "U": .6, "b": .5, "4": .3, "5": .3, "7": .3, "3": .4, "1": .9, "2": .75, "W": .5, "A": .6, "a": .6}
# righe da 16 o 32 passi (sedicesimi), o da 12/24 se terzinato
SUONATI = [
    ("conga", "Conga tumbao", "conga e tumba, latino", 100, 4, ["m.m.C.m.m.m.TTm.", ]),
    ("bongo", "Bongo martillo", "bongo, latino leggero", 110, 4, ["HhhhLhhhHhhhLhhh".replace("h", "h")]),
    ("shaker", "Shaker", "shaker in sedicesimi", 100, 4, ["DUDUDUDUDUDUDUDU"]),
    ("tamburello", "Tamburello", "tamburello sul 2 e sul 4", 110, 4, ["....J.......J...", "D.U.D.U.D.U.D.U."]),
    ("clave", "Clave son", "clave 3-2 con cabasa", 100, 4, ["K..K..K...K.K...K..K..K...K.K..."[:32], "BbBbBbBbBbBbBbBb" * 2]),
    ("agogo", "Agogô samba", "agogô e shaker, brasiliano", 100, 4, ["A.A.aa.A.A.aa.a.", "DUDUDUDUDUDUDUDU"]),
    ("cumbia", "Güiro cumbia", "güiro, campanaccio e conga", 95, 4, ["G...g.g.G...g.g.", "W...W...W...W...", "..C...CC..C...CC"]),
    ("hiphop", "Hip hop lento", "batteria acustica, 86 bpm", 86, 4, ["1.....1.1.......", "....2..3....2..3", "4.4.4.4.4.4.4.4."]),
    ("mezzotempo", "Mezzo tempo", "batteria larga, rock lento", 76, 4, ["1..1......1.....", "........2.......", "4.4.4.4.4.4.4.5."]),
    ("treno", "Treno country", "rullante che corre", 112, 4, ["1...1...1...1...", "3323332333233323"]),
    ("tribale", "Tom tribali", "tom e cassa", 100, 4, ["1..1..1.1..1..1.", "8.9.98.98.9.9889"]),
    ("terzinato", "Shuffle ride", "piatto terzinato, blues", 100, 3, ["7..7.77..7.7", "1.....1.....", "...2.....2.."]),
]

STRUMENTI = [  # id, parte, nome, descrizione, licenza, {midi: sorgente}, secondi
    ("contrabbasso", "basso", "Contrabbasso", "pizzicato, per jazz e ballate", "Meatbass, Karoryfer (CC0)",
     {12 * (int(n[-1]) + 1) + NOTE[n[:-1]]: S.BASE + f"karoryfer.meatbass/HEAD/Samples/pizz/{n}_vl3_rr1.wav" for n in ("c1", "eb1", "gb1", "a1", "c2", "eb2", "gb2", "a2")}, 2.0),
    ("chitarra-scura", "chitarra", "Chitarra scura", "Höfner semiacustica, jazz", "Black And Green Guitars, Karoryfer (CC0)",
     {12 * int(n[-1]) + NOTE[n[:-1]]: S.BASE + f"karoryfer.black-and-green-guitars/HEAD/Samples/black/ord/twang_{n}_mf_rr1.wav" for n in ("e3", "g3", "bb3", "db4", "e4", "g4", "bb4", "db5", "e5", "g5", "bb5")}, 2.6),
    ("chitarra-stoppata", "chitarra", "Chitarra stoppata", "note corte, funk e reggae", "Black And Green Guitars, Karoryfer (CC0)",
     {12 * int(n[-1]) + NOTE[n[:-1]]: S.BASE + f"karoryfer.black-and-green-guitars/HEAD/Samples/green/stac/staccato_{n}_rr1.wav" for n in ("e3", "g3", "bb3", "db4", "e4", "g4", "bb4", "db5", "e5", "g5", "bb5")}, 0.6),
    ("pianoforte", "chitarra", "Pianoforte", "pianoforte verticale al posto della chitarra", "VSCO 2 Community Edition (CC0)",
     {12 * (int(n[-1]) + 1) + NOTE[n[:-1].lower()]: "https://raw.githubusercontent.com/sgossner/VSCO-2-CE/HEAD/Keys/Upright%20Nr1/UR1_" + f"{n}_mf_RR2.wav" for n in ("C2", "G2", "C3", "G3", "C4", "G4", "C5")}, 2.6),
]


def ogg(x, dove, q=3):
    wav = LAVORO / (dove.stem + ".cat.wav")
    sf.write(wav, x, SR, subtype="PCM_16")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", wav, "-map_metadata", "-1", "-fflags", "+bitexact", "-flags:a", "+bitexact",
                    "-c:a", "libvorbis", "-q:a", str(q), dove], check=True)


def pareggia(x):  # stesso volume medio per tutti, senza distorcere
    x = x * 0.13 / np.sqrt((x ** 2).mean())
    return np.tanh(x / 0.95) * 0.95


def voce(f, **altro):
    d = f.read_bytes()
    return {**altro, "file": str(f.relative_to(USCITA)), "byte": len(d), "sha256": hashlib.sha256(d).hexdigest()}


def loop_sonic(v):
    f, nome, descrizione, battiti = v
    g = LAVORO / f"sonic_{f}.flac"
    if not g.exists():
        import urllib.request
        with urllib.request.urlopen(SONIC + f + ".flac", timeout=60) as r:
            g.write_bytes(r.read())
    x, sr = sf.read(g, always_2d=True)
    assert sr == SR
    if len(x) < 2 * SR:  # corti: ripetuti, così si capiscono in anteprima
        x, battiti = np.concatenate([x] * 4), battiti * 4
    bpm = battiti * 60 * SR / len(x)
    ogg(pareggia(x), USCITA / f"loop/{f}.ogg")
    return voce(USCITA / f"loop/{f}.ogg", id=f"sp-{f}", tipo="loop", nome=nome, descrizione=descrizione, bpm=round(bpm, 2), battiti=battiti, fonte="Sonic Pi / Freesound (CC0)")


def loop_suonato(v):
    f, nome, descrizione, bpm, per_battito, righe = v
    passi = max(map(len, righe))
    assert all(passi % len(r) == 0 for r in righe), nome
    battiti = passi // per_battito
    n = round(battiti * 60 / bpm * SR)
    x = np.zeros(n)
    caso = np.random.default_rng(7)
    for r in righe:
        for i, c in enumerate(r * (passi // len(r))):
            if c == ".":
                continue
            y = S.pronto([(S.scarica(u, LAVORO), q) for u, q in COLPI[c][0]], *COLPI[c][1:])
            forte = FORZA.get(c, .8) * (1 if i % per_battito == 0 else .85) * caso.uniform(.92, 1.0)
            # la coda rientra dall'inizio: il loop si chiude senza stacchi
            np.add.at(x, (round(i * n / passi) + np.arange(len(y))) % n, y * forte)
    while n * (1) < 2.0 * SR:
        x, battiti, n = np.concatenate([x, x]), battiti * 2, n * 2
    x = np.concatenate([x, x])
    ogg(pareggia(x), USCITA / f"loop/{f}.ogg")
    return voce(USCITA / f"loop/{f}.ogg", id=f"lg-{f}", tipo="loop", nome=nome, descrizione=descrizione, bpm=bpm, battiti=battiti * 2, fonte=VIRT)


def strumento(v):
    id_, parte, nome, descrizione, fonte, note, secondi = v
    dati, pezzi, suoni = b"", [], {}
    for midi, url in sorted(note.items()):
        x = S.pronto([(S.scarica(url, LAVORO), 1.0)], secondi, 0.03)
        suoni[midi] = x
        f = LAVORO / f"{id_}{midi}.ogg"
        ogg(x, f)
        d = f.read_bytes()
        pezzi.append([midi, len(dati), len(d)])
        dati += d
    f = USCITA / f"strumenti/{id_}.bin"
    f.write_bytes(dati)
    # anteprima: Do, Lam, Fa, Sol
    prova = np.zeros(int(4.2 * SR))
    for k, acc in enumerate([(36, 48, 55, 60, 64), (33, 45, 52, 57, 60), (41, 53, 57, 60, 65), (31, 43, 50, 55, 59)]):
        for j, m in enumerate([acc[0], acc[0] + 7, acc[0] + 12] if parte == "basso" else acc[1:]):
            c = min(suoni, key=lambda q: abs(q - m))
            y = np.interp(np.arange(0, len(suoni[c]) - 1, 2 ** ((m - c) / 12)), np.arange(len(suoni[c])), suoni[c])
            i = int((k + (j * .33 if parte == "basso" else j * .015)) * SR)
            y = y[:len(prova) - i]
            prova[i:i + len(y)] += .4 * y
    ogg(pareggia(prova), USCITA / f"strumenti/{id_}.ogg", 2)
    return voce(f, id=id_, tipo="strumento", parte=parte, nome=nome, descrizione=descrizione, fonte=fonte, pezzi=pezzi, anteprima=f"strumenti/{id_}.ogg")


def main():
    for d in ("loop", "strumenti"):
        (USCITA / d).mkdir(parents=True, exist_ok=True)
    LAVORO.mkdir(parents=True, exist_ok=True)
    with ThreadPoolExecutor(6) as e:
        a, c, d = e.map(strumento, STRUMENTI), e.map(loop_suonato, SUONATI), e.map(loop_sonic, SONIC_PI)
        voci = [*c, *d, *a]
    (USCITA / "elenco.json").write_text(json.dumps({"versione": 1, "voci": voci}, ensure_ascii=False, indent=1) + "\n")


main()
