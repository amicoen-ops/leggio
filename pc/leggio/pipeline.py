"""Pipeline completa: da un file audio alla cartella della canzone."""
import logging
import re
import shutil
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

from . import (accordi, aggancio, armonia, audio, melodia, modello, ritmo, separazione, spartito, testo,
               testo_online, tonalita)
from .modello import Accordo, Song

# passi e pesi d'avanzamento (somma 100)
PASSI = [("Preparo l'audio", 2), ("Separo la voce", 35), ("Separo i cori", 22),
         ("Tolgo il sax", 8), ("Cerco il tempo", 4), ("Riconosco gli accordi", 6),
         ("Trascrivo il testo", 13), ("Leggo la melodia", 8), ("Scrivo lo spartito", 2)]

# True: melodia e testo si leggono dalla voce solista (senza i cori) quando i cori ci sono.
# False dopo la prova del Task 4 (docs/prove/2026-12-confronto-modelli.md): con la solista le note
# calavano del 14-71% su 3 canzoni su 3 e su Venus il testo LRCLIB veniva scartato
MELODIA_DA_SOLISTA = False

_log = logging.getLogger("leggio.pipeline")


@dataclass
class Opzioni:
    qualita: str = "alta"
    lingua: str | None = None
    testo_incollato: str | None = None
    griglia: int = 4   # 4 = spartito semplice (una nota al massimo per quarto)
    modello_testo: str = "large-v3-turbo"
    testo_online: bool = True  # cerca il testo su LRCLIB (manda solo titolo, artista, durata)
    togli_sax: bool = False  # produce anche sax e base senza sax
    titolo: str | None = None   # se dati (es. da un link YouTube) vincono sui tag del file
    artista: str | None = None


def _testo_da_lrclib(voce_wav: Path, cartella: Path, titolo: str | None, artista: str | None,
                     durata: float, opzioni: Opzioni):
    """Testo da LRCLIB allineato alla voce: (parole, a_capo) oppure None se non
    trovato o se non corrisponde al canto. Il testo trovato resta nella cartella
    (testo.lrc, o testo.txt se non sincronizzato)."""
    trovato = testo_online.cerca_testo(titolo, artista, durata)
    if trovato is None:
        return None
    nome, altro = ("testo.lrc", "testo.txt") if trovato.tempi else ("testo.txt", "testo.lrc")
    (cartella / nome).write_text(testo_online.scrivi_lrc(trovato), encoding="utf-8")
    (cartella / altro).unlink(missing_ok=True)
    try:
        parole, a_capo, controllo = testo_online.allinea_testo(
            voce_wav, trovato, durata, opzioni.lingua, opzioni.modello_testo)
    except Exception as e:  # il testo online è un di più: mai interrompere l'elaborazione
        _log.warning("Non sono riuscito ad allineare il testo trovato su LRCLIB (%s): uso il "
                     "testo ricavato dalla voce.", e)
        return None
    if controllo is not None and not controllo.accettato:
        _log.warning("Il testo trovato su LRCLIB non corrisponde al canto: uso il testo "
                     "ricavato dalla voce.")
        return None
    if controllo is not None:
        _log.info("Testo LRCLIB: righe %s.", {st: controllo.stati.count(st) for st in set(controllo.stati)})
    return parole, a_capo


def pesi_mancanti(qualita: str, togli_sax: bool = False) -> list[Path]:
    """File dei pesi dei modelli che servono e non ci sono (Whisper escluso: se
    manca in pc/modelli/whisper lo scarica faster-whisper). I cori servono solo
    in qualità alta, il sax solo se richiesto."""
    richiesti = list(separazione.pesi_richiesti(qualita))
    if qualita == "alta":
        richiesti += separazione.pesi_richiesti("cori")
    if togli_sax:
        richiesti += separazione.pesi_richiesti("sax")
    richiesti += [accordi.PESI_BTC, melodia.PESI_RMVPE]
    return [p for p in richiesti if not Path(p).is_file()]


def controlla_pesi(qualita: str, togli_sax: bool = False) -> None:
    """ErroreLeggio in italiano, con l'elenco dei file e la cartella dove vanno,
    se manca qualche peso: meglio saperlo subito che dopo 15 minuti di separazione."""
    if qualita not in ("alta", "veloce"):
        raise ValueError(f"qualita sconosciuta: {qualita!r} (usare 'alta' o 'veloce')")
    mancanti = pesi_mancanti(qualita, togli_sax)
    if mancanti:
        elenco = "\n".join(f"  - {p.name} (nella cartella {p.parent})" for p in mancanti)
        raise audio.ErroreLeggio(
            "Mancano i file dei pesi dei modelli:\n" + elenco + "\nPer scaricarli, sul PC nella cartella pc: "
            ".venv\\Scripts\\python.exe -m leggio modelli")


def scrivi_nella_tonalita(accordi_: list[Accordo], tono: str) -> list[Accordo]:
    """Nomi degli accordi scritti secondo la tonalità (BTC usa solo i diesis:
    in Fa si scrive Bb, non A#)."""
    out = []
    for a in accordi_:
        try:
            simbolo = armonia.trasporta(a.simbolo, 0, tono)
        except ValueError:  # simbolo non riconosciuto: lo si lascia com'è
            simbolo = a.simbolo
        out.append(Accordo(a.inizio, a.fine, simbolo))
    return out


def _nessun_avanzamento(messaggio: str, frazione: float) -> None:
    pass


def elabora(sorgente: Path, cartella: Path, opzioni: Opzioni | None = None,
            progresso: Callable[[str, float], None] = _nessun_avanzamento) -> Song:
    """Elabora la canzone e scrive nella cartella originale.<ext>, base.mp3, voce.mp3,
    song.json e melodia.musicxml (in tonalità reale). Ritorna la Song.

    Testo: quello incollato, se c'è; altrimenti quello di LRCLIB (se
    `opzioni.testo_online`), allineato alla voce e controllato riga per riga con
    i tempi LRC; altrimenti la trascrizione della voce con Whisper."""
    opzioni = opzioni or Opzioni()
    sorgente, cartella = Path(sorgente), Path(cartella)
    pesi = [p for _, p in PASSI]
    inizi = [sum(pesi[:i]) for i in range(len(pesi))]

    def passo(i: int, interno: float = 0.0) -> None:
        progresso(PASSI[i][0], min(1.0, (inizi[i] + pesi[i] * interno) / 100))

    audio.assicura_ffmpeg()  # audio-separator, pydub e stable-ts cercano `ffmpeg` sul PATH
    cartella.mkdir(parents=True, exist_ok=True)
    mix = cartella / "_mix.wav"
    base_wav, voce_wav = cartella / "base.wav", cartella / "voce.wav"
    solista_wav, cori_wav = cartella / "voce_solista.wav", cartella / "cori.wav"
    sax_wav, senza_sax_wav = cartella / "sax.wav", cartella / "base_senza_sax.wav"
    cori = opzioni.qualita == "alta"
    try:
        passo(0)
        durata = audio.decodifica(sorgente, mix)
        controlla_pesi(opzioni.qualita, opzioni.togli_sax)  # subito, prima dei passi lunghi
        titolo, artista = testo_online.leggi_tag(sorgente)
        titolo, artista = opzioni.titolo or titolo, opzioni.artista or artista
        originale = cartella / f"originale{sorgente.suffix.lower()}"
        if not (originale.exists() and originale.samefile(sorgente)):  # rielaborare originale.mp3
            shutil.copyfile(sorgente, originale)
        passo(0, 1.0)

        passo(1)
        base_wav, voce_wav = separazione.separa(
            mix, cartella, opzioni.qualita, lambda p: passo(1, p))
        audio.in_mp3(base_wav, cartella / "base.mp3")
        audio.in_mp3(voce_wav, cartella / "voce.mp3")
        passo(1, 1.0)

        # un passo saltato conta subito come completo: l'avanzamento è assoluto
        if cori:
            passo(2)
            solista_wav, cori_wav = separazione.separa_cori(
                voce_wav, cartella, lambda p: passo(2, p))
            audio.in_mp3(solista_wav, cartella / "voce_solista.mp3")
            audio.in_mp3(cori_wav, cartella / "cori.mp3")
            passo(2, 1.0)
        if opzioni.togli_sax:
            passo(3)
            sax_wav, senza_sax_wav = separazione.togli_sax(
                base_wav, cartella, lambda p: passo(3, p))
            audio.in_mp3(sax_wav, cartella / "sax.mp3")
            audio.in_mp3(senza_sax_wav, cartella / "base_senza_sax.mp3")
            passo(3, 1.0)
        canto_wav = solista_wav if cori and MELODIA_DA_SOLISTA else voce_wav

        passo(4)
        rit = ritmo.analizza_ritmo(base_wav)
        passo(4, 1.0)

        passo(5)
        grezzi = accordi.riconosci_accordi(mix)
        passo(5, 1.0)

        passo(6)
        if opzioni.testo_incollato:
            parole, a_capo = testo.allinea_con_righe(
                canto_wav, opzioni.testo_incollato, opzioni.lingua, opzioni.modello_testo)
            fonte = "incollato"
        elif opzioni.testo_online and (online := _testo_da_lrclib(
                canto_wav, cartella, titolo, artista, durata, opzioni)) is not None:
            parole, a_capo = online
            fonte = "lrclib"
        else:
            parole = testo.trascrivi(canto_wav, opzioni.lingua, opzioni.modello_testo)
            a_capo, fonte = None, "voce"
        passo(6, 1.0)

        passo(7)
        t, f0, conf = melodia.altezza(canto_wav)
        note = melodia.segmenta(t, f0, conf)
        passo(7, 1.0)

        passo(8)
        # un solo ritmo esteso all'indietro: riferimento unico per accordi, righe e note
        inizi_canto = [n.inizio for n in note[:1]] + [p.inizio for p in parole[:1]]
        if inizi_canto:
            rit = ritmo.estendi_indietro(rit, min(inizi_canto))
        puliti = accordi.pulisci_accordi(grezzi, rit)
        tono = tonalita.stima_tonalita(puliti, note)
        puliti = scrivi_nella_tonalita(puliti, tono)
        righe = aggancio.componi_righe(testo.in_righe(parole, a_capo), puliti, rit)
        song = Song(modello.VERSIONE, re.sub(r"\W+", "-", sorgente.stem.lower()).strip("-") or "canzone",
                    titolo or sorgente.stem, artista or "", durata, tono, rit, puliti, parole,
                    righe, note, opzioni.griglia, fonte,
                    tracce=modello.tracce_predefinite(cori, opzioni.togli_sax))
        modello.salva_json(song, cartella / "song.json")
        (cartella / "melodia.musicxml").write_text(
            spartito.musicxml(song, "concert"), encoding="utf-8")
        passo(8, 1.0)
    finally:
        for f in (mix, base_wav, voce_wav, solista_wav, cori_wav, sax_wav, senza_sax_wav):
            Path(f).unlink(missing_ok=True)
    progresso(PASSI[-1][0], 1.0)
    return song
