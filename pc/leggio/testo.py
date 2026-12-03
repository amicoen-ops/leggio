"""Testo con tempi per parola: trascrizione, allineamento del testo incollato, righe."""
from __future__ import annotations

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
    out = np.empty(quante)
    for i in range(quante):
        pezzo = y[i * n:(i + 1) * n]
        rms = float(np.sqrt(np.mean(pezzo ** 2))) if len(pezzo) else 0.0
        out[i] = 20 * np.log10(rms + 1e-10)
    return out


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
    parole: list[Parola] = []
    for seg in segmenti:
        for w in seg.words or []:
            testo = w.word.strip()
            if not testo or w.probability < PROB_MINIMA:
                continue
            if not parola_udibile(rms, w.start, w.end):
                continue
            parole.append(Parola(testo, float(w.start), float(w.end)))
    return parole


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
    a_capo: list[int] = []
    totale = 0
    for r in righe[:-1]:
        totale += len(r)
        a_capo.append(totale)
    if len(parole) != sum(len(r) for r in righe):
        a_capo = []  # il conteggio non torna: meglio righe da pause che righe sbagliate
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
