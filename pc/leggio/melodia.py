"""Melodia: altezza della voce (RMVPE), note e quantizzazione sulla griglia dei battiti.

La priorità è la leggibilità: una melodia semplice e suonabile vale più di una
trascrizione "esatta" piena di valori minuscoli e legature."""
from __future__ import annotations

import math
import warnings
from pathlib import Path

import numpy as np

from .modello import Nota, NotaQ, Ritmo

PASSO = 0.01                # s: un valore di f0 ogni 10 ms
SR_RMVPE = 16000
HOP_RMVPE = 160
SOGLIA_RMVPE = 0.03         # soglia interna di RMVPE per dire "non sonoro"

FINESTRA_OTTAVA = 0.30      # s: mediana mobile per la correzione di ottava
TOLLERANZA_OTTAVA = 1.0     # semitoni attorno a 12
FINESTRA_MEDIANA = 0.09     # s: mediana mobile per trovare i cambi di nota
SALTO_NOTA = 0.7            # semitoni: sotto questo scarto resta la stessa nota
DURATA_SALTO = 0.06         # s: per quanto deve durare lo scarto
NOTA_MINIMA = 0.09          # s: note più brevi scartate
BUCO_MASSIMO = 0.12         # s: buchi non sonori più brevi ricuciti
PASSAGGIO_MASSIMO = 0.20    # s: note di passaggio di una scivolata più brevi di così unite

PESI_RMVPE = Path(__file__).resolve().parent.parent / "modelli" / "rmvpe.pt"
_modelli: dict[str, object] = {}


# --- altezza ----------------------------------------------------------------

def _rmvpe():
    """Carica RMVPE una sola volta per processo."""
    if "rmvpe" not in _modelli:
        if not PESI_RMVPE.exists():
            from .audio import ErroreLeggio
            raise ErroreLeggio(f"Manca il file dei pesi di RMVPE ({PESI_RMVPE.name}): "
                               f"va messo nella cartella {PESI_RMVPE.parent}")
        from .vendor.rmvpe import RMVPE
        _modelli["rmvpe"] = RMVPE(str(PESI_RMVPE), hop_length=HOP_RMVPE)
    return _modelli["rmvpe"]


def altezza(voce_wav: Path) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Altezza della voce separata con RMVPE su CPU.

    Restituisce tempi (s), f0 (Hz, 0 = non sonoro) e confidenza (massimo della
    salienza, 0-1), un valore ogni 10 ms."""
    import soundfile as sf
    import torch
    import torch.nn.functional as F

    y, sr = sf.read(str(voce_wav), dtype="float32", always_2d=True)
    y = y.mean(axis=1)
    if sr != SR_RMVPE:
        import librosa
        y = librosa.resample(y, orig_sr=sr, target_sr=SR_RMVPE)
    m = _rmvpe()
    # come RMVPE.infer_from_audio, ma tenendo anche la salienza per la confidenza
    audio = torch.from_numpy(np.ascontiguousarray(y)).float().unsqueeze(0)
    n_frame = audio.shape[1] // HOP_RMVPE + 1
    t1 = audio.shape[1] + HOP_RMVPE
    pad = m.seg_length * ((t1 - 1) // m.seg_length + 1) - t1
    audio = F.pad(audio, (0, pad))
    with torch.no_grad():
        mel = m.mel_extractor(audio, center=True)
        nascosto = m.model(mel)[:, :n_frame]
        f0 = np.asarray(m.decode(nascosto, thred=SOGLIA_RMVPE), dtype=float).reshape(-1)
        conf = nascosto.max(dim=2)[0].squeeze(0).cpu().numpy().astype(float)
    t = np.arange(len(f0)) * PASSO
    return t, f0, conf


# --- segmentazione ----------------------------------------------------------

def _mediana_mobile(x: np.ndarray, n: int) -> np.ndarray:
    """Mediana mobile centrata su n valori, ignorando i nan (nan resta nan)."""
    if len(x) == 0:
        return x.copy()
    n = max(1, n)
    meta = n // 2
    imbottito = np.concatenate([np.full(meta, np.nan), x, np.full(n - 1 - meta, np.nan)])
    finestre = np.lib.stride_tricks.sliding_window_view(imbottito, n)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", RuntimeWarning)  # finestre tutte nan
        med = np.nanmedian(finestre, axis=1)
    med[np.isnan(x)] = np.nan
    return med


def correggi_ottave(semitoni: np.ndarray, passo: float = PASSO,
                    finestra: float = FINESTRA_OTTAVA) -> np.ndarray:
    """Riporta all'ottava giusta i frame lontani 12 (±1) semitoni dalla mediana
    mobile (300 ms, solo frame sonori). Pura: nan = non sonoro."""
    s = np.asarray(semitoni, dtype=float)
    med = _mediana_mobile(s, int(round(finestra / passo)) | 1)
    d = s - med
    sbagliati = np.abs(np.abs(d) - 12) <= TOLLERANZA_OTTAVA
    return np.where(sbagliati, s - 12 * np.sign(d), s)


def _ricuci(s: np.ndarray, max_frame: int) -> np.ndarray:
    """Riempie (interpolando) i buchi nan più corti di max_frame tra due tratti sonori."""
    s = s.copy()
    sonori = np.flatnonzero(~np.isnan(s))
    for a, b in zip(sonori[:-1], sonori[1:]):
        buco = b - a - 1
        if 0 < buco < max_frame:
            s[a + 1:b] = np.linspace(s[a], s[b], buco + 2)[1:-1]
    return s


def _tratti(s: np.ndarray) -> list[tuple[int, int]]:
    """Intervalli [inizio, fine) dei frame sonori consecutivi."""
    sonoro = np.concatenate([[False], ~np.isnan(s), [False]])
    bordi = np.flatnonzero(np.diff(sonoro.astype(int)))
    return list(zip(bordi[::2], bordi[1::2]))


def _dividi_tratto(m: np.ndarray, a: int, b: int, n_salto: int) -> list[int]:
    """Punti di inizio delle note dentro un tratto sonoro [a, b) della curva mediana m.

    Nuova nota quando m si scosta di ≥ SALTO_NOTA dall'altezza di riferimento
    per almeno n_salto frame; il riferimento è la mediana della nota corrente."""
    inizi = [a]
    rif_da = a          # da qui si calcola il riferimento della nota corrente
    scarto_da = None    # primo frame dello scarto in corso
    for i in range(a + 1, b):
        fine_rif = scarto_da if scarto_da is not None else i
        rif = float(np.median(m[rif_da:max(fine_rif, rif_da + 1)]))
        if abs(m[i] - rif) >= SALTO_NOTA:
            if scarto_da is None:
                scarto_da = i
            if i - scarto_da + 1 >= n_salto:
                inizi.append(scarto_da)
                rif_da = i      # il nuovo riferimento parte da dove lo scarto è confermato
                scarto_da = None
        else:
            scarto_da = None
    return inizi


def _togli_note_di_passaggio(segmenti: list[list[int]], max_frame: int) -> list[list[int]]:
    """Una nota breve (< max_frame) attaccata alle due vicine, con altezza
    strettamente fra le loro, è una scivolata: si unisce alla nota seguente."""
    i = 1
    while i < len(segmenti) - 1:
        p, c, n = segmenti[i - 1], segmenti[i], segmenti[i + 1]
        if (c[2] - c[1] < max_frame and p[2] == c[1] and c[2] == n[1]
                and min(p[0], n[0]) < c[0] < max(p[0], n[0])):
            n[1] = c[1]
            del segmenti[i]
        else:
            i += 1
    return segmenti


def segmenta(t, f0, conf, soglia_conf: float = 0.5) -> list[Nota]:
    """Dalla curva di altezza alle note. Pura.

    Pulizia delle ottave, buchi < 120 ms ricuciti, cambio di nota quando la
    mediana mobile (90 ms) si sposta di ≥ 0,7 semitoni per ≥ 60 ms (vibrato e
    portamenti più stretti restano una nota), note di passaggio < 200 ms
    delle scivolate unite alla nota seguente, note < 90 ms scartate. L'altezza
    è la mediana in semitoni della nota."""
    t = np.asarray(t, dtype=float)
    f0 = np.asarray(f0, dtype=float)
    conf = np.asarray(conf, dtype=float)
    if len(t) == 0:
        return []
    passo = float(np.median(np.diff(t))) if len(t) > 1 else PASSO
    sonoro = (f0 > 0) & (conf >= soglia_conf)
    s = np.full(len(f0), np.nan)
    s[sonoro] = 69 + 12 * np.log2(f0[sonoro] / 440.0)
    s = correggi_ottave(s, passo)
    s = _ricuci(s, int(round(BUCO_MASSIMO / passo)))
    m = _mediana_mobile(s, int(round(FINESTRA_MEDIANA / passo)))
    n_salto = int(round(DURATA_SALTO / passo))

    segmenti: list[list[int]] = []  # [midi, inizio, fine) in frame
    for a, b in _tratti(s):
        inizi = _dividi_tratto(m, a, b, n_salto) + [b]
        for x, y in zip(inizi[:-1], inizi[1:]):
            midi = int(round(float(np.median(s[x:y]))))
            if segmenti and segmenti[-1][0] == midi and segmenti[-1][2] == x:
                segmenti[-1][2] = y      # stessa nota spezzata dal vibrato: si riunisce
            else:
                segmenti.append([midi, x, y])

    segmenti = _togli_note_di_passaggio(segmenti, int(round(PASSAGGIO_MASSIMO / passo)))
    n_minimo = NOTA_MINIMA / passo - 1e-6
    return [Nota(midi, float(t[x]), float(t[y - 1] + passo))
            for midi, x, y in segmenti if y - x >= n_minimo]


# --- quantizzazione ---------------------------------------------------------

def unita_per_beat(griglia: int, metro: int) -> int:
    """Unità di griglia per battito: griglia/4 in 3/4 e 4/4, griglia/8 in 6/8 (beat = croma)."""
    return max(1, griglia // 8 if metro == 6 else griglia // 4)


def _in_beat(t, beats: list[float], bpm: float) -> np.ndarray:
    """Tempo -> posizione in battiti, interpolando fra i battiti rilevati;
    prima del primo e dopo l'ultimo si estrapola col passo più vicino."""
    b = np.asarray(beats, dtype=float)
    if len(b) == 0:
        raise ValueError("Ritmo senza battiti: impossibile quantizzare")
    if len(b) == 1:
        passo_i = passo_f = 60.0 / bpm
    else:
        passo_i, passo_f = b[1] - b[0], b[-1] - b[-2]
    t = np.asarray(t, dtype=float)
    p = np.interp(t, b, np.arange(len(b), dtype=float))
    p = np.where(t < b[0], (t - b[0]) / passo_i, p)
    return np.where(t > b[-1], len(b) - 1 + (t - b[-1]) / passo_f, p)


def _arrotonda(x: float) -> int:
    return int(math.floor(x + 0.5))


def _unisci_abbellimenti(eventi: list[list]) -> list[list]:
    """Una nota di 1 unità fra due note uguali (attaccate) si fonde con loro."""
    i = 1
    while i < len(eventi) - 1:
        p, c, n = eventi[i - 1], eventi[i], eventi[i + 1]
        if (c[2] - c[1] == 1 and p[0] == n[0] != c[0]
                and p[2] == c[1] and c[2] == n[1]):
            p[2] = n[2]
            del eventi[i:i + 2]
        else:
            i += 1
    return eventi


def _una_nota_per_casella(note: list[Nota], xi, xf) -> list[list]:
    """Una nota per casella della griglia: [midi, inizio, fine) in unità. Pura.

    In ogni casella vince la nota che la occupa di più; una nota occupa una
    casella se ne copre almeno metà, e in più sempre quella del suo attacco
    arrotondato (così anche una nota cortissima ha la sua casella, se nessun'altra
    la occupa di più). A parità vince la nota che comincia prima. Le caselle vinte
    di fila dalla stessa nota diventano una nota sola; due note diverse restano
    separate anche se uguali (note ribattute). Le note troppo fitte per la
    griglia spariscono invece di spingere avanti quelle dopo: lo spartito resta
    al suo posto e ha al massimo una nota per casella."""
    migliori: dict[int, tuple[float, int]] = {}   # casella -> (punteggio, -indice)
    for i, (a, b) in enumerate(zip(xi, xf)):
        a, b = float(a), float(max(b, a))
        attacco = _arrotonda(a)
        for k in range(math.floor(a), max(math.ceil(b), attacco + 1)):
            copre = max(0.0, min(b, k + 1) - max(a, k))
            if k == attacco:
                punteggio = copre + 1e-3
            elif copre >= 0.5:
                punteggio = copre
            else:
                continue
            if k not in migliori or (punteggio, -i) > migliori[k]:
                migliori[k] = (punteggio, -i)
    eventi: list[list] = []
    ultimo = None
    for k in sorted(migliori):
        i = -migliori[k][1]
        if eventi and ultimo == i and eventi[-1][2] == k:
            eventi[-1][2] = k + 1
        else:
            eventi.append([note[i].midi, k, k + 1])
        ultimo = i
    return eventi


def quantizza(note: list[Nota], ritmo: Ritmo, griglia: int = 8) -> list[NotaQ]:
    """Note in secondi -> note sulla griglia delle battute. Pura.

    `battuta` conta da 1 dal primo tempo forte (0 = levare), `pos` da 0, in
    unità di griglia (`griglia` = unità per battuta in 4/4: 4 semplice, 8, 16). Le
    posizioni si calcolano interpolando fra i battiti rilevati. Una nota al
    massimo per casella (vedi `_una_nota_per_casella`), durata minima 1 unità;
    lettura legata: pause < 1 battito assorbite dalla nota precedente (in
    tempo continuo, prima dell'arrotondamento); con griglia ≤ 8 una nota di 1
    unità fra due note uguali si fonde con loro. Le note a cavallo della
    stanghetta si dividono (legata=True sulla prima parte). Le pause riempiono
    i vuoti: ogni battuta ≥ 1 somma esattamente unita_per_beat × metro; il
    levare dura i battiti interi prima del primo tempo forte (pausa iniziale
    se serve, al massimo una battuta). Se si canta più di una battuta prima del
    primo tempo forte: ValueError (usare prima ritmo.estendi_indietro)."""
    if not note:
        return []
    u = unita_per_beat(griglia, ritmo.metro)
    lung = u * ritmo.metro
    note = sorted(note, key=lambda n: n.inizio)
    d0 = ritmo.downbeats[0] if ritmo.downbeats else ritmo.beats[0]
    k0 = _arrotonda(float(_in_beat(d0, ritmo.beats, ritmo.bpm)))
    xi = (_in_beat([n.inizio for n in note], ritmo.beats, ritmo.bpm) - k0) * u
    xf = (_in_beat([n.fine for n in note], ritmo.beats, ritmo.bpm) - k0) * u

    # lettura legata: pause < 1 battito, la nota precedente si allunga fino alla successiva
    for i in range(len(note) - 1):
        if xi[i + 1] - xf[i] < u:
            xf[i] = max(xf[i], xi[i + 1])

    eventi = _una_nota_per_casella(note, xi, xf)
    if griglia <= 8:
        eventi = _unisci_abbellimenti(eventi)

    # origine della battuta 1 ed eventuale levare (battiti interi)
    origine, levare = 0, 0
    if eventi[0][1] < 0:
        levare = math.ceil(-eventi[0][1] / u) * u
        if levare > lung:
            raise ValueError(
                "Si canta più di una battuta prima del primo tempo forte: estendere "
                "prima il ritmo con ritmo.estendi_indietro(ritmo, inizio_prima_nota)")
    inizio = origine - levare

    # linea continua di note e pause, fino alla fine dell'ultima battuta
    pezzi: list[tuple[int | None, int, int]] = []
    cursore = inizio
    for midi, a, b in eventi:
        if a > cursore:
            pezzi.append((None, cursore, a))
        pezzi.append((midi, a, b))
        cursore = b
    fine_tot = origine + math.ceil((cursore - origine) / lung) * lung
    if fine_tot > cursore:
        pezzi.append((None, cursore, fine_tot))

    risultato: list[NotaQ] = []
    for midi, a, b in pezzi:
        while a < b:
            if a < origine:
                battuta, pos, stop = 0, a - inizio, min(b, origine)
            else:
                indice = (a - origine) // lung
                battuta, pos = indice + 1, (a - origine) % lung
                stop = min(b, origine + (indice + 1) * lung)
            risultato.append(NotaQ(midi, battuta, pos, stop - a,
                                   legata=midi is not None and stop < b))
            a = stop
    return risultato


def battute(note_q: list[NotaQ]) -> list[list[NotaQ]]:
    """Raggruppa le note quantizzate per battuta, nell'ordine (levare compreso)."""
    gruppi: list[list[NotaQ]] = []
    for n in note_q:
        if gruppi and gruppi[-1][0].battuta == n.battuta:
            gruppi[-1].append(n)
        else:
            gruppi.append([n])
    return gruppi


def tempo_in_unita(t: float, ritmo: Ritmo, griglia: int = 8) -> float:
    """Tempo (s) -> posizione in unità di griglia dal primo tempo forte (può essere
    negativa, frazionaria). Stessa interpolazione dei battiti di `quantizza`."""
    u = unita_per_beat(griglia, ritmo.metro)
    d0 = ritmo.downbeats[0] if ritmo.downbeats else ritmo.beats[0]
    k0 = _arrotonda(float(_in_beat(d0, ritmo.beats, ritmo.bpm)))
    return float((_in_beat(t, ritmo.beats, ritmo.bpm) - k0) * u)
