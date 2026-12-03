"""Testo con tempi per parola: trascrizione, allineamento del testo incollato, righe."""
from __future__ import annotations

import logging
from pathlib import Path

import numpy as np
import soundfile as sf

from leggio.modello import Parola

PAUSA_NUOVA_RIGA = 0.8      # s: una pausa così lunga apre una nuova riga
MAX_PAROLE_RIGA = 9
PROB_MINIMA = 0.3           # sotto questa probabilità la parola è scartata
SOGLIA_DBFS = -45.0         # sotto questo livello la voce separata è "silenzio"
FINESTRA_RMS = 0.05         # s
DURATA_MAX_PAROLA = 1.5     # s: oltre, l'allineamento ha assorbito una pausa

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
            _percorso_modello(nome), device="cpu", compute_type="int8", cpu_threads=4)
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
                   soglia_db: float = SOGLIA_DBFS, finestra: float = FINESTRA_RMS) -> bool:
    """Vero se la mediana del livello sulla durata della parola è almeno `soglia_db`.
    Una parola fuori dall'audio o più corta di una finestra usa la finestra d'inizio."""
    a = int(inizio / finestra)
    b = max(a + 1, int(np.ceil(fine / finestra)))
    tratto = rms_db[a:b]
    if len(tratto) == 0:
        return False
    return float(np.median(tratto)) >= soglia_db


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

    Il VAD è sempre acceso (senza, Whisper inventa testo sugli strumentali).
    Scarta le parole con probabilità < 0,3 e quelle dove la voce è sotto -45 dBFS."""
    voce_wav = Path(voce_wav)
    segmenti, _ = _whisper(modello).transcribe(
        str(voce_wav), language=lingua, word_timestamps=True,
        vad_filter=True, condition_on_previous_text=False)
    y, sr = _carica_mono(voce_wav)
    rms = rms_db_a_finestre(y, sr)
    grezze = [(w.word, float(w.start), float(w.end), float(w.probability))
              for seg in segmenti for w in (seg.words or [])]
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


def allinea_con_righe(voce_wav: Path, testo: str, lingua: str | None = None,
                      modello: str = "large-v3-turbo") -> tuple[list[Parola], list[int]]:
    """Allinea il testo incollato alla voce. Ritorna (parole, a_capo), dove a_capo
    contiene gli indici delle parole da cui parte una nuova riga (righe vuote ignorate).

    Limiti noti: l'allineamento forza il testo nell'audio anche se non corrisponde a
    ciò che si sente, senza alcun avviso. Dopo una pausa stable-ts allunga la parola
    vicina: la fine di ogni parola è quindi limitata a 1,5 s dall'inizio."""
    righe = [r.split() for r in testo.splitlines()]
    righe = [r for r in righe if r]
    if not righe:
        return [], []
    pulito = "\n".join(" ".join(r) for r in righe)
    risultato = _stable(modello).align(str(voce_wav), pulito, language=lingua,
                                       original_split=True)
    parole: list[Parola] = []
    for seg in risultato.segments:
        for w in seg.words:
            t = w.word.strip()
            if t:
                parole.append(Parola(t, float(w.start),
                                     float(min(w.end, w.start + DURATA_MAX_PAROLA))))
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
