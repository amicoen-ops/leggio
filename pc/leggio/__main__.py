"""Riga di comando: python -m leggio elabora <file> --out <cartella>."""
import argparse
import os
import sys
import time
import traceback
from pathlib import Path

from .audio import ErroreLeggio


def _minuti(s: float) -> str:
    return f"{int(s // 60)}:{int(s % 60):02d}"


def _fonte(song, cartella: Path) -> str:
    if song.fonte_testo == "lrclib":
        sincronizzato = (cartella / "testo.lrc").exists()
        return f"LRCLIB ({'sincronizzato' if sincronizzato else 'non sincronizzato'})"
    return {"incollato": "incollato"}.get(song.fonte_testo, "dalla voce")


def leggi_testo(percorso: Path) -> str:
    """Legge il testo da allineare: UTF-8 (anche con BOM, come lo salva il Blocco
    note di Windows), altrimenti Windows-1252."""
    dati = percorso.read_bytes()
    try:
        return dati.decode("utf-8-sig")
    except UnicodeDecodeError:
        return dati.decode("cp1252", errors="replace")


def _elabora(args) -> int:
    from .pipeline import Opzioni, elabora

    try:
        testo = leggi_testo(Path(args.testo)) if args.testo else None
    except OSError as e:
        print(f"Non riesco a leggere il file di testo {args.testo}: {e.strerror or e}", file=sys.stderr)
        return 2
    opzioni = Opzioni(qualita="veloce" if args.veloce else "alta", lingua=args.lingua,
                      testo_incollato=testo, griglia=args.griglia,
                      testo_online=not args.senza_internet, togli_sax=args.togli_sax)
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
    except ErroreLeggio as e:
        print(str(e), file=sys.stderr)
        return 2
    except Exception as e:  # noqa: BLE001 - mai un traceback in inglese all'utente
        print(f"Errore imprevisto: {e}", file=sys.stderr)
        if os.environ.get("LEGGIO_DEBUG"):
            traceback.print_exc()
        else:
            print("(Per i dettagli tecnici: impostare LEGGIO_DEBUG=1 e rilanciare.)", file=sys.stderr)
        return 1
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
    print("Tracce: " + ", ".join(t.nome.lower() for t in song.tracce))
    print("Tempo impiegato:")
    for msg, s in tempi.items():
        print(f"  {msg}: {s:.0f} s")
    print(f"  Totale: {_minuti(totale)} ({totale:.0f} s)")
    print(f"Cartella: {args.out}")
    return 0


def _ip_lan() -> str:
    """Indirizzo del PC sulla rete di casa (nessun dato viene inviato); ripiego 127.0.0.1."""
    import socket

    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(("192.0.2.1", 9))
            return s.getsockname()[0]
    except OSError:
        return "127.0.0.1"


def _server(args) -> int:
    import qrcode
    import uvicorn

    from .server.app import crea_app
    from .server.libreria import cartella_canzoni

    cartella = cartella_canzoni()
    print(f"Libreria delle canzoni: {cartella}")
    print(f"Sul PC apri: http://localhost:{args.porta}")
    if args.solo_locale:
        print("Solo da questo PC (127.0.0.1): dal telefono si arriva con il ponte Tailscale.")
        host = "127.0.0.1"
    else:
        indirizzo = f"http://{_ip_lan()}:{args.porta}"
        print(f"Apri sul tablet: {indirizzo}")
        codice = qrcode.QRCode(border=1)
        codice.add_data(indirizzo)
        codice.print_ascii()
        host = "0.0.0.0"
    uvicorn.run(crea_app(cartella), host=host, port=args.porta)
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
    e.add_argument("--togli-sax", action="store_true",
                   help="separa anche il sax: tracce sax e base senza sax (più lento)")
    e.add_argument("--griglia", type=int, choices=[4, 8, 16], default=4, help="unità per battuta in 4/4: 4 semplice (predefinita), 8 o 16")
    e.set_defaults(funzione=_elabora)
    v = sub.add_parser("server", help="avvia il server per il tablet")
    v.add_argument("--porta", type=int, default=8000, help="porta di ascolto (predefinita 8000)")
    v.add_argument("--solo-locale", action="store_true",
                   help="ascolta solo su questo PC (127.0.0.1): da fuori si arriva solo con il ponte Tailscale")
    v.set_defaults(funzione=_server)
    m = sub.add_parser("modelli", help="scarica i pesi dei modelli che mancano (con controllo sha256)")
    m.add_argument("--sax", action="store_true", help="anche il separatore del sax (per --togli-sax)")
    m.add_argument("--veloce", action="store_true", help="anche il separatore veloce (htdemucs)")
    m.set_defaults(funzione=lambda a: __import__("leggio.scarica_modelli", fromlist=["main"]).main(a.sax, a.veloce))
    d = sub.add_parser("drive", help="cartella di lavoro su Google Drive: originali -> output")
    d.add_argument("--accedi", action="store_true", help="dà a Leggio l'accesso a Drive (una volta, apre il browser)")
    d.add_argument("--una-volta", action="store_true", help="un solo giro e poi esce")
    d.add_argument("--intervallo", type=int, default=120, help="secondi fra un controllo e l'altro (predefinito 120)")
    d.set_defaults(funzione=lambda a: __import__("leggio.fabbrica", fromlist=["main"]).main(
        a.accedi, a.una_volta, a.intervallo))
    args = p.parse_args(argv)
    return args.funzione(args)


if __name__ == "__main__":
    sys.exit(main())
