"""Spartito: la melodia cantata come MusicXML trasportato per lo strumento scelto.

Chiave di violino, armatura e metro, tempo, sillabe sotto le note e simboli
d'accordo sopra. La leggibilità viene prima di tutto: durate non scrivibili
si dividono con legature, le note si scrivono con la grafia della tonalità."""
from __future__ import annotations

from fractions import Fraction

import music21
from music21 import harmony, key, metadata, meter, note, stream, tempo, tie

from .armonia import (STRUMENTI, _BEMOLLI, _DIESIS, _analizza_tonalita, _usa_bemolli,
                      tonalita_scritta, trasporta)
from .melodia import _arrotonda, _in_beat, battute, quantizza, tempo_in_unita, unita_per_beat
from .modello import NotaQ, Song

REGISTRO_SAX = (58, 89)     # estensione comoda scritta per i sax
_STRUMENTI_CON_OTTAVA = ("sib", "mib")

# durate scrivibili con una sola nota (in quarti), dalla più lunga
_DURATE = [Fraction(4), Fraction(3), Fraction(2), Fraction(3, 2), Fraction(1),
           Fraction(3, 4), Fraction(1, 2), Fraction(1, 4)]

_KIND = {"": "major", "m": "minor", "7": "dominant-seventh", "maj7": "major-seventh",
         "m7": "minor-seventh", "sus2": "suspended-second", "sus4": "suspended-fourth",
         "dim": "diminished", "aug": "augmented"}


def ottava_per_sax(midi_scritti: list[int]) -> int:
    """Spostamento in ottave (-2...+2) che porta più note possibile in 58-89.

    A parità vince lo spostamento più vicino a 0. Pura."""
    lo, hi = REGISTRO_SAX
    migliore, voto = 0, None
    for s in sorted(range(-2, 3), key=lambda s: (abs(s), s)):
        dentro = sum(lo <= m + 12 * s <= hi for m in midi_scritti)
        if voto is None or dentro > voto:
            migliore, voto = s, dentro
    return migliore


def _nome_m21(nome: str) -> str:
    """Nome anglo (Bb, F#) -> nome music21 (B-, F#)."""
    return nome.replace("b", "-")


_LETTERE = "CDEFGAB"
_NATURALI = [0, 2, 4, 5, 7, 9, 11]


def _altezza(midi: int, tonalita: str) -> music21.pitch.Pitch:
    """Altezza con la grafia della tonalità scritta.

    Bemolli o diesis secondo la tonalità; in minore la sensibile alzata si scrive
    come settimo grado diesis (B# in Do# minore, non Do); nelle tonalità a sei
    bemolli il Si si scrive Do bemolle."""
    pc_tonica, minore, _ = _analizza_tonalita(tonalita)
    bemolli = _usa_bemolli(tonalita)
    pc = midi % 12
    lettera = None
    if minore and pc == (pc_tonica - 1) % 12:
        lettera = (_lettera_tonica(tonalita) - 1) % 7
    elif bemolli and pc == 11 and (pc_tonica + (3 if minore else 0)) % 12 == 6:
        lettera = 0                                  # Do bemolle
    if lettera is None:
        nome = (_BEMOLLI if bemolli else _DIESIS)[pc]
        lettera, alter = _LETTERE.index(nome[0]), nome[1:].replace("b", "-")
    else:
        d = (pc - _NATURALI[lettera] + 6) % 12 - 6
        alter = "#" * d if d > 0 else "-" * -d
    naturale = midi - ((pc - _NATURALI[lettera] + 6) % 12 - 6)
    return music21.pitch.Pitch(f"{_LETTERE[lettera]}{alter}{naturale // 12 - 1}")


def _lettera_tonica(tonalita: str) -> int:
    return _LETTERE.index(tonalita[0])


def _tonalita_m21(tonalita: str) -> key.Key:
    minore = tonalita.endswith("m")
    tonica = _nome_m21(tonalita[:-1] if minore else tonalita)
    return key.Key(tonica.lower() if minore else tonica, "minor" if minore else "major")


def _segno_accordo(simbolo: str) -> harmony.ChordSymbol:
    """ChordSymbol music21 da un simbolo anglo già trasportato (basso compreso)."""
    radice_str = simbolo[:2] if len(simbolo) > 1 and simbolo[1] in "#b" else simbolo[:1]
    resto = simbolo[len(radice_str):]
    qualita, _, basso = resto.partition("/")
    kind = _KIND.get(qualita)
    if kind is None:
        h = harmony.ChordSymbol(_nome_m21(simbolo))
    else:
        h = harmony.ChordSymbol(root=_nome_m21(radice_str), kind=kind,
                                bass=_nome_m21(basso) if basso else None)
    return h


def _spezza(inizio: Fraction, durata: Fraction, metro: int) -> list[Fraction]:
    """Divide una durata (quarti, da `inizio` nella battuta) in note scrivibili.

    Mai oltre la stanghetta; in 4/4 non oltre la metà battuta (quarti 2) e in 6/8
    non oltre il secondo battito puntato (1,5), salvo partendo da 0. Le note
    puntate solo se partono su un battito. Altrimenti il valore semplice più
    lungo che non attraversa il confine forte."""
    barra = Fraction(3) if metro == 6 else Fraction(metro)
    meta = {4: Fraction(2), 6: Fraction(3, 2)}.get(metro)
    unita_punt = {Fraction(3): Fraction(1), Fraction(3, 2): Fraction(3, 2) if metro == 6 else Fraction(1),
                  Fraction(3, 4): Fraction(1, 2)}
    pezzi = []
    while durata > 0:
        if inizio == 0 or meta is None or inizio >= meta:
            limite = barra
        else:
            limite = meta
        massimo = min(durata, limite - inizio)
        for d in _DURATE:
            if d > massimo:
                continue
            if d in unita_punt:
                if inizio % unita_punt[d] != 0:
                    continue
            elif inizio % (min(d, Fraction(1, 2)) if d >= 1 else d) != 0:
                continue
            pezzi.append(d)
            inizio += d
            durata -= d
            break
        else:
            raise ValueError(f"Durata non scrivibile: {durata} quarti a {inizio}")
    return pezzi


def _metro_scritto(song: Song) -> int:
    return song.ritmo.metro if song.ritmo.metro in (3, 4, 6) else 4


def _scomponi(song: Song, griglia: int):
    """Scomposizione in misure condivisa da `musicxml` e `tempi_battute`.

    Restituisce (note_q, gruppi, u, lung, levare): `gruppi` sono le note per
    misura (levare = battuta 0 compreso), `u` le unità per battito, `lung` le
    unità per battuta, `levare` le unità del levare (0 se assente)."""
    metro = _metro_scritto(song)
    u = unita_per_beat(griglia, metro)
    note_q = quantizza(song.note, song.ritmo, griglia)
    levare = sum(n.durata for n in note_q if n.battuta == 0)
    return note_q, battute(note_q), u, u * metro, levare


def _tempo_da_beat(b: float, beats: list[float], bpm: float) -> float:
    """Inverso di `_in_beat`: posizione in battiti -> secondi, estrapolando col
    passo del primo/ultimo intervallo (o 60/bpm con un solo battito)."""
    n = len(beats)
    if n == 1:
        return beats[0] + b * 60.0 / bpm
    if b < 0:
        return beats[0] + b * (beats[1] - beats[0])
    if b > n - 1:
        return beats[-1] + (b - (n - 1)) * (beats[-1] - beats[-2])
    i = min(int(b), n - 2)
    return beats[i] + (b - i) * (beats[i + 1] - beats[i])


def tempi_battute(song: Song, griglia: int | None = None) -> list[dict]:
    """Una voce per misura del MusicXML, nello stesso ordine e con lo stesso numero:
    {"numero", "inizio", "fine", "quarti"} (secondi della canzone, durata in semiminime).

    Gli inizi seguono i battiti rilevati come `quantizza` (anche prima del primo
    battito, con tempi negativi). Oltre l'ultimo battito si estrapola col passo
    dell'ultimo intervallo fra battiti. Lista vuota (niente spartito) se non ci
    sono note o battiti, o se il metro non è 3, 4 o 6: lo spartito scriverebbe
    battute di lunghezza diversa da quelle della quantizzazione e il cursore
    andrebbe fuori tempo."""
    griglia = griglia or song.griglia
    if song.ritmo.metro not in (3, 4, 6) or not song.ritmo.beats:
        return []
    metro = _metro_scritto(song)
    note_q, gruppi, u, lung, levare = _scomponi(song, griglia)
    if not gruppi:
        return []
    r = song.ritmo
    d0 = r.downbeats[0] if r.downbeats else r.beats[0]
    k0 = _arrotonda(float(_in_beat(d0, r.beats, r.bpm)))
    quarti_beat = Fraction(1, 2) if metro == 6 else Fraction(1)
    ql_unita = quarti_beat / u

    def tempo(x: int) -> float:
        return float(_tempo_da_beat(x / u + k0, r.beats, r.bpm))

    voci = []
    for g in gruppi:
        numero = g[0].battuta
        x0 = -levare if numero == 0 else (numero - 1) * lung
        x1 = 0 if numero == 0 else x0 + lung
        voci.append({"numero": numero, "inizio": tempo(x0), "fine": tempo(x1),
                     "quarti": float(ql_unita * (x1 - x0))})
    return voci


def _ottava(song: Song, strumento: str, note_q: list[NotaQ]) -> tuple[int, bool]:
    """(ottava, automatica). Quella scelta a mano in `song.ottave` vince; altrimenti
    `ottava_per_sax` per Si♭ e Mi♭ e 0 per gli altri. L'ukulele usa quella di Concert."""
    chiave = "concert" if strumento == "ukulele" else strumento
    if chiave in song.ottave:
        return int(song.ottave[chiave]), False
    if strumento in _STRUMENTI_CON_OTTAVA:
        semitoni = STRUMENTI[strumento]
        return ottava_per_sax([n.midi + semitoni for n in note_q if n.midi is not None]), True
    return 0, True


def ottava_spartito(song: Song, strumento: str) -> dict:
    """Ottava dello spartito per lo strumento: {"ottava": int, "automatica": bool}."""
    note_q = quantizza(song.note, song.ritmo, song.griglia) if song.note else []
    ottava, automatica = _ottava(song, strumento, note_q)
    return {"ottava": ottava, "automatica": automatica}


def musicxml(song: Song, strumento: str, griglia: int | None = None) -> str:
    """Spartito MusicXML (stringa UTF-8) della melodia, trasportato per `strumento`.

    Armatura da `tonalita_scritta`; metro 4 -> 4/4, 3 -> 3/4, 6 -> 6/8 (ogni
    altro metro ricade su 4/4); il tempo è il BPM arrotondato (in 6/8 il
    riferimento è la croma, come nella quantizzazione). Il levare è un'anacrusi.
    Le note si spostano di STRUMENTI[strumento] semitoni, più l'ottava di
    `ottava_per_sax` solo per sib e mib. Ogni accordo (non "N", senza ripetizioni
    consecutive) va sulla nota o pausa più vicina; ogni parola sotto la nota
    sonora più vicina entro mezzo battito (due parole sulla stessa nota si
    uniscono con uno spazio; le altre si scartano)."""
    griglia = griglia or song.griglia
    semitoni = STRUMENTI[strumento]
    dest = tonalita_scritta(song.tonalita, semitoni)
    metro = _metro_scritto(song)
    note_q, gruppi, u, lung, levare = _scomponi(song, griglia)
    quarti_beat = Fraction(1, 2) if metro == 6 else Fraction(1)
    ql_unita = quarti_beat / u
    bar_ql = quarti_beat * metro

    ottava, _ = _ottava(song, strumento, note_q)
    delta = semitoni + 12 * ottava

    ql_levare = ql_unita * levare

    def assoluta(n: NotaQ) -> int:
        """Posizione in unità dal primo tempo forte (negativa nel levare)."""
        return (n.battuta - 1) * lung + n.pos if n.battuta >= 1 else n.pos - levare

    # inizi di nota (senza le continuazioni legate): bersagli di sillabe e accordi
    inizi_note: list[tuple[int, int]] = []     # (unità, indice in note_q)
    continua = False
    for i, n in enumerate(note_q):
        if n.midi is not None and not continua:
            inizi_note.append((assoluta(n), i))
        continua = n.midi is not None and n.legata

    sillabe: dict[int, list[str]] = {}
    for p in sorted(song.parole, key=lambda p: p.inizio):
        x = tempo_in_unita(p.inizio, song.ritmo, griglia)
        if not inizi_note:
            break
        d, _, i = min((abs(x - a), a, i) for a, i in inizi_note)
        if d <= u / 2:
            sillabe.setdefault(i, []).append(p.testo)

    parte = stream.Part()
    misure: list[tuple[int, int, stream.Measure]] = []       # (unità iniziale, lunghezza, misura)
    pezzi_nota: list[tuple[note.Note, bool]] = []            # (nota, legata alla successiva)
    indice = 0
    for gruppo in gruppi:
        numero = gruppo[0].battuta
        m = stream.Measure(number=numero)
        if not parte.elements:      # la prima misura porta chiave, armatura, metro, tempo
            m.insert(0, music21.clef.TrebleClef())
            m.insert(0, _tonalita_m21(dest))
            m.insert(0, meter.TimeSignature("6/8" if metro == 6 else f"{metro}/4"))
            m.insert(0, tempo.MetronomeMark(
                number=round(song.ritmo.bpm),
                referent=music21.duration.Duration(float(quarti_beat))))
        if numero == 0:
            m.paddingLeft = float(bar_ql - ql_levare)
            m.showNumber = stream.enums.ShowNumber.NEVER     # implicit="yes"
        offset = Fraction(0)
        for n in gruppo:
            nel_battito = Fraction(n.pos) * ql_unita + (bar_ql - ql_levare if numero == 0 else 0)
            pezzi = _spezza(nel_battito, ql_unita * n.durata, metro)
            for j, d in enumerate(pezzi):
                if n.midi is None:
                    el = note.Rest(quarterLength=float(d))
                else:
                    el = note.Note(quarterLength=float(d))
                    el.pitch = _altezza(n.midi + delta, dest)
                    if j == 0 and indice in sillabe:
                        el.addLyric(" ".join(sillabe[indice]), applyRaw=True)   # testo tale e quale
                    pezzi_nota.append((el, j < len(pezzi) - 1 or n.legata))
                m.insert(float(offset), el)
                offset += d
            indice += 1
        misure.append((assoluta(gruppo[0]), levare if numero == 0 else lung, m))
        parte.append(m)

    # legature: inizio / continuazione / fine fra pezzi consecutivi
    for k, (el, verso_dopo) in enumerate(pezzi_nota):
        da_prima = k > 0 and pezzi_nota[k - 1][1]
        if verso_dopo or da_prima:
            el.tie = tie.Tie("continue" if verso_dopo and da_prima else
                             "start" if verso_dopo else "stop")

    # accordi: ognuno sull'unità di griglia più vicina al suo tempo, nella sua misura
    # (anche a metà di una nota tenuta); sulla stessa unità vince l'ultimo
    if misure:
        primo = misure[0][0]
        fine_unita = misure[-1][0] + misure[-1][1]
        precedente = None
        scelti: dict[int, str] = {}
        for a in song.accordi:
            if a.simbolo == "N" or a.simbolo == precedente:
                continue
            precedente = a.simbolo
            x = _arrotonda(tempo_in_unita(a.inizio, song.ritmo, griglia))
            if not (primo - u <= x <= fine_unita + u):
                continue
            scelti[min(max(x, primo), fine_unita - 1)] = trasporta(a.simbolo, semitoni, dest)
        for x, simbolo in scelti.items():
            inizio_m, lungh, m = next(t for t in misure if t[0] <= x < t[0] + t[1])
            m.insert(float((x - inizio_m) * ql_unita), _segno_accordo(simbolo))

    partitura = stream.Score()
    partitura.metadata = metadata.Metadata()
    partitura.metadata.title = song.titolo
    partitura.metadata.composer = song.artista
    partitura.insert(0, parte)
    return music21.musicxml.m21ToXml.GeneralObjectExporter(partitura).parse().decode("utf-8")
