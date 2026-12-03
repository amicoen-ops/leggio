"""Accordi: riconoscimento con BTC, normalizzazione e pulizia sulla griglia dei battiti."""
import bisect
from pathlib import Path

from .modello import Accordo, Ritmo

PESI_BTC = Path(__file__).resolve().parents[1] / "modelli" / "btc_model_large_voca.pt"


def normalizza_simbolo(grezzo: str) -> str:
    """Porta un'etichetta BTC (es. "A:min7/5") al vocabolario
    maj, m, 7, maj7, m7, sus2, sus4, dim, aug. Niente rivolti."""
    grezzo = grezzo.strip()
    if grezzo in ("", "N", "X"):
        return "N"
    grezzo = grezzo.split("/")[0]
    radice, _, q = grezzo.partition(":")
    q = q.lower()
    if q in ("", "maj"):
        suff = ""
    elif "dim" in q:
        suff = "dim"
    elif "aug" in q:
        suff = "aug"
    elif "sus2" in q:
        suff = "sus2"
    elif "sus" in q:
        suff = "sus4"
    elif q.startswith("minmaj"):
        suff = "m"
    elif q.startswith("min") or (q.startswith("m") and not q.startswith("maj")):
        suff = "m7" if any(c in q for c in "79") or "11" in q or "13" in q else "m"
    elif q.startswith("maj"):
        suff = "maj7" if any(c in q for c in "79") or "11" in q or "13" in q else ""
    elif any(c in q for c in "79") or "11" in q or "13" in q:
        suff = "7"
    else:
        suff = ""
    return radice + suff


def riconosci_accordi(base_wav: Path, modello=None) -> list[Accordo]:
    """Accordi grezzi (BTC large_voca) con simboli già normalizzati."""
    from .vendor.btc.riconosci import carica_modello, riconosci_accordi as _btc

    modello = modello or carica_modello(PESI_BTC)
    righe = _btc(base_wav, PESI_BTC, modello=modello)
    return [Accordo(float(i), float(f), normalizza_simbolo(s)) for i, f, s in righe]


def pulisci_accordi(grezzi: list[Accordo], ritmo: Ritmo) -> list[Accordo]:
    """Aggancia gli inizi al beat più vicino, fonde gli accordi più corti di
    un beat col precedente e quelli uguali consecutivi."""
    if not grezzi or not ritmo.beats:
        return list(grezzi)
    beats = sorted(ritmo.beats)
    durata_beat = 60.0 / ritmo.bpm if ritmo.bpm > 0 else 0.0

    def aggancia(t: float) -> float:
        i = bisect.bisect_left(beats, t)
        candidati = beats[max(0, i - 1):i + 1]
        return min(candidati, key=lambda b: abs(b - t))

    # accordi corti: eliminati (li assorbe il vicino); il primo, se corto, cede l'inizio al successivo
    tenuti: list[Accordo] = []
    inizio_primo = None
    for a in grezzi:
        if a.fine - a.inizio < durata_beat - 1e-9:
            if not tenuti and inizio_primo is None:
                inizio_primo = a.inizio
            continue
        tenuti.append(Accordo(a.inizio, a.fine, a.simbolo))
    if not tenuti:
        tenuti = [max(grezzi, key=lambda a: a.fine - a.inizio)]
        tenuti = [Accordo(tenuti[0].inizio, grezzi[-1].fine, tenuti[0].simbolo)]
    elif inizio_primo is not None:
        tenuti[0].inizio = inizio_primo

    # aggancio; se due inizi cadono sullo stesso beat vince l'ultimo
    snap: list[Accordo] = []
    for a in tenuti:
        s = aggancia(a.inizio)
        if snap and abs(snap[-1].inizio - s) < 1e-9:
            snap.pop()
        snap.append(Accordo(s, a.fine, a.simbolo))

    fine_ultimo = aggancia(grezzi[-1].fine)
    if fine_ultimo <= snap[-1].inizio:
        fine_ultimo = grezzi[-1].fine
    lista = snap
    while True:
        # fine di ciascuno = inizio del successivo; uguali consecutivi fusi
        fusi: list[Accordo] = []
        for a in lista:
            if fusi and fusi[-1].simbolo == a.simbolo:
                continue
            fusi.append(Accordo(a.inizio, a.fine, a.simbolo))
        for a, b in zip(fusi[:-1], fusi[1:]):
            a.fine = b.inizio
        fusi[-1].fine = fine_ultimo
        # dopo l'aggancio un accordo può essere sceso sotto un beat: fonderlo
        corti = [k for k, a in enumerate(fusi)
                 if len(fusi) > 1 and a.fine - a.inizio < durata_beat - 1e-9]
        if not corti:
            return fusi
        k = corti[0]
        if k == 0:
            fusi[1].inizio = fusi[0].inizio
        del fusi[k]
        lista = fusi
