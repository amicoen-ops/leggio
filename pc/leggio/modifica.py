"""Modifiche a mano (modalità Modifica): accordi, testo di una riga, spartito.

Funzioni pure: ricevono una `Song` e ne restituiscono una nuova, senza toccare
quella ricevuta. Gli accordi nel tempo (`song.accordi`) sono l'unica fonte:
ogni modifica cambia quella lista e poi le righe si ricompongono con
`aggancio.componi_righe`, la stessa funzione del motore. Così testo, ukulele e
spartito restano sempre d'accordo fra loro.

Chi modifica sceglie gli accordi nella notazione dello strumento che sta
guardando (per il sax in Mi♭ vede A dove suona C): qui si riportano in Concert.
"""
from __future__ import annotations

from dataclasses import replace

from .aggancio import _battuta, _beat_locale, componi_righe
from .armonia import STRUMENTI, analizza, trasporta
from .modello import Accordo, Parola, Riga, Song

EPS = 1e-6
GRIGLIE = (4, 8, 16)
OTTAVE = (-2, -1, 0, 1, 2)


class ErroreModifica(ValueError):
    """Modifica non possibile: il messaggio è in italiano, per la pagina."""


# --- aiuti

def chiave_ottava(strumento: str) -> str:
    """Strumento con cui si salva l'ottava: l'ukulele legge lo spartito Concert."""
    return "concert" if strumento == "ukulele" else strumento


def _strumento(strumento: str) -> int:
    if strumento not in STRUMENTI:
        raise ErroreModifica("Strumento non valido")
    return STRUMENTI[strumento]


def in_concert(simbolo: str, strumento: str, song: Song) -> str:
    """Accordo scelto sullo strumento mostrato -> accordo Concert, scritto nella tonalità."""
    semitoni = _strumento(strumento)
    s = (simbolo or "").strip()
    try:
        _, qualita, _ = analizza(s)
    except ValueError:
        raise ErroreModifica(f"Accordo non valido: {s or '(vuoto)'}") from None
    if qualita == "N":
        raise ErroreModifica("Accordo non valido: N")
    return trasporta(s, -semitoni, song.tonalita)


def _copia(accordi: list[Accordo]) -> list[Accordo]:
    return [Accordo(a.inizio, a.fine, a.simbolo) for a in accordi]


def _normalizza(accordi: list[Accordo]) -> list[Accordo]:
    """In ordine di tempo, senza tratti vuoti; due tratti attaccati con lo stesso
    simbolo diventano uno solo."""
    out: list[Accordo] = []
    for a in sorted(accordi, key=lambda a: a.inizio):
        if a.fine - a.inizio <= EPS:
            continue
        if out and out[-1].simbolo == a.simbolo and a.inizio - out[-1].fine <= EPS:
            out[-1].fine = max(out[-1].fine, a.fine)
        else:
            out.append(Accordo(a.inizio, a.fine, a.simbolo))
    return out


def _imposta(accordi: list[Accordo], t0: float, t1: float, simbolo: str) -> list[Accordo]:
    """Da t0 a t1 suona `simbolo`: i tratti che si sovrappongono vengono tagliati."""
    out: list[Accordo] = []
    for a in accordi:
        if a.fine <= t0 + EPS or a.inizio >= t1 - EPS:
            out.append(a)
            continue
        if a.inizio < t0 - EPS:
            out.append(Accordo(a.inizio, t0, a.simbolo))
        if a.fine > t1 + EPS:
            out.append(Accordo(t1, a.fine, a.simbolo))
    out.append(Accordo(t0, t1, simbolo))
    return _normalizza(out)


def _contiene(accordi: list[Accordo], t: float) -> int | None:
    for i, a in enumerate(accordi):
        if a.inizio <= t + EPS < a.fine:
            return i
    return None


def _ricomponi(song: Song, accordi: list[Accordo],
               righe_parole: list[list[Parola]] | None = None,
               parole: list[Parola] | None = None) -> Song:
    accordi = _normalizza(accordi)
    if righe_parole is None:
        righe_parole = [list(r.parole) for r in song.righe if r.parole]
    righe = componi_righe(righe_parole, accordi, song.ritmo)
    return replace(song, accordi=accordi, righe=righe,
                   parole=list(parole if parole is not None else song.parole))


def _riga(song: Song, r: int) -> Riga:
    if not isinstance(r, int) or isinstance(r, bool) or not 0 <= r < len(song.righe):
        raise ErroreModifica("Riga non trovata")
    return song.righe[r]


def _riga_cantata(song: Song, r: int, *indici: int) -> Riga:
    riga = _riga(song, r)
    if not riga.parole:
        raise ErroreModifica("Questa riga non ha parole")
    for p in indici:
        if not isinstance(p, int) or isinstance(p, bool) or not 0 <= p < len(riga.parole):
            raise ErroreModifica("Parola non trovata")
    return riga


def _tratto_della_parola(accordi: list[Accordo], riga: Riga, p: int) -> int:
    """Indice del tratto che ha messo l'accordo sulla parola p.

    Se il tratto della parola è cominciato più di un battito prima (accordo che
    continua dalla riga prima, sulla prima parola) si restituisce lo stesso
    indice: decide chi chiama se dividerlo."""
    simbolo = riga.accordi[p]
    t = riga.parole[p].inizio
    k = _contiene(accordi, t)

    def distanza(i: int) -> float:
        return 0.0 if i == k else abs(accordi[i].inizio - t)

    candidati = [i for i, a in enumerate(accordi) if a.simbolo == simbolo]
    if not candidati:
        raise ErroreModifica("Accordo non trovato nella canzone")
    return min(candidati, key=distanza)


def _parte_prima(accordi: list[Accordo], i: int, t: float, song: Song) -> bool:
    """Il tratto i comincia più di un battito prima di t (continua da prima)."""
    return accordi[i].inizio < t - _beat_locale(t, song.ritmo) + EPS


# --- operazioni

def cambia_accordo(song: Song, r: int, p: int, simbolo: str | None,
                   strumento: str = "concert") -> Song:
    """Mette `simbolo` sulla parola p della riga r (None = toglie l'accordo).

    Il nuovo accordo suona dalla parola fino al cambio successivo."""
    riga = _riga_cantata(song, r, p)
    nuovo = None if simbolo is None else in_concert(simbolo, strumento, song)
    acc = _copia(song.accordi)
    t = riga.parole[p].inizio

    if p in riga.accordi:
        i = _tratto_della_parola(acc, riga, p)
        if _parte_prima(acc, i, t, song):
            # accordo che continua dalla riga prima: si cambia solo da qui in poi
            acc = _imposta(acc, t, acc[i].fine, nuovo or "N")
        elif nuovo is None:
            attaccato = i > 0 and acc[i].inizio - acc[i - 1].fine <= EPS
            acc[i].simbolo = acc[i - 1].simbolo if attaccato else "N"
        else:
            acc[i].simbolo = nuovo
        return _ricomponi(song, acc)

    if nuovo is None:
        raise ErroreModifica("Questa parola non ha un accordo")
    k = _contiene(acc, t)
    if k is None:
        dopo = [a.inizio for a in acc if a.inizio > t + EPS]
        fine = min(dopo) if dopo else max(song.durata, t + _beat_locale(t, song.ritmo))
        acc = _imposta(acc, t, fine, nuovo)
    else:
        acc = _imposta(acc, t, acc[k].fine, nuovo)
    return _ricomponi(song, acc)


def sposta_accordo(song: Song, r: int, da: int, a: int) -> Song:
    """Sposta il cambio d'accordo dalla parola `da` alla parola `a` della stessa riga."""
    riga = _riga_cantata(song, r, da, a)
    if da == a:
        return song
    if da not in riga.accordi:
        raise ErroreModifica("Questa parola non ha un accordo da spostare")
    if a in riga.accordi:
        raise ErroreModifica("Quella parola ha già un accordo")
    acc = _copia(song.accordi)
    i = _tratto_della_parola(acc, riga, da)
    if _parte_prima(acc, i, riga.parole[da].inizio, song):
        raise ErroreModifica("Questo accordo continua dalla riga prima: non si può spostare. "
                             "Cambialo, oppure metti un accordo sulla parola che vuoi")
    t = riga.parole[a].inizio
    attaccato = i > 0 and acc[i].inizio - acc[i - 1].fine <= EPS
    basso = acc[i - 1].inizio if attaccato else (acc[i - 1].fine if i > 0 else 0.0)
    if not (basso + EPS < t < acc[i].fine - EPS):
        raise ErroreModifica("L'accordo non può scavalcare un altro cambio")
    acc[i].inizio = t
    if attaccato:
        acc[i - 1].fine = t
    return _ricomponi(song, acc)


def _battuta_strumentale(song: Song, r: int, indice: int) -> tuple[float, float]:
    """Tempo d'inizio e di fine della battuta mostrata come `indice` nella riga strumentale r.

    Rifà lo stesso calcolo di `aggancio._righe_strumentali`: i primi tempi delle
    battute del buco senza voce, con un accordo diverso da N, a 4 per riga."""
    from .aggancio import BATTUTE_PER_RIGA, _simbolo_a

    riga = _riga(song, r)
    if riga.parole or not riga.strumentale:
        raise ErroreModifica("Questa riga non è strumentale")
    if not isinstance(indice, int) or isinstance(indice, bool) \
            or not 0 <= indice < len(riga.strumentale):
        raise ErroreModifica("Battuta non trovata")
    prima = next((x for x in reversed(song.righe[:r]) if x.parole), None)
    dopo = next((x for x in song.righe[r + 1:] if x.parole), None)
    inizio = prima.parole[-1].fine if prima else 0.0
    fine = dopo.parole[0].inizio if dopo else (song.accordi[-1].fine if song.accordi else song.durata)
    posto = 0  # righe strumentali dello stesso buco prima di questa
    for x in reversed(song.righe[:r]):
        if x.parole:
            break
        posto += 1
    tempi = [d for d in song.ritmo.downbeats
             if inizio - EPS <= d < fine - EPS and _simbolo_a(d, song.accordi) != "N"]
    n = posto * BATTUTE_PER_RIGA + indice
    if n >= len(tempi):
        raise ErroreModifica("Battuta non trovata")
    d = tempi[n]
    successivi = [x for x in song.ritmo.downbeats if x > d + EPS]
    return d, (successivi[0] if successivi else d + _battuta(song.ritmo))


def cambia_strumentale(song: Song, r: int, indice: int, simbolo: str,
                       strumento: str = "concert") -> Song:
    """Cambia l'accordo di una battuta in una riga di soli accordi."""
    nuovo = in_concert(simbolo, strumento, song)
    t0, t1 = _battuta_strumentale(song, r, indice)
    return _ricomponi(song, _imposta(_copia(song.accordi), t0, t1, nuovo))


def cambia_testo(song: Song, r: int, testo: str) -> Song:
    """Nuove parole per la riga r. Con lo stesso numero di parole restano i tempi;
    altrimenti il tempo della riga si divide in proporzione alle lettere."""
    riga = _riga_cantata(song, r)
    nuove = (testo or "").split()
    if not nuove:
        raise ErroreModifica("La riga non può restare vuota")
    vecchie = riga.parole
    if len(nuove) == len(vecchie):
        parole = [Parola(w, v.inizio, v.fine) for w, v in zip(nuove, vecchie)]
    else:
        t0, t1 = vecchie[0].inizio, vecchie[-1].fine
        pesi = [len(w) + 1 for w in nuove]
        totale, somma, parole = sum(pesi), 0, []
        for w, peso in zip(nuove, pesi):
            a = t0 + (t1 - t0) * somma / totale
            somma += peso
            parole.append(Parola(w, a, t0 + (t1 - t0) * somma / totale))

    tutte = list(song.parole)
    n = len(vecchie)
    pos = next((i for i in range(len(tutte) - n + 1) if tutte[i:i + n] == vecchie), None)
    if pos is None:  # parole fuori posto: si sostituiscono quelle nell'intervallo della riga
        t0, t1 = vecchie[0].inizio, vecchie[-1].fine
        tutte = [x for x in tutte if not (x.inizio >= t0 - EPS and x.fine <= t1 + EPS)]
        pos = next((i for i, x in enumerate(tutte) if x.inizio > t0), len(tutte))
        tutte[pos:pos] = parole
    else:
        tutte[pos:pos + n] = parole

    righe_parole = [parole if x is riga else list(x.parole) for x in song.righe if x.parole]
    return _ricomponi(song, _copia(song.accordi), righe_parole, tutte)


def cambia_spartito(song: Song, griglia: int | None = None, ottava: int | None = None,
                    strumento: str = "concert", ottava_automatica: bool = False) -> Song:
    """Griglia della quantizzazione (4 = semplice, 8 = crome, 16 = semicrome) e ottava dello spartito
    per lo strumento (−2…+2). `ottava_automatica` torna alla scelta del programma."""
    _strumento(strumento)
    nuova = song
    if griglia is not None:
        if griglia not in GRIGLIE or isinstance(griglia, bool):
            raise ErroreModifica("La griglia può essere 4 (semplice), 8 (crome) o 16 (semicrome)")
        nuova = replace(nuova, griglia=griglia)
    ottave = dict(song.ottave)
    chiave = chiave_ottava(strumento)
    if ottava_automatica:
        ottave.pop(chiave, None)
    elif ottava is not None:
        if isinstance(ottava, bool) or ottava not in OTTAVE:
            raise ErroreModifica("L'ottava va da −2 a +2")
        ottave[chiave] = ottava
    return replace(nuova, ottave=ottave)


def applica(song: Song, richiesta: dict) -> Song:
    """Esegue una richiesta della pagina (vedi il piano 2c, sezione API)."""
    if not isinstance(richiesta, dict):
        raise ErroreModifica("Richiesta non valida")
    op = richiesta.get("op")
    strumento = richiesta.get("strumento", "concert")
    if not isinstance(strumento, str):
        raise ErroreModifica("Strumento non valido")
    _strumento(strumento)
    if op == "accordo":
        simbolo = richiesta.get("simbolo")
        if simbolo is not None and not isinstance(simbolo, str):
            raise ErroreModifica("Accordo non valido")
        return cambia_accordo(song, richiesta.get("riga"), richiesta.get("parola"),
                              simbolo, strumento)
    if op == "sposta":
        return sposta_accordo(song, richiesta.get("riga"), richiesta.get("da"),
                              richiesta.get("a"))
    if op == "strumentale":
        simbolo = richiesta.get("simbolo")
        if not isinstance(simbolo, str):
            raise ErroreModifica("Accordo non valido")
        return cambia_strumentale(song, richiesta.get("riga"), richiesta.get("indice"),
                                  simbolo, strumento)
    if op == "testo":
        testo = richiesta.get("testo")
        if not isinstance(testo, str):
            raise ErroreModifica("Testo non valido")
        return cambia_testo(song, richiesta.get("riga"), testo)
    if op == "spartito":
        return cambia_spartito(song, richiesta.get("griglia"), richiesta.get("ottava"),
                               strumento, bool(richiesta.get("ottava_automatica")))
    raise ErroreModifica("Modifica sconosciuta")
