"""Separazione (voce/base, cori, sax) con audio-separator (solo CPU).

Per stare in 8 GB di RAM il brano si separa a pezzi di 60 secondi, con 4 secondi
di sovrapposizione uniti con dissolvenza. Dentro ogni pezzo il modello lavora
a sua volta a segmenti (RoFormer: segment_size 256, batch 1, overlap 2).
"""
from __future__ import annotations

import shutil
import tempfile
from pathlib import Path
from typing import Callable

import numpy as np
import soundfile as sf

CARTELLA_MODELLI = Path(__file__).resolve().parents[1] / "modelli" / "separatori"
PEZZO_S = 60.0
SOVRAPPOSIZIONE_S = 4.0
# i pezzi entrano nel modello a meta' volume (guadagno unico, poi raddoppiato): cosi' le tracce
# separate non superano il fondo scala e la soglia 1.0 non le scala mai
GUADAGNO_INGRESSO = 0.5

# lavoro -> nome del modello in audio-separator
MODELLI = {"alta": "vocals_mel_band_roformer.ckpt", "veloce": "htdemucs.yaml",
           "cori": "mel_band_roformer_karaoke_aufr33_viperx_sdr_10.1956.ckpt",
           "sax": "17_HP-Wind_Inst-UVR.pth"}
# file che devono essere in CARTELLA_MODELLI (altrimenti audio-separator li scaricherebbe)
FILE_MODELLI = {"alta": ["vocals_mel_band_roformer.ckpt", "vocals_mel_band_roformer.yaml"],
                "veloce": ["htdemucs.yaml", "955717e8-8726e21a.th"],
                "cori": ["mel_band_roformer_karaoke_aufr33_viperx_sdr_10.1956.ckpt",
                         "mel_band_roformer_karaoke_aufr33_viperx_sdr_10.1956_config.yaml"],
                "sax": ["17_HP-Wind_Inst-UVR.pth"]}
# parte del nome del file dello stem principale (senza maiuscole). Attenzione: "(No Woodwinds)" non
# contiene "(woodwinds)", quindi non viene scambiato per il sax
STEM_PRINCIPALE = {"alta": "(vocals)", "veloce": "(vocals)", "cori": "(vocals)", "sax": "(woodwinds)"}
# per questi lavori l'altra traccia e' ingresso - principale; per gli altri e' la somma degli altri stem
PER_SOTTRAZIONE = ("cori", "sax")


def pesi_richiesti(lavoro: str) -> list[Path]:
    """File dei pesi del separatore per il lavoro dato (alta, veloce, cori, sax)."""
    return [CARTELLA_MODELLI / n for n in FILE_MODELLI[lavoro]]


def _crea_separatore(lavoro: str, cartella_uscita: Path):
    from audio_separator.separator import Separator

    kw = {}
    if lavoro in ("alta", "cori"):
        kw["mdxc_params"] = {"segment_size": 256, "override_model_segment_size": False,
                             "batch_size": 1, "overlap": 2, "pitch_shift": 0}
    # soglia 1.0 (il massimo): audio-separator non deve cambiare il volume di un singolo pezzo,
    # darebbe scalini di livello tra un pezzo e l'altro
    sep = Separator(output_dir=str(cartella_uscita), output_format="WAV", log_level=40,
                    normalization_threshold=1.0,
                    model_file_dir=str(CARTELLA_MODELLI), **kw)
    sep.load_model(MODELLI[lavoro])
    return sep


def _separa_pezzo(sep, pezzo_wav: Path, cartella: Path,
                  lavoro: str) -> tuple[np.ndarray, np.ndarray | None]:
    """Separa un file e ritorna (principale, resto) come array (campioni, canali).

    `resto` e' la somma degli altri stem, oppure None per i lavori per sottrazione.
    """
    usciti = sep.separate(str(pezzo_wav))
    file = [Path(f) if Path(f).is_absolute() else cartella / f for f in usciti]
    principale, altri = None, []
    for f in file:
        # il nome contiene "(Vocals)" o "(vocals)": si confronta senza maiuscole
        if STEM_PRINCIPALE[lavoro] in f.name.lower():
            principale = sf.read(str(f), dtype="float32")[0]
        elif lavoro not in PER_SOTTRAZIONE:
            altri.append(sf.read(str(f), dtype="float32")[0])
        f.unlink(missing_ok=True)
    if principale is None:
        raise RuntimeError(f"Nessuna traccia {STEM_PRINCIPALE[lavoro]} tra i risultati: "
                           f"{[f.name for f in file]}")
    if lavoro in PER_SOTTRAZIONE:
        return principale, None
    n = min([len(principale)] + [len(a) for a in altri])
    return principale[:n], sum(a[:n] for a in altri)


def _separa_a_pezzi(wav: Path, lavoro: str,
                    progresso: Callable[[float], None]) -> tuple[np.ndarray, np.ndarray, int]:
    """Separa a pezzi con dissolvenza. Ritorna (principale, resto, frequenza) senza guadagno finale."""
    progresso(0.0)
    audio, sr = sf.read(str(wav), dtype="float32", always_2d=True)
    totale = len(audio)
    passo = int((PEZZO_S - SOVRAPPOSIZIONE_S) * sr)
    lunghezza = int(PEZZO_S * sr)
    sovr = int(SOVRAPPOSIZIONE_S * sr)
    inizi = list(range(0, max(totale - sovr, 1), passo))

    principale_tot = np.zeros_like(audio)
    # per sottrazione il resto si calcola alla fine: niente buffer inutile
    resto_tot = None if lavoro in PER_SOTTRAZIONE else np.zeros_like(audio)
    cartella = Path(tempfile.mkdtemp(prefix="leggio_sep_"))
    try:
        sep = _crea_separatore(lavoro, cartella)
        for i, inizio in enumerate(inizi):
            fine = min(inizio + lunghezza, totale)
            pezzo_wav = cartella / "pezzo.wav"
            sf.write(str(pezzo_wav), audio[inizio:fine] * GUADAGNO_INGRESSO, sr, subtype="FLOAT")
            v, b = _separa_pezzo(sep, pezzo_wav, cartella, lavoro)
            v = v / GUADAGNO_INGRESSO
            pezzo_wav.unlink(missing_ok=True)
            n = min(len(v), fine - inizio)
            # dissolvenza lineare nelle zone condivise con il pezzo prima e con quello dopo
            peso = np.ones(n, dtype=np.float32)
            if i > 0:
                k = min(sovr, n)
                peso[:k] = np.linspace(0.0, 1.0, k, dtype=np.float32)
            if i < len(inizi) - 1:
                k = min(sovr, n)
                peso[n - k:] *= np.linspace(1.0, 0.0, k, dtype=np.float32)
            principale_tot[inizio:inizio + n] += v[:n] * peso[:, None]
            if b is not None and resto_tot is not None:
                b = b / GUADAGNO_INGRESSO
                resto_tot[inizio:inizio + n] += b[:n] * peso[:, None]
            # l'ultimo 5% e' la scrittura dei file
            progresso(0.95 * (i + 1) / len(inizi))
    finally:
        shutil.rmtree(cartella, ignore_errors=True)
    if lavoro in PER_SOTTRAZIONE:
        # a pezzi ricomposti: la somma delle due tracce ricostruisce sempre l'ingresso
        resto_tot = audio - principale_tot
    return principale_tot, resto_tot, sr


def _separa_e_scrivi(wav: Path, cartella: Path, lavoro: str, nomi: tuple[str, str],
                     progresso: Callable[[float], None]) -> tuple[Path, Path]:
    """Separa e scrive (principale, resto) come PCM_16 con nomi `nomi`, con un solo guadagno."""
    wav, cartella = Path(wav), Path(cartella)
    cartella.mkdir(parents=True, exist_ok=True)
    principale, resto, sr = _separa_a_pezzi(wav, lavoro, progresso)
    percorsi = (cartella / nomi[0], cartella / nomi[1])
    if lavoro in PER_SOTTRAZIONE:
        # WAV in virgola mobile senza guadagno: le due tracce sommate restano uguali all'ingresso
        # anche se una delle due supera il fondo scala (i file sono intermedi, vanno in mp3)
        sf.write(str(percorsi[0]), principale, sr, subtype="FLOAT")
        sf.write(str(percorsi[1]), resto, sr, subtype="FLOAT")
        progresso(1.0)
        return percorsi
    # se i pezzi uniti superano il fondo scala, un solo guadagno uguale per le due tracce
    picco = max(float(np.max(np.abs(principale))), float(np.max(np.abs(resto))))
    if picco > 0.999:
        guadagno = 0.999 / picco
        principale = principale * guadagno
        resto = resto * guadagno
    sf.write(str(percorsi[0]), principale, sr, subtype="PCM_16")
    sf.write(str(percorsi[1]), resto, sr, subtype="PCM_16")
    progresso(1.0)
    return percorsi


def separa(wav: Path, cartella: Path, qualita: str = "alta",
           progresso: Callable[[float], None] = lambda p: None) -> tuple[Path, Path]:
    """Separa il WAV in base e voce. Ritorna (base.wav, voce.wav) dentro `cartella`."""
    if qualita not in ("alta", "veloce"):
        raise ValueError(f"qualita sconosciuta: {qualita!r} (usare 'alta' o 'veloce')")
    voce, base = _separa_e_scrivi(wav, cartella, qualita, ("voce.wav", "base.wav"), progresso)
    return base, voce


def separa_cori(voce_wav: Path, cartella: Path,
                progresso: Callable[[float], None] = lambda p: None) -> tuple[Path, Path]:
    """Divide la voce in solista e cori. Ritorna (voce_solista.wav, cori.wav) dentro `cartella`."""
    return _separa_e_scrivi(voce_wav, cartella, "cori", ("voce_solista.wav", "cori.wav"), progresso)


def togli_sax(base_wav: Path, cartella: Path,
              progresso: Callable[[float], None] = lambda p: None) -> tuple[Path, Path]:
    """Estrae il sax dalla base. Ritorna (sax.wav, base_senza_sax.wav) dentro `cartella`."""
    return _separa_e_scrivi(base_wav, cartella, "sax", ("sax.wav", "base_senza_sax.wav"), progresso)
