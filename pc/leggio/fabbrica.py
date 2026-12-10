"""Cartella di lavoro su Google Drive: «originali» -> elaborazione -> «output».

Su Drive (nomi predefiniti):

    Leggio/
      originali/        <- qui si caricano i file audio da convertire
      output/
        <nome del file>/
          <nome> - base (Bb).mp3     base senza voce e senza cori, nella tonalità comoda
          <nome> - Sib.pdf          spartito per sax tenore/soprano e tromba
          <nome> - Mib.pdf          spartito per sax contralto/baritono
          LEGGIMI.txt               tonalità originale, spostamento, tonalità scritte
        (se qualcosa va storto: ERRORE.txt con il motivo)

Ogni file di «originali» si lavora una volta; se lo si sostituisce (data di modifica
diversa) si rilavora. Lo stato sta in %LOCALAPPDATA%\\Leggio\\fabbrica.json. La canzone
elaborata entra anche nella libreria di Leggio (nella tonalità originale), quindi si
può suonare dall'app.
"""
from __future__ import annotations

import json
import logging
import re
import shutil
import tempfile
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

from . import pipeline, semplifica
from .armonia import STRUMENTI, tonalita_scritta
from .drive import ErroreDrive, FileDrive, cartella_credenziali
from .modello import carica_json, salva_json

_log = logging.getLogger(__name__)

NOME_LAVORO, NOME_ORIGINALI, NOME_OUTPUT = "Leggio", "originali", "output"
INTERVALLO_S = 120
STRUMENTI_PDF = {"sib": "Sib", "mib": "Mib"}


def file_stato() -> Path:
    return cartella_credenziali().parent / "fabbrica.json"


def nome_uscita(nome_file: str) -> str:
    """Nome della cartella e dei file d'uscita: il nome del file senza estensione,
    senza i caratteri che Windows e Drive non vogliono."""
    nome = Path(nome_file.replace("\\", "/")).stem
    nome = re.sub(r'[\\/:*?"<>|]+', " ", nome)
    return re.sub(r"\s+", " ", nome).strip(" .") or "canzone"


def leggimi(nome: str, originale: str, spostamento: int, concert: str) -> str:
    righe = [
        f"{nome}",
        "",
        f"Tonalità originale: {originale}",
        (f"Tonalità per suonare: {concert} (la base è spostata di {spostamento:+d} semitoni, "
         "così lo spartito ha meno alterazioni)" if spostamento else
         f"Tonalità per suonare: {concert} (già comoda: base e spartiti non spostati)"),
        f"Spartito Si♭ (sax tenore e soprano, tromba): in {tonalita_scritta(concert, STRUMENTI['sib'])}",
        f"Spartito Mi♭ (sax contralto e baritono): in {tonalita_scritta(concert, STRUMENTI['mib'])}",
        "",
        "La base è senza voce e senza cori. Spartito semplice: al massimo una nota per quarto,",
        "con gli accordi sopra e le parole sotto. Fatto da Leggio.",
    ]
    return "\n".join(righe) + "\n"


@dataclass
class Uscita:
    nome: str
    base: Path
    pdf: dict[str, Path]
    leggimi: Path


def prepara_uscita(sorgente: Path, libreria: Path, lavoro: Path, nome: str,
                   elabora: Callable = pipeline.elabora,
                   spartiti: Callable | None = None) -> Uscita:
    """Elabora `sorgente` nella libreria e prepara in `lavoro` i file d'uscita."""
    from .server.coda import crea_id

    if spartiti is None:
        from .pdf import spartiti_pdf as spartiti
    id = crea_id(nome)
    cartella = libreria / id
    elabora(sorgente, cartella, pipeline.Opzioni(griglia=semplifica.GRIGLIA_SEMPLICE),
            lambda passo, f: _log.info("%s: %s %d%%", nome, passo, round(f * 100)))
    song = carica_json(cartella / "song.json")
    spostamento = semplifica.trasposizione_comoda(song.tonalita)
    semplice = semplifica.trasporta_song(song, spostamento)

    # libreria temporanea con la sola versione semplice, per stampare gli spartiti
    lib_semplice = lavoro / "libreria"
    (lib_semplice / id).mkdir(parents=True, exist_ok=True)
    salva_json(semplice, lib_semplice / id / "song.json")

    uscite = lavoro / "uscita"
    uscite.mkdir(parents=True, exist_ok=True)
    base = uscite / f"{nome} - base ({semplice.tonalita}).mp3"
    semplifica.trasporta_audio(cartella / "base.mp3", base, spostamento)
    pdf = {s: uscite / f"{nome} - {etichetta}.pdf" for s, etichetta in STRUMENTI_PDF.items()}
    spartiti(lib_semplice, id, pdf)
    nota = uscite / "LEGGIMI.txt"
    nota.write_text(leggimi(nome, song.tonalita, spostamento, semplice.tonalita), encoding="utf-8")
    return Uscita(nome, base, pdf, nota)


class Fabbrica:
    def __init__(self, drive, libreria: Path, stato: Path | None = None,
                 elabora: Callable = pipeline.elabora, spartiti: Callable | None = None,
                 nome_lavoro: str = NOME_LAVORO):
        self.drive = drive
        self.libreria = Path(libreria)
        self.stato_file = Path(stato or file_stato())
        self.elabora, self.spartiti, self.nome_lavoro = elabora, spartiti, nome_lavoro

    def _stato(self) -> dict:
        try:
            return json.loads(self.stato_file.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {}

    def _salva_stato(self, stato: dict) -> None:
        self.stato_file.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.stato_file.with_name(f".{self.stato_file.name}.tmp")
        tmp.write_text(json.dumps(stato, ensure_ascii=False, indent=2), encoding="utf-8")
        tmp.replace(self.stato_file)

    def cartelle(self) -> tuple[str, str]:
        radice = self.drive.cartella(self.nome_lavoro)
        return self.drive.cartella(NOME_ORIGINALI, radice), self.drive.cartella(NOME_OUTPUT, radice)

    def da_fare(self, originali: str) -> list[FileDrive]:
        stato = self._stato()
        return [f for f in self.drive.file(originali)
                if f.audio and stato.get(f.id, {}).get("modificato") != f.modificato]

    def lavora(self, f: FileDrive, output: str) -> bool:
        nome = nome_uscita(f.nome)
        _log.info("Lavoro «%s»", f.nome)
        destinazione = self.drive.cartella(nome, output)
        stato = self._stato()
        with tempfile.TemporaryDirectory(prefix="leggio-") as t:
            lavoro = Path(t)
            try:
                sorgente = self.drive.scarica(f.id, lavoro / re.sub(r'[\\/:*?"<>|]+', "_", f.nome))
                u = prepara_uscita(sorgente, self.libreria, lavoro, nome, self.elabora, self.spartiti)
                self.drive.carica(u.base, destinazione, "audio/mpeg")
                for p in u.pdf.values():
                    self.drive.carica(p, destinazione, "application/pdf")
                self.drive.carica(u.leggimi, destinazione, "text/plain")
                esito, messaggio = "fatto", ""
            except Exception as e:  # una canzone sbagliata non ferma le altre
                _log.exception("«%s» non riuscita", f.nome)
                esito, messaggio = "errore", str(e) or e.__class__.__name__
                errore = lavoro / "ERRORE.txt"
                errore.write_text(f"{f.nome}\n\nNon sono riuscito a lavorarla:\n{messaggio}\n\n"
                                  "Per riprovare, ricarica il file in «originali».\n", encoding="utf-8")
                try:
                    self.drive.carica(errore, destinazione, "text/plain")
                except Exception:
                    _log.exception("ERRORE.txt non caricato")
        stato[f.id] = {"nome": f.nome, "modificato": f.modificato, "esito": esito,
                       "messaggio": messaggio, "quando": time.strftime("%Y-%m-%d %H:%M:%S")}
        self._salva_stato(stato)
        return esito == "fatto"

    def giro(self) -> int:
        """Lavora tutti i file nuovi o cambiati. Ritorna quanti ne ha lavorati."""
        originali, output = self.cartelle()
        fatti = 0
        for f in self.da_fare(originali):
            self.lavora(f, output)
            fatti += 1
        return fatti


def main(accedi: bool = False, una_volta: bool = False, intervallo: int = INTERVALLO_S) -> int:
    from .drive import ClienteDrive
    from .server.libreria import cartella_canzoni

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s", datefmt="%H:%M:%S")
    try:
        drive = ClienteDrive(interattivo=accedi)
    except ErroreDrive as e:
        print(f"Errore: {e}")
        return 1
    fabbrica = Fabbrica(drive, cartella_canzoni())
    originali, _ = fabbrica.cartelle()
    print(f"Collegato a Google Drive. Cartella di lavoro: {NOME_LAVORO}/{NOME_ORIGINALI} -> "
          f"{NOME_LAVORO}/{NOME_OUTPUT}")
    if accedi:
        print("Accesso salvato. Ora puoi lanciare «python -m leggio drive».")
        return 0
    while True:
        try:
            n = fabbrica.giro()
            if n:
                print(f"Lavorati {n} file.")
        except Exception as e:  # rete giù, Drive non raggiungibile: si riprova al giro dopo
            _log.warning("Giro non riuscito: %s", e)
        if una_volta:
            return 0
        time.sleep(intervallo)
