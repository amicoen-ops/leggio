"""Spartito: la melodia cantata come MusicXML trasportato per lo strumento scelto.

Chiave di violino, armatura e metro, tempo, sillabe sotto le note e simboli
d'accordo sopra. La leggibilità viene prima di tutto: durate non scrivibili
si dividono con legature, le note si scrivono con la grafia della tonalità."""
from __future__ import annotations

from fractions import Fraction

import music21
from music21 import harmony, key, metadata, meter, note, stream, tempo, tie

from .armonia import (STRUMENTI, _BEMOLLI, _DIESIS, _usa_bemolli,
                      tonalita_scritta, trasporta)
from .melodia import battute, quantizza, tempo_in_unita, unita_per_beat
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


def _altezza(midi: int, bemolli: bool) -> music21.pitch.Pitch:
    """Altezza con la grafia della tonalità (bemolli o diesis)."""
    nome = (_BEMOLLI if bemolli else _DIESIS)[midi % 12]
    return music21.pitch.Pitch(_nome_m21(nome) + str(midi // 12 - 1))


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


def _spezza(inizio: Fraction, durata: Fraction) -> list[Fraction]:
    """Divide una durata (in quarti) in note scrivibili, allineate alla posizione."""
    pezzi = []
    while durata > 0:
        for d in _DURATE:
            if d <= durata and inizio % d == 0:
                pezzi.append(d)
                inizio += d
                durata -= d
                break
        else:
            raise ValueError(f"Durata non scrivibile: {durata} quarti a {inizio}")
    return pezzi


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
    bemolli = _usa_bemolli(dest)
    metro = song.ritmo.metro if song.ritmo.metro in (3, 4, 6) else 4
    u = unita_per_beat(griglia, metro)
    lung = u * metro
    quarti_beat = Fraction(1, 2) if metro == 6 else Fraction(1)
    ql_unita = quarti_beat / u
    bar_ql = quarti_beat * metro

    note_q = quantizza(song.note, song.ritmo, griglia)
    ottava = 0
    if strumento in _STRUMENTI_CON_OTTAVA:
        ottava = ottava_per_sax([n.midi + semitoni for n in note_q if n.midi is not None])
    delta = semitoni + 12 * ottava

    levare = sum(n.durata for n in note_q if n.battuta == 0)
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
    punti: list[tuple[int, stream.Measure, Fraction]] = []   # (unità, misura, offset)
    pezzi_nota: list[tuple[note.Note, bool]] = []            # (nota, legata alla successiva)
    indice = 0
    for gruppo in battute(note_q):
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
        offset = Fraction(0)
        for n in gruppo:
            nel_battito = Fraction(n.pos) * ql_unita + (bar_ql - ql_levare if numero == 0 else 0)
            inizio_nota = offset
            pezzi = _spezza(nel_battito, ql_unita * n.durata)
            for j, d in enumerate(pezzi):
                if n.midi is None:
                    el = note.Rest(quarterLength=float(d))
                else:
                    el = note.Note(quarterLength=float(d))
                    el.pitch = _altezza(n.midi + delta, bemolli)
                    if j == 0 and indice in sillabe:
                        el.addLyric(" ".join(sillabe[indice]), applyRaw=True)   # testo tale e quale
                    pezzi_nota.append((el, j < len(pezzi) - 1 or n.legata))
                m.insert(float(offset), el)
                punti.append((assoluta(n) + int((offset - inizio_nota) / ql_unita), m, offset))
                offset += d
            indice += 1
        parte.append(m)

    # legature: inizio / continuazione / fine fra pezzi consecutivi
    for k, (el, verso_dopo) in enumerate(pezzi_nota):
        da_prima = k > 0 and pezzi_nota[k - 1][1]
        if verso_dopo or da_prima:
            el.tie = tie.Tie("continue" if verso_dopo and da_prima else
                             "start" if verso_dopo else "stop")

    # accordi: ognuno sul pezzo (nota o pausa) più vicino al suo tempo
    if punti:
        fine_unita = assoluta(note_q[-1]) + note_q[-1].durata
        precedente = None
        scelti: dict[int, str] = {}
        for a in song.accordi:
            if a.simbolo == "N" or a.simbolo == precedente:
                continue
            precedente = a.simbolo
            x = tempo_in_unita(a.inizio, song.ritmo, griglia)
            if not (punti[0][0] - u <= x <= fine_unita + u):
                continue
            k = min(range(len(punti)), key=lambda k: (abs(punti[k][0] - x), k))
            scelti[k] = trasporta(a.simbolo, semitoni, dest)
        for k, simbolo in scelti.items():
            _, m, off = punti[k]
            m.insert(float(off), _segno_accordo(simbolo))

    partitura = stream.Score()
    partitura.metadata = metadata.Metadata()
    partitura.metadata.title = song.titolo
    partitura.metadata.composer = song.artista
    partitura.insert(0, parte)
    return music21.musicxml.m21ToXml.GeneralObjectExporter(partitura).parse().decode("utf-8")
