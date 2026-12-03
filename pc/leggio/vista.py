"""Vista di una canzone per uno strumento: accordi trasposti e testo con i tempi."""
from .armonia import STRUMENTI, in_doremi, tonalita_scritta, trasporta
from .modello import Song
from .ukulele import diagramma


def vista(song: Song, strumento: str, doremi: bool = False) -> dict:
    """Dati per la pagina Suona. Gli accordi sono trasposti per `strumento`;
    "N" (nessun accordo) non compare. Ogni riga ha `inizio` e `fine` in secondi:
    una riga strumentale va dalla fine della riga prima all'inizio della prossima
    riga con parole (o alla fine della canzone)."""
    semitoni = STRUMENTI[strumento]
    dest = tonalita_scritta(song.tonalita, semitoni)
    anglo: set[str] = set()

    def simbolo(s: str) -> str | None:
        t = trasporta(s, semitoni, dest)
        if t == "N":
            return None
        anglo.add(t)
        return t

    def mostra(t: str | None) -> str | None:
        return in_doremi(t) if (t is not None and doremi) else t

    righe = []
    for r in song.righe:
        parole = [{"testo": p.testo, "inizio": p.inizio, "fine": p.fine,
                   "accordo": mostra(simbolo(r.accordi[i])) if i in r.accordi else None}
                  for i, p in enumerate(r.parole)]
        strum = [mostra(t) for t in map(simbolo, r.strumentale) if t is not None]
        righe.append({"parole": parole, "strumentale": strum,
                      "inizio": parole[0]["inizio"] if parole else None,
                      "fine": parole[-1]["fine"] if parole else None})

    precedente = 0.0
    for i, riga in enumerate(righe):
        if riga["inizio"] is None:
            riga["inizio"] = precedente
            riga["fine"] = next((x["inizio"] for x in righe[i + 1:] if x["parole"]),
                                song.durata)
        precedente = riga["fine"]

    accordi = []
    for a in song.accordi:
        t = simbolo(a.simbolo)
        if t is not None:
            accordi.append({"inizio": a.inizio, "fine": a.fine, "simbolo": mostra(t)})

    out = {"strumento": strumento, "tonalita": dest, "righe": righe, "accordi": accordi}
    if strumento == "ukulele":
        out["ukulele"] = {mostra(t): diagramma(t) for t in sorted(anglo)
                          if diagramma(t) is not None}
    return out
