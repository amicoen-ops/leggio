"""Coda di elaborazione: un solo lavoro alla volta, con il motore di Leggio."""
import dataclasses
import json
import logging
import queue
import re
import secrets
import shutil
import threading
import unicodedata
from dataclasses import dataclass
from pathlib import Path

from .. import pipeline, scarica_link
from ..audio import ErroreLeggio

LIMITE_BYTE = 200 * 1024 * 1024
STATI = ("in_coda", "in_corso", "pronta", "errore")
MSG_INTERROTTO = "Elaborazione interrotta, ricaricala"
PASSO_SCARICO = "Scarico da YouTube"
TITOLO_LINK = "Link YouTube"
_ID_VALIDO = re.compile(r"[a-z0-9-]+")
_log = logging.getLogger("leggio.coda")


@dataclass
class Lavoro:
    id: str
    titolo: str
    stato: str = "in_coda"
    passo: str = ""
    avanzamento: float = 0.0
    messaggio: str = ""


def crea_id(nome_originale: str) -> str:
    """Slug del nome file (minuscole, [a-z0-9-], al massimo 40 caratteri) + '-' + 6 cifre esadecimali."""
    base = unicodedata.normalize("NFKD", Path(nome_originale).stem).encode("ascii", "ignore").decode()
    slug = re.sub(r"[^a-z0-9]+", "-", base.lower()).strip("-")[:40].strip("-") or "canzone"
    return f"{slug}-{secrets.token_hex(3)}"


def _titolo(nome_originale: str) -> str:
    return Path(nome_originale.replace("\\", "/")).stem.strip() or "Canzone"


def _nome_sicuro(nome_originale: str) -> str:
    """Nome del file caricato dentro la cartella: niente percorsi, estensione conservata."""
    nome = Path(nome_originale.replace("\\", "/")).name
    nome = re.sub(r"[^\w. -]", "_", nome).strip(". ") or "caricato"
    return nome


def _svuota(cartella: Path) -> None:
    """Toglie tutto tranne lavoro.json."""
    for f in cartella.iterdir():
        if f.name != "lavoro.json":
            shutil.rmtree(f) if f.is_dir() else f.unlink(missing_ok=True)


class Coda:
    def __init__(self, cartella: Path, elabora=pipeline.elabora, scarica=scarica_link.scarica):
        self.cartella = Path(cartella)
        self._elabora = elabora
        self._scarica = scarica
        self._lock = threading.Lock()
        self._lavori: dict[str, Lavoro] = {}
        self._opzioni: dict[str, tuple[Path, pipeline.Opzioni]] = {}
        self._coda: queue.Queue[str] = queue.Queue()
        self._segna_interrotti()
        threading.Thread(target=self._lavora, daemon=True, name="leggio-coda").start()

    # --- disco ---
    def _scrivi(self, lavoro: Lavoro) -> None:
        cartella = self.cartella / lavoro.id
        if cartella.is_dir():
            (cartella / "lavoro.json").write_text(
                json.dumps(dataclasses.asdict(lavoro), ensure_ascii=False), encoding="utf-8")

    def _leggi(self, cartella: Path) -> Lavoro | None:
        try:
            dati = json.loads((cartella / "lavoro.json").read_text(encoding="utf-8"))
            lavoro = Lavoro(**{k: dati[k] for k in ("id", "titolo", "stato", "passo", "avanzamento", "messaggio")})
        except (OSError, ValueError, KeyError, TypeError):
            return None
        return lavoro if lavoro.stato in STATI and lavoro.id == cartella.name else None

    def _segna_interrotti(self) -> None:
        for sotto in self.cartella.iterdir():
            if not sotto.is_dir() or (sotto / "song.json").is_file():
                continue
            lavoro = self._leggi(sotto)
            if lavoro and lavoro.stato in ("in_coda", "in_corso"):
                _svuota(sotto)
                lavoro.stato, lavoro.messaggio = "errore", MSG_INTERROTTO
                self._scrivi(lavoro)

    # --- API ---
    def aggiungi(self, file_caricato: Path, nome_originale: str, opzioni: pipeline.Opzioni) -> Lavoro:
        """Prende in carico un file già salvato (lo sposta nella cartella del lavoro)."""
        id = crea_id(nome_originale)
        cartella = self.cartella / id
        cartella.mkdir(parents=True)
        (cartella / ".caricato").mkdir()  # sottocartella: il motore non produce mai questo nome
        sorgente = cartella / ".caricato" / _nome_sicuro(nome_originale)
        shutil.move(str(file_caricato), sorgente)
        lavoro = Lavoro(id, _titolo(nome_originale))
        with self._lock:
            self._lavori[id] = lavoro
            self._opzioni[id] = (sorgente, opzioni)
            self._scrivi(lavoro)
            copia = dataclasses.replace(lavoro)
        self._coda.put(id)
        return copia

    def aggiungi_link(self, url: str, opzioni: pipeline.Opzioni) -> Lavoro:
        """Prende in carico un link YouTube: l'audio lo scarica il lavoratore, al suo turno."""
        pulito = scarica_link.link_valido(url)
        if pulito is None:
            raise ErroreLeggio(scarica_link.MSG_LINK)
        id = crea_id("youtube")
        cartella = self.cartella / id
        cartella.mkdir(parents=True)
        (cartella / ".caricato").mkdir()
        lavoro = Lavoro(id, TITOLO_LINK, passo=PASSO_SCARICO)
        with self._lock:
            self._lavori[id] = lavoro
            self._opzioni[id] = (pulito, opzioni)
            self._scrivi(lavoro)
            copia = dataclasses.replace(lavoro)
        self._coda.put(id)
        return copia

    def lavori(self) -> list[Lavoro]:
        """Lavori di questa sessione più quelli in errore letti da disco."""
        with self._lock:
            visti = {id: dataclasses.replace(l) for id, l in self._lavori.items()}
        for sotto in self.cartella.iterdir():
            if sotto.is_dir() and sotto.name not in visti:
                lavoro = self._leggi(sotto)
                if lavoro and lavoro.stato == "errore":
                    visti[lavoro.id] = lavoro
        return list(visti.values())

    def elimina(self, id: str) -> str:
        """Toglie un lavoro in errore. Ritorna 'ok', 'non_trovato' o 'non_errore'."""
        if not _ID_VALIDO.fullmatch(id):
            return "non_trovato"
        with self._lock:
            lavoro = self._lavori.get(id) or self._leggi(self.cartella / id)
            if lavoro is None:
                return "non_trovato"
            if lavoro.stato != "errore":
                return "non_errore"
            self._lavori.pop(id, None)
            shutil.rmtree(self.cartella / id, ignore_errors=True)
        return "ok"

    # --- lavoratore ---
    def _lavora(self) -> None:
        while True:
            id = self._coda.get()
            try:
                self._esegui(id)
            except Exception:  # il lavoratore non deve morire mai
                _log.exception("Errore nella coda")

    def _aggiorna(self, lavoro: Lavoro, **campi) -> None:
        with self._lock:
            for k, v in campi.items():
                setattr(lavoro, k, v)

    def _esegui(self, id: str) -> None:
        with self._lock:
            lavoro = self._lavori[id]
            sorgente, opzioni = self._opzioni.pop(id)
            lavoro.stato = "in_corso"
            self._scrivi(lavoro)
        cartella = self.cartella / id

        def progresso(passo: str, frazione: float) -> None:
            self._aggiorna(lavoro, passo=passo, avanzamento=float(frazione))

        try:
            if isinstance(sorgente, str):  # link: prima si scarica l'audio
                progresso(PASSO_SCARICO, 0.0)
                preso = self._scarica(sorgente, cartella / ".caricato",
                                      lambda f: progresso(PASSO_SCARICO, f),
                                      limite_byte=LIMITE_BYTE)
                sorgente = preso.file
                opzioni = dataclasses.replace(opzioni, titolo=preso.titolo or None,
                                              artista=preso.artista or None)
                with self._lock:
                    lavoro.titolo = preso.titolo or lavoro.titolo
                    self._scrivi(lavoro)
            self._elabora(sorgente, cartella, opzioni, progresso)
        except ErroreLeggio as e:
            messaggio = str(e)
        except Exception as e:
            _log.exception("Elaborazione fallita: %s", id)
            messaggio = f"Errore imprevisto: {e}"
        else:
            shutil.rmtree(sorgente.parent, ignore_errors=True)  # la copia 'originale' l'ha fatta il motore
            with self._lock:
                lavoro.stato, lavoro.avanzamento = "pronta", 1.0
                self._scrivi(lavoro)
            return
        with self._lock:
            _svuota(cartella)
            lavoro.stato, lavoro.messaggio = "errore", messaggio
            self._scrivi(lavoro)
