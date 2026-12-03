"""Riga di comando: python -m leggio elabora <file> --out <cartella>."""
import argparse
import sys
import time
from pathlib import Path

from .audio import ErroreAudio


def _minuti(s: float) -> str:
    return f"{int(s // 60)}:{int(s % 60):02d}"


def _fonte(song, cartella: Path) -> str:
    if song.fonte_testo == "lrclib":
        sincronizzato = (cartella / "testo.lrc").exists()
        return f"LRCLIB ({'sincronizzato' if sincronizzato else 'non sincronizzato'})"
    return {"incollato": "incollato"}.get(song.fonte_testo, "dalla voce")


def _elabora(args) -> int:
    from .pipeline import Opzioni, elabora

    try:
        testo = Path(args.testo).read_text(encoding="utf-8") if args.testo else None
    except (OSError, UnicodeDecodeError) as e:
        print(f"Non riesco a leggere il file di testo {args.testo}: {e.strerror or e}", file=sys.stderr)
        return 2
    opzioni = Opzioni(qualita="veloce" if args.veloce else "alta", lingua=args.lingua,
                      testo_incollato=testo, griglia=args.griglia,
                      testo_online=not args.senza_internet)
    tempi: dict[str, float] = {}
    stato = {"msg": None, "t": time.monotonic(), "ultimo": 0}

    def progresso(msg: str, frazione: float) -> None:
        ora = time.monotonic()
        pct = int(frazione * 100)
        if msg != stato["msg"]:
            if stato["msg"] is not None:
                tempi[stato["msg"]] = tempi.get(stato["msg"], 0.0) + ora - stato["t"]
            stato["msg"], stato["t"], stato["ultimo"] = msg, ora, pct
            print(f"[{pct:3d}%] {msg}...", flush=True)
        elif pct >= stato["ultimo"] + 5 and pct < 100:
            stato["ultimo"] = pct
            print(f"[{pct:3d}%] {msg}...", flush=True)

    inizio = time.monotonic()
    try:
        song = elabora(Path(args.file), Path(args.out), opzioni, progresso)
    except ErroreAudio as e:
        print(str(e), file=sys.stderr)
        return 2
    totale = time.monotonic() - inizio
    if stato["msg"] is not None:
        tempi[stato["msg"]] = tempi.get(stato["msg"], 0.0) + inizio + totale - stato["t"]
    print("\nFatto.")
    print(f"Durata: {_minuti(song.durata)}")
    print(f"Tonalità: {song.tonalita}")
    print(f"Tempo: {song.ritmo.bpm:.0f} BPM, {song.ritmo.metro} battiti per battuta")
    print(f"Accordi: {len(song.accordi)}")
    print(f"Testo: {_fonte(song, Path(args.out))}")
    print(f"Righe: {len(song.righe)}")
    print(f"Note: {len(song.note)}")
    print("Tempo impiegato:")
    for msg, s in tempi.items():
        print(f"  {msg}: {s:.0f} s")
    print(f"  Totale: {_minuti(totale)} ({totale:.0f} s)")
    print(f"Cartella: {args.out}")
    return 0


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="leggio")
    sub = p.add_subparsers(dest="comando", required=True)
    e = sub.add_parser("elabora", help="elabora una canzone")
    e.add_argument("file")
    e.add_argument("--out", required=True, help="cartella di destinazione")
    e.add_argument("--veloce", action="store_true", help="separazione più rapida, meno precisa")
    e.add_argument("--lingua", default=None, help="lingua del testo (es. it); predefinita: automatica")
    e.add_argument("--testo", default=None, help="file di testo con le parole da allineare")
    e.add_argument("--senza-internet", action="store_true",
                   help="non cercare il testo online (LRCLIB): lo ricava dalla voce")
    e.add_argument("--griglia", type=int, choices=[8, 16], default=8, help="unità per battuta in 4/4 (8 o 16)")
    e.set_defaults(funzione=_elabora)
    args = p.parse_args(argv)
    return args.funzione(args)


if __name__ == "__main__":
    sys.exit(main())
