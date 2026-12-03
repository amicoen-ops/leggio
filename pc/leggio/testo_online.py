"""Testi già fatti presi da LRCLIB (lrclib.net), possibilmente sincronizzati riga per riga.

A LRCLIB si mandano SOLO titolo, artista e durata del brano; nient'altro."""
from __future__ import annotations

import http.client
import json
import re
import statistics
from dataclasses import dataclass
from pathlib import Path
from typing import Callable
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from . import audio, testo
from .modello import Parola
from .testo import DURATA_MAX_PAROLA, _alnum

URL_API = "https://lrclib.net/api"
AGENTE = "Leggio/0.1 (https://github.com/amicoen-ops/leggio)"
TIMEOUT = 10                # s per richiesta
TOLLERANZA_DURATA = 5.0     # s fra la durata del file e quella su LRCLIB
SCARTO_RIGA = 3.0           # s: riga riallineata accettata se parte entro questo dal tempo atteso
SCARTO_MAX_ANCORA = 15.0    # s: scarto massimo fra riga allineata e tempo LRC per un'ancora
SCARTO_VICINE = 1.5         # s: fra righe consecutive di un tratto di ancore
ANCORE_MIN = 3              # righe minime di un tratto di ancore
PROB_RIGA = 0.45            # probabilità media minima delle parole di una riga riallineata
MARGINE_FINESTRA = 2.0      # s prima e dopo i tempi LRC nella finestra di riallineamento
FINESTRA_ULTIMA_RIGA = 8.0  # s dopo il tempo atteso, per l'ultima riga
QUOTA_RIGHE_BUONE = 0.5     # righe verificate sotto questa quota: testo scartato
PASSO_ULTIMA_RIGA = 0.5     # s per parola, per l'ultima riga rimessa sui tempi LRC
PASSO_MINIMO = 0.05         # s per parola, se fra le righe vicine non c'è spazio

_TEMPO = re.compile(r"\[(\d+):(\d+(?:[.,]\d+)?)\]")
_METADATO = re.compile(r"^\[([a-zA-Z#]+):(.*)\]\s*$")
_TEMPO_PAROLA = re.compile(r"<\d+:\d+(?:[.,]\d+)?>")
_SEPARATORI_ARTISTI = re.compile(r",|;| feat\.? | ft\.? ", re.IGNORECASE)


@dataclass
class TestoOnline:
    righe: list[str]
    tempi: list[float] | None   # inizio di ogni riga in s; None = testo non sincronizzato
    fonte: str                  # "lrclib"


@dataclass
class Controllo:
    """Esito del confronto fra righe allineate e tempi LRC."""
    scarti: list[float | None]     # per riga, inizio allineato - tempo LRC; None = riga senza parole
    stati: list[str]               # per riga: "ancora" (allineamento intero buono),
                                   # "riallineata" (ritrovata nella sua finestra), "lrc" (tempi
                                   # del file LRC), "fuori" (oltre la fine dell'audio: tolta)
    accettato: bool                # False = testo da scartare

    @property
    def scarto_mediano(self) -> float:
        """Scarto mediano delle ancore (0 se non ce ne sono)."""
        buoni = [s for s, st in zip(self.scarti, self.stati) if st == "ancora"]
        return statistics.median(buoni) if buoni else 0.0


def leggi_tag(sorgente: Path) -> tuple[str | None, str | None]:
    """Titolo e artista dai tag del file (letti con ffmpeg). Senza tag, dal nome
    file "Artista - Titolo"; altrimenti (nome file, None)."""
    sorgente = Path(sorgente)
    esito = audio._ffmpeg(["-i", str(sorgente), "-f", "ffmetadata", "-"])
    tag: dict[str, str] = {}
    if esito.returncode == 0:
        for riga in esito.stdout.splitlines():
            if "=" in riga and not riga.startswith((";", "[")):
                chiave, valore = re.split(r"(?<!\\)=", riga, maxsplit=1)
                tag.setdefault(chiave.lower(), re.sub(r"\\(.)", r"\1", valore).strip())
    if tag.get("title"):
        return tag["title"], tag.get("artist") or None
    artista, sep, titolo = sorgente.stem.partition(" - ")
    if sep and artista.strip() and titolo.strip():
        return titolo.strip(), artista.strip()
    return sorgente.stem, None


def leggi_lrc(testo_lrc: str) -> tuple[list[str], list[float]]:
    """Righe e tempi d'inizio (s) da un testo LRC, in ordine di tempo.

    Ignora metadati ([ar:], [ti:], ...) applicando [offset:] (ms; positivo = il testo
    compare prima), righe senza tempo, righe vuote o di soli simboli ("♪"), i tempi
    per parola (<mm:ss.xx>). Una riga con più tempi compare una volta per tempo."""
    offset = 0.0
    voci: list[tuple[float, str]] = []
    for riga in testo_lrc.splitlines():
        riga = riga.strip()
        meta = _METADATO.match(riga)
        if meta and not _TEMPO.match(riga):
            if meta.group(1).lower() == "offset":
                try:
                    offset = float(meta.group(2).strip()) / 1000
                except ValueError:
                    pass
            continue
        tempi: list[float] = []
        while (m := _TEMPO.match(riga)):
            tempi.append(int(m.group(1)) * 60 + float(m.group(2).replace(",", ".")))
            riga = riga[m.end():]
        testo = " ".join(_TEMPO_PAROLA.sub("", riga).split())
        if tempi and _alnum(testo):
            voci += [(t, testo) for t in tempi]
    voci.sort(key=lambda v: v[0])
    return [t for _, t in voci], [round(max(0.0, s - offset), 3) for s, _ in voci]


def _righe_semplici(testo: str) -> list[str]:
    return [" ".join(r.split()) for r in testo.splitlines() if _alnum(r)]


def _scarica_json(percorso: str, parametri: dict) -> object | None:
    """GET su LRCLIB; None per qualunque errore di rete, HTTP (anche 404) o JSON."""
    richiesta = Request(f"{URL_API}/{percorso}?{urlencode(parametri)}",
                        headers={"User-Agent": AGENTE})
    try:
        with urlopen(richiesta, timeout=TIMEOUT) as risposta:
            return json.loads(risposta.read().decode("utf-8"))
    # URLError, HTTPError, timeout: OSError; risposta troncata o malformata:
    # HTTPException (IncompleteRead, BadStatusLine, LineTooLong); JSON: ValueError
    except (OSError, http.client.HTTPException, ValueError):
        return None


def _scegli(risultati: list, durata: float) -> TestoOnline | None:
    """Fra i risultati con durata entro ±5 s preferisce i sincronizzati, poi il più vicino."""
    validi: list[tuple[bool, float, TestoOnline]] = []
    for r in risultati:
        if not isinstance(r, dict) or r.get("instrumental"):
            continue
        try:
            scarto = abs(float(r.get("duration")) - durata)
        except (TypeError, ValueError):
            continue
        if scarto > TOLLERANZA_DURATA:
            continue
        sincronizzato, semplice = r.get("syncedLyrics"), r.get("plainLyrics")
        righe, tempi = leggi_lrc(sincronizzato) if isinstance(sincronizzato, str) else ([], [])
        if righe:
            validi.append((False, scarto, TestoOnline(righe, tempi, "lrclib")))
            continue
        righe = _righe_semplici(semplice) if isinstance(semplice, str) else []
        if righe:
            validi.append((True, scarto, TestoOnline(righe, None, "lrclib")))
    if not validi:
        return None
    return min(validi, key=lambda v: v[:2])[2]


def _artisti(artista: str) -> list[str]:
    """L'artista com'è nei tag, poi il primo nome se ce ne sono più d'uno
    ("A,B,C" o "A feat. B"). "Benji & Fede" resta intero: è un nome solo."""
    primo = _SEPARATORI_ARTISTI.split(artista)[0].strip()
    return [artista] + ([primo] if primo and primo != artista else [])


def cerca_testo(titolo: str | None, artista: str | None, durata: float) -> TestoOnline | None:
    """Cerca il testo su LRCLIB (prima /api/get, poi /api/search, per ogni artista
    da provare). None se non c'è o se la rete non risponde: mai eccezioni."""
    if not titolo:
        return None
    risultati: list = []
    if not artista:
        trovati = _scarica_json("search", {"track_name": titolo})
        return _scegli(trovati if isinstance(trovati, list) else [], durata)
    for nome in _artisti(artista):
        for percorso, parametri in (
                ("get", {"track_name": titolo, "artist_name": nome, "duration": round(durata)}),
                ("search", {"track_name": titolo, "artist_name": nome})):
            trovati = _scarica_json(percorso, parametri)
            risultati += trovati if isinstance(trovati, list) else [trovati]
            scelto = _scegli(risultati, durata)
            if scelto is not None and scelto.tempi is not None:
                return scelto
    return _scegli(risultati, durata)


def scrivi_lrc(testo: TestoOnline) -> str:
    """Testo LRC (o semplice, se non sincronizzato) da salvare nella cartella."""
    if testo.tempi is None:
        return "\n".join(testo.righe) + "\n"
    return "".join(f"[{int(t // 60):02d}:{t % 60:05.2f}]{r}\n" for r, t in zip(testo.righe, testo.tempi))


def _gruppi(parole: list[Parola], a_capo: list[int], righe: list[str]) -> list[range]:
    """Indici delle parole di ogni riga. Con gli a capo completi si usano quelli;
    altrimenti ogni parola va nella riga in cui cade la sua prima lettera,
    contando le lettere cumulate di righe e parole."""
    if len(a_capo) == len(righe) - 1:
        bordi = [0, *a_capo, len(parole)]
    else:
        bordi, cumulo, j = [0], 0, 0
        for r in righe[:-1]:
            cumulo += _alnum(r)
            lettere = sum(_alnum(p.testo) for p in parole[:j])
            while j < len(parole) and lettere + _alnum(parole[j].testo) <= cumulo:
                lettere += _alnum(parole[j].testo)
                j += 1
            bordi.append(j)
        bordi.append(len(parole))
    return [range(a, b) for a, b in zip(bordi, bordi[1:])]


def ancore(scarti: list[float | None]) -> list[bool]:
    """Righe dell'allineamento intero di cui fidarsi. Lo scarto dal tempo LRC può
    cambiare lungo la canzone (versione con intro o intermezzo diversi) ma resta
    costante per tratti; quando l'allineatore perde il filo schiaccia le righe e lo
    scarto cambia riga per riga. Ancora = riga in un tratto di almeno 3 righe
    consecutive con scarto entro 15 s, ognuna entro 1,5 s dalla precedente ed entro
    3 s dalla mediana del tratto."""
    out = [False] * len(scarti)
    tratto: list[int] = []

    def chiudi():
        if len(tratto) >= ANCORE_MIN:
            mediana = statistics.median(scarti[j] for j in tratto)
            for j in tratto:
                out[j] = abs(scarti[j] - mediana) <= SCARTO_RIGA
        tratto.clear()

    for k, s in enumerate(scarti):
        if s is None or abs(s) > SCARTO_MAX_ANCORA:
            chiudi()
            continue
        if tratto and abs(s - scarti[tratto[-1]]) > SCARTO_VICINE:
            chiudi()
        tratto.append(k)
    chiudi()
    return out


def _distribuisci(testi: list[str], inizio: float, tratto: float) -> list[Parola]:
    """Parole distribuite uniformemente da `inizio` per `tratto` s (> 0; al più 1,5 s l'una)."""
    passo = min(tratto / len(testi), DURATA_MAX_PAROLA)
    return [Parola(t, round(inizio + n * passo, 3), round(inizio + (n + 1) * passo, 3))
            for n, t in enumerate(testi)]


def controlla_righe(parole: list[Parola], a_capo: list[int], righe: list[str], tempi: list[float],
                    durata: float,
                    riallinea: Callable[[int, float, float], tuple[list[Parola], float]]
                    ) -> tuple[list[Parola], list[int], Controllo]:
    """Controlla l'allineamento intero riga per riga con i tempi LRC e ripara le righe perse.

    Le ancore (`ancore`) restano come sono. Ogni altra riga si cerca di nuovo con
    `riallinea(k, inizio, fine)` (che ritorna parole e probabilità media) nella sua
    finestra: tempo LRC + scarto locale (quello della più vicina, nel tempo LRC, fra
    l'ultima riga verificata prima e la prima ancora dopo; 0 se non ce ne sono) da -2 s fino al tempo LRC della riga dopo + 2 s, senza
    sovrapporsi alle righe vicine. La si accetta se parte entro 3 s dal tempo atteso
    con probabilità media >= 0,45; altrimenti si usano i tempi LRC, con le parole
    distribuite fino alla riga dopo. Le righe che cadono oltre la fine dell'audio
    si tolgono. Se meno di metà delle righe restanti è verificata (ancora o
    riallineata), il testo non è di questo audio: `accettato` è False.
    Ritorna (parole, a_capo, Controllo)."""
    gruppi = _gruppi(parole, a_capo, righe)
    scarti = [parole[g[0]].inizio - t if len(g) else None for g, t in zip(gruppi, tempi)]
    buone = ancore(scarti)
    n = len(righe)
    finali: list[list[Parola]] = [[] for _ in range(n)]
    stati = [""] * n
    prec: tuple[float, float] | None = None  # (tempo LRC, scarto) dell'ultima riga verificata
    for k in range(n):
        if buone[k]:
            finali[k], stati[k] = [parole[i] for i in gruppi[k]], "ancora"
            prec = (tempi[k], scarti[k])
            continue
        dopo = next((j for j in range(k + 1, n) if buone[j]), None)
        # scarto locale: quello della riga verificata più vicina nel tempo LRC fra
        # l'ultima prima e la prima ancora dopo (dopo un intermezzo lo scarto può cambiare)
        candidati = ([(tempi[k] - prec[0], prec[1])] if prec else []) + \
            ([(tempi[dopo] - tempi[k], scarti[dopo])] if dopo is not None else [])
        scarto = min(candidati, key=lambda c: c[0])[1] if candidati else 0.0
        atteso = tempi[k] + scarto
        if atteso >= durata - 0.5:
            stati[k] = "fuori"
            continue
        fine_prec = next((f[-1].fine for f in reversed(finali[:k]) if f), 0.0)
        limite = parole[gruppi[dopo][0]].inizio if dopo is not None else durata
        if k + 1 < n:
            succ = parole[gruppi[k + 1][0]].inizio if buone[k + 1] else tempi[k + 1] + scarto
            fine = tempi[k + 1] + scarto + MARGINE_FINESTRA
        else:
            succ, fine = durata, atteso + FINESTRA_ULTIMA_RIGA
        a, b = max(atteso - MARGINE_FINESTRA, fine_prec), min(fine, limite, durata)
        if b - a >= 0.5:
            nuove, prob = riallinea(k, a, b)
            if nuove and prob >= PROB_RIGA and abs(nuove[0].inizio - atteso) <= SCARTO_RIGA:
                finali[k], stati[k] = nuove, "riallineata"
                prec = (tempi[k], nuove[0].inizio - tempi[k])
                continue
        testi = righe[k].split()
        inizio = max(atteso, fine_prec)
        if k + 1 < n:
            tratto = succ - inizio
            if tratto < PASSO_MINIMO * len(testi):
                # niente spazio fra la riga prima e la dopo: parole strette subito prima
                # della riga dopo, senza partire prima dell'ultima parola della riga prima
                inizio_prec = next((f[-1].inizio for f in reversed(finali[:k]) if f), 0.0)
                inizio = max(inizio_prec, succ - PASSO_MINIMO * len(testi))
                tratto = max(succ - inizio, 0.001 * len(testi))
        else:
            tratto = PASSO_ULTIMA_RIGA * len(testi)
        finali[k], stati[k] = _distribuisci(testi, inizio, tratto), "lrc"
    valutate = [st for st in stati if st != "fuori"]
    verificate = sum(st in ("ancora", "riallineata") for st in valutate)
    controllo = Controllo(scarti, stati, bool(valutate) and verificate >= QUOTA_RIGHE_BUONE * len(valutate))
    if not controllo.accettato:
        return parole, a_capo, controllo
    nuove_parole: list[Parola] = []
    nuovo_a_capo: list[int] = []
    for f in finali:
        if f and nuove_parole:
            nuovo_a_capo.append(len(nuove_parole))
        nuove_parole += f
    return nuove_parole, nuovo_a_capo, controllo


def allinea_testo(voce_wav: Path, trovato: TestoOnline, durata: float, lingua: str | None = None,
                  modello: str = "large-v3-turbo") -> tuple[list[Parola], list[int], Controllo | None]:
    """Allinea alla voce il testo trovato: prima tutto insieme (`testo.allinea_con_righe`),
    poi, se è sincronizzato, riga per riga con `controlla_righe`, che riallinea le righe
    perse nella loro finestra (`testo.allinea_tratto`). Il Controllo è None per un
    testo non sincronizzato (non c'è niente con cui confrontare)."""
    lingua = lingua or testo.lingua_cantata(voce_wav, modello)
    parole, a_capo = testo.allinea_con_righe(voce_wav, "\n".join(trovato.righe), lingua, modello)
    if trovato.tempi is None:
        return parole, a_capo, None
    audio16 = testo.carica_16k(voce_wav)

    def riallinea(k: int, inizio: float, fine: float) -> tuple[list[Parola], float]:
        return testo.allinea_tratto(audio16, inizio, fine, trovato.righe[k], lingua, modello)

    return controlla_righe(parole, a_capo, trovato.righe, trovato.tempi, durata, riallinea)
