"""Testo con tempi per parola: trascrizione, allineamento del testo incollato, righe."""
from __future__ import annotations

import contextlib
import io
import logging
import os
import warnings
from pathlib import Path

import numpy as np
import soundfile as sf

from leggio.modello import Parola

PAUSA_NUOVA_RIGA = 0.8      # s: una pausa così lunga apre una nuova riga
MAX_PAROLE_RIGA = 9
PROB_MINIMA = 0.3           # sotto questa probabilità la parola è scartata
LOGPROB_MINIMA = -1.0       # segmenti sotto: decodifica fallita a ogni temperatura
SOGLIA_DBFS = -45.0         # sotto questo livello la voce separata è "silenzio"
FINESTRA_RMS = 0.05         # s
QUOTA_UDIBILE = 0.25        # parte della parola che deve stare sopra SOGLIA_DBFS
DURATA_MAX_PAROLA = 1.5     # s: oltre, l'allineamento ha assorbito una pausa
UNIONE_REGIONI = 1.0        # s: tratti cantati separati da meno di cosi' diventano uno
MARGINE_REGIONE = 0.25      # s: aggiunti prima e dopo ogni tratto cantato
DURATA_MIN_REGIONE = 0.3    # s: tratti cantati piu' corti (dopo l'unione) scartati
SEGMENTI_LINGUA = 3         # finestre di 30 s di canto usate per riconoscere la lingua

# Frasi che Whisper inventa su audio senza parole (titoli di coda di video,
# sottotitoli, "Music"): un segmento che dice solo questo, o senza lettere ("♪"),
# viene scartato.
FRASI_INVENTATE = frozenset({
    "", "music", "musica", "we'll be right back", "thank you", "thank you very much",
    "thanks for watching", "thank you for watching", "please subscribe", "like and subscribe",
    "grazie", "grazie a tutti", "grazie per la visione", "grazie per l'attenzione",
})
INIZI_INVENTATI = ("transcription by", "subtitles by", "sottotitoli", "iscriviti")

_log = logging.getLogger("leggio.testo")
_CARTELLA_MODELLI = Path(__file__).resolve().parent.parent / "modelli" / "whisper"
_modelli_whisper: dict[str, object] = {}
_modelli_stable: dict[str, object] = {}


def _percorso_modello(nome: str) -> str:
    locale = _CARTELLA_MODELLI / nome
    return str(locale) if locale.is_dir() else nome  # altrimenti scarica da Hugging Face


def _whisper(nome: str):
    """Carica il modello una sola volta per processo."""
    if nome not in _modelli_whisper:
        from faster_whisper import WhisperModel
        _modelli_whisper[nome] = WhisperModel(
            _percorso_modello(nome), device="cpu", compute_type="int8",
            cpu_threads=max(1, os.cpu_count() or 1))
    return _modelli_whisper[nome]


def _stable(nome: str):
    if nome not in _modelli_stable:
        import stable_whisper
        _modelli_stable[nome] = stable_whisper.load_faster_whisper(
            _percorso_modello(nome), device="cpu", compute_type="int8")
    return _modelli_stable[nome]


def rms_db_a_finestre(y: np.ndarray, sr: int, finestra: float = FINESTRA_RMS) -> np.ndarray:
    """Livello RMS in dBFS per finestre consecutive (mono, valori in [-1, 1])."""
    n = max(1, int(round(finestra * sr)))
    quante = max(1, int(np.ceil(len(y) / n)))
    pieno = np.zeros(quante * n)
    pieno[:len(y)] = y
    quadrati = (pieno ** 2).reshape(quante, n)
    # l'ultima finestra e' divisa per la sua lunghezza reale, non per n
    lunghezze = np.full(quante, n, dtype=float)
    lunghezze[-1] = max(1, len(y) - (quante - 1) * n)
    rms = np.sqrt(quadrati.sum(axis=1) / lunghezze)
    return 20 * np.log10(rms + 1e-10)


def parola_udibile(rms_db: np.ndarray, inizio: float, fine: float,
                   soglia_db: float = SOGLIA_DBFS, finestra: float = FINESTRA_RMS,
                   quota: float = QUOTA_UDIBILE) -> bool:
    """Vero se almeno `quota` della durata della parola è a `soglia_db` o sopra.
    Non si chiede la maggioranza perché Whisper, sul canto, fa spesso partire la
    parola nel silenzio prima dell'attacco. Una parola fuori dall'audio o più corta
    di una finestra usa la finestra d'inizio."""
    a = int(inizio / finestra)
    b = max(a + 1, int(np.ceil(fine / finestra)))
    tratto = rms_db[a:b]
    if len(tratto) == 0:
        return False
    return float(np.mean(tratto >= soglia_db)) >= quota


def regioni_cantate(rms_db: np.ndarray, soglia_db: float = SOGLIA_DBFS,
                    finestra: float = FINESTRA_RMS, unione: float = UNIONE_REGIONI,
                    margine: float = MARGINE_REGIONE,
                    durata_minima: float = DURATA_MIN_REGIONE) -> list[tuple[float, float]]:
    """Tratti (inizio, fine) in secondi dove la voce separata è sopra `soglia_db`.

    Tratti separati da meno di `unione` s diventano uno; quelli più corti di
    `durata_minima` (dopo l'unione) sono scartati; ogni tratto è allargato di
    `margine` s per lato (senza uscire dall'audio) e i tratti che si toccano sono uniti."""
    attivo = np.asarray(rms_db) >= soglia_db
    durata = len(attivo) * finestra
    bordi = np.diff(np.concatenate([[0], attivo.astype(np.int8), [0]]))
    inizi, fini = np.flatnonzero(bordi == 1), np.flatnonzero(bordi == -1)
    uniti: list[list[float]] = []
    for a, b in zip(inizi * finestra, fini * finestra):
        if uniti and a - uniti[-1][1] < unione:
            uniti[-1][1] = b
        else:
            uniti.append([a, b])
    regioni: list[tuple[float, float]] = []
    for a, b in uniti:
        if b - a < durata_minima:
            continue
        a, b = max(0.0, a - margine), min(durata, b + margine)
        if regioni and a <= regioni[-1][1]:
            regioni[-1] = (regioni[-1][0], b)
        else:
            regioni.append((a, b))
    return [(round(a, 3), round(b, 3)) for a, b in regioni]


def segmento_valido(testo: str, logprob_media: float) -> bool:
    """Falso se il segmento è una frase inventata o se Whisper non è riuscito a
    decodificarlo bene a nessuna temperatura (logprob media < -1, la sua stessa
    soglia): in quel caso il testo è estratto a caso e cambia da un'esecuzione all'altra."""
    return logprob_media >= LOGPROB_MINIMA and not frase_inventata(testo)


def frase_inventata(testo: str) -> bool:
    """Vero se il segmento è solo una delle frasi che Whisper inventa sul non parlato."""
    t = " ".join("".join(c if c.isalnum() or c in "'\u2019 " else " " for c in testo.lower())
                 .replace("\u2019", "'").split())
    return t in FRASI_INVENTATE or t.startswith(INIZI_INVENTATI)


def unisci_elisioni(grezze: list[tuple[str, float, float, float]]
                    ) -> list[tuple[str, float, float, float]]:
    """Unisce le elisioni spezzate da Whisper ("l" + "'ultimo", "dell'" + "anima").
    Ogni voce e' (testo grezzo, inizio, fine, probabilita'); il testo grezzo ha lo
    spazio iniziale se la parola e' staccata dalla precedente. Ritorna voci con il
    testo senza spazi ai bordi, fine estesa e probabilita' minima."""
    out: list[tuple[str, float, float, float]] = []
    for testo, inizio, fine, prob in grezze:
        attaccata = not testo.startswith(" ") and out
        if attaccata and (testo[:1] in "'\u2019" or out[-1][0][-1:] in "'\u2019"):
            t, i, _, p = out[-1]
            out[-1] = (t + testo, i, fine, min(p, prob))
        else:
            out.append((testo.strip(), inizio, fine, prob))
    return out


def _carica_mono(wav: Path) -> tuple[np.ndarray, int]:
    y, sr = sf.read(str(wav), dtype="float32", always_2d=True)
    return y.mean(axis=1), sr


def trascrivi(voce_wav: Path, lingua: str | None = None,
              modello: str = "large-v3-turbo") -> list[Parola]:
    """Trascrive la voce separata con tempi per parola.

    Whisper ascolta solo i tratti in cui la voce separata è sopra -45 dBFS
    (`regioni_cantate`), ognuno decodificato a sé: niente testo inventato sugli
    strumentali e nessuna finestra di 30 s che mescola silenzio e canto (lì Whisper
    perde la strofa e scrive frasi fatte). Il VAD di Whisper (Silero) non si usa:
    sul canto riconosce poco. Scarta i segmenti non validi (`segmento_valido`:
    frasi inventate o decodifica fallita), le parole con probabilità < 0,3 e
    quelle dove la voce è sotto -45 dBFS per più di tre quarti della durata."""
    voce_wav = Path(voce_wav)
    y, sr = _carica_mono(voce_wav)
    rms = rms_db_a_finestre(y, sr)
    regioni = regioni_cantate(rms)
    if not regioni:
        return []
    segmenti, _ = _whisper(modello).transcribe(
        str(voce_wav), language=lingua, word_timestamps=True, vad_filter=False,
        clip_timestamps=[t for r in regioni for t in r], condition_on_previous_text=False)
    grezze = [(w.word, float(w.start), float(w.end), float(w.probability))
              for seg in segmenti if segmento_valido(seg.text, seg.avg_logprob)
              for w in (seg.words or [])]
    parole: list[Parola] = []
    for testo, inizio, fine, prob in unisci_elisioni(grezze):
        if not testo or prob < PROB_MINIMA or not parola_udibile(rms, inizio, fine):
            continue
        parole.append(Parola(testo, inizio, fine))
    return parole


def _alnum(testo: str) -> int:
    return sum(c.isalnum() for c in testo)


def calcola_a_capo(righe: list[str], parole: list[Parola]) -> list[int]:
    """Indici delle parole da cui parte una nuova riga, per le righe incollate.

    Si confrontano i caratteri alfanumerici cumulati delle righe con quelli delle
    parole allineate, cosi' trattini isolati, punteggiatura, apostrofi e parole
    unite o divise dall'allineatore non cambiano il risultato. Se una parola
    attraversa il confine fra due righe, l'a capo va all'inizio della parola piu'
    vicina. I segni senza lettere in coda a una riga ("...") restano con lei, quelli a inizio riga ("- Oh") vanno con la successiva."""
    if len(righe) < 2 or len(parole) < 2:
        return []
    inizi = np.concatenate([[0], np.cumsum([_alnum(p.testo) for p in parole])])[:-1]
    risultato: list[int] = []
    cumulo = 0
    for r in righe[:-1]:
        cumulo += _alnum(r)
        dist = np.abs(inizi - cumulo)
        legami = np.flatnonzero(dist == dist.min())
        # a parita' (parole senza lettere): i segni in coda alla riga restano con lei
        in_coda = 0
        for t in reversed(r.split()):
            if _alnum(t):
                break
            in_coda += 1
        i = int(legami[min(in_coda, len(legami) - 1)])
        if 0 < i < len(parole) and (not risultato or i > risultato[-1]):
            risultato.append(i)
    if len(risultato) != len(righe) - 1:
        _log.warning("Righe del testo incollato non tutte ritrovate nell'audio "
                     "allineato: %d a capo su %d.", len(risultato), len(righe) - 1)
    return risultato


def a_16k(y: np.ndarray, sr: int) -> np.ndarray:
    """Audio mono ricampionato a 16 kHz (float32), come lo vuole Whisper."""
    from math import gcd

    from scipy.signal import resample_poly
    k = gcd(16000, sr)
    return resample_poly(y, 16000 // k, sr // k).astype(np.float32)


def carica_16k(voce_wav: Path) -> np.ndarray:
    """Legge la voce in mono a 16 kHz."""
    return a_16k(*_carica_mono(Path(voce_wav)))


def lingua_cantata(voce_wav: Path, modello: str = "large-v3-turbo") -> str:
    """Lingua del canto secondo Whisper, ascoltando solo i tratti cantati
    (`regioni_cantate`, al più 90 s): l'allineatore la vuole esplicita."""
    y, sr = _carica_mono(Path(voce_wav))
    regioni = regioni_cantate(rms_db_a_finestre(y, sr)) or [(0.0, len(y) / sr)]
    cantato = np.concatenate([y[int(a * sr):int(b * sr)] for a, b in regioni])
    audio16 = a_16k(cantato[:SEGMENTI_LINGUA * 30 * sr], sr)
    lingua, prob, _ = _stable(modello).detect_language(
        audio16, language_detection_segments=SEGMENTI_LINGUA)
    _log.info("Lingua del canto: %s (probabilità %.2f).", lingua, prob)
    return lingua


def _allinea_zitto(modello: str, audio, testo: str, lingua: str, **opzioni):
    """stable-ts `align` senza barre d'avanzamento né avvisi sullo schermo: la barra
    «Adjustment» ignora `verbose` e gli avvisi «Failed to align» sono attesi (le righe
    perse le ritrova `testo_online.controlla_righe`)."""
    with warnings.catch_warnings(), contextlib.redirect_stderr(io.StringIO()):
        warnings.simplefilter("ignore")
        return _stable(modello).align(audio, testo, language=lingua, verbose=None, **opzioni)


def _parole_allineate(risultato, inizio: float = 0.0) -> list[tuple[Parola, float]]:
    """Parole (con fine limitata a 1,5 s dall'inizio) e probabilità da un risultato stable-ts."""
    out: list[tuple[Parola, float]] = []
    for seg in risultato.segments:
        for w in seg.words:
            t = w.word.strip()
            if t:
                a = inizio + float(w.start)
                b = inizio + float(min(w.end, w.start + DURATA_MAX_PAROLA))
                out.append((Parola(t, round(a, 3), round(b, 3)), float(getattr(w, "probability", 0.0))))
    return out


def allinea_tratto(audio16: np.ndarray, inizio: float, fine: float, riga: str, lingua: str,
                   modello: str = "large-v3-turbo") -> tuple[list[Parola], float]:
    """Allinea una sola riga nel tratto [inizio, fine] s della voce (mono, 16 kHz).
    Ritorna le parole (tempi assoluti) e la probabilità media delle parole: bassa
    (sotto 0,3 circa) quando la riga non si sente nel tratto."""
    pezzo = audio16[int(max(0.0, inizio) * 16000):int(fine * 16000)]
    if not riga.split() or len(pezzo) < 1600:
        return [], 0.0
    risultato = _allinea_zitto(modello, pezzo, " ".join(riga.split()), lingua)
    coppie = _parole_allineate(risultato, max(0.0, inizio))
    if not coppie:
        return [], 0.0
    return [p for p, _ in coppie], float(np.mean([q for _, q in coppie]))


def allinea_con_righe(voce_wav: Path, testo: str, lingua: str | None = None,
                      modello: str = "large-v3-turbo") -> tuple[list[Parola], list[int]]:
    """Allinea il testo incollato alla voce. Ritorna (parole, a_capo), dove a_capo
    contiene gli indici delle parole da cui parte una nuova riga (righe vuote ignorate).
    Senza `lingua` la si riconosce dal canto (`lingua_cantata`).

    Limiti noti: l'allineamento forza il testo nell'audio anche se non corrisponde a
    ciò che si sente, senza alcun avviso. Dopo una pausa stable-ts allunga la parola
    vicina: la fine di ogni parola è quindi limitata a 1,5 s dall'inizio."""
    righe = [r.split() for r in testo.splitlines()]
    righe = [r for r in righe if r]
    if not righe:
        return [], []
    pulito = "\n".join(" ".join(r) for r in righe)
    lingua = lingua or lingua_cantata(voce_wav, modello)
    # audio già decodificato: con un percorso stable-ts chiamerebbe il programma ffmpeg
    risultato = _allinea_zitto(modello, carica_16k(voce_wav), pulito, lingua, original_split=True)
    parole = [p for p, _ in _parole_allineate(risultato)]
    a_capo = calcola_a_capo([" ".join(r) for r in righe], parole)
    return parole, a_capo


def allinea(voce_wav: Path, testo: str, lingua: str | None = None) -> list[Parola]:
    """Come `allinea_con_righe`, ma ritorna solo le parole."""
    return allinea_con_righe(voce_wav, testo, lingua)[0]


def in_righe(parole: list[Parola], a_capo: list[int] | None = None) -> list[list[Parola]]:
    """Divide le parole in righe da mostrare. Nuova riga se la pausa dalla parola
    precedente è >= 0,8 s, se la riga ha già 9 parole, o se l'indice è in `a_capo`
    (una nuova riga parte dalla parola i)."""
    inizi = {i for i in (a_capo or []) if 0 < i < len(parole)}
    righe: list[list[Parola]] = []
    for i, p in enumerate(parole):
        nuova = (not righe or i in inizi or len(righe[-1]) >= MAX_PAROLE_RIGA
                 or p.inizio - parole[i - 1].fine >= PAUSA_NUOVA_RIGA)
        if nuova:
            righe.append([])
        righe[-1].append(p)
    return righe
