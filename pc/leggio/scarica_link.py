"""Audio da un link YouTube (anche YouTube Music e youtu.be) con yt-dlp, sul PC.

Il download lo fa officina, direttamente da YouTube: nessun sito di conversione
in mezzo. yt-dlp, il suo componente per YouTube (yt-dlp-ejs) e il runtime
JavaScript che gli serve (deno) arrivano tutti con pip: niente da installare a mano.

Si scarica solo la traccia audio migliore, senza conversioni (m4a o webm/opus):
la decodifica la fa poi `audio.decodifica` con ffmpeg come per i file caricati.

YouTube cambia spesso: se i download smettono di funzionare,
`pip install -U "yt-dlp[default]"` nella .venv di solito basta.
"""
from __future__ import annotations

import re
import shutil
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlparse

from .audio import ErroreLeggio

HOST = {"youtube.com", "www.youtube.com", "m.youtube.com", "music.youtube.com", "youtu.be"}
DURATA_MASSIMA = 20 * 60  # secondi: oltre è quasi certamente un video lungo, non una canzone
MSG_LINK = "Il link non è di YouTube. Incolla l'indirizzo di un video (youtube.com o youtu.be)."
MSG_LUNGO = "Il video dura più di 20 minuti: Leggio lavora una canzone alla volta."
MSG_NON_DISPONIBILE = "Video non disponibile (privato, rimosso o con limiti d'età o di paese)."
MSG_GRANDE = "Audio troppo grande (oltre 200 MB)."
MSG_RETE = "Non riesco a scaricare da YouTube: controlla la connessione di officina e riprova."
MSG_AGGIORNA = ('YouTube ha cambiato qualcosa e il download non va. Su officina, nella cartella pc: '
                '.venv\\Scripts\\pip install -U "yt-dlp[default]" e riavvia il server.')

# parti tipiche dei titoli YouTube che confondono la ricerca del testo
_RUMORE = re.compile(
    r"\s*[\(\[][^)\]]*(official|ufficiale|video|audio|lyric|testo|visuali[sz]er|hd|4k|remaster|live|clip)[^)\]]*[\)\]]",
    re.IGNORECASE)


@dataclass
class Scaricato:
    file: Path
    titolo: str
    artista: str


def link_valido(url: str) -> str | None:
    """L'indirizzo pulito se è un link YouTube a un video, altrimenti None."""
    url = (url or "").strip()
    if not url:
        return None
    if "://" not in url:
        url = "https://" + url
    try:
        p = urlparse(url)
    except ValueError:
        return None
    host = (p.hostname or "").lower()
    if p.scheme not in ("http", "https") or host not in HOST:
        return None
    if host == "youtu.be":
        return url if p.path.strip("/") else None
    if p.path == "/watch" and "v=" in (p.query or ""):
        return url
    if p.path.startswith(("/shorts/", "/live/")) and len(p.path.strip("/").split("/")) == 2:
        return url
    return None


def titolo_artista(info: dict) -> tuple[str, str]:
    """Titolo e artista per la libreria e per la ricerca del testo.

    YouTube Music e i canali «- Topic» danno `track` e `artist`; altrimenti si prova
    il classico «Artista - Titolo (Official Video)».
    """
    titolo = (info.get("track") or "").strip()
    artista = (info.get("artist") or info.get("creator") or "").split(",")[0].strip()
    if titolo:
        return titolo, artista
    grezzo = _RUMORE.sub("", info.get("title") or "").strip()
    grezzo = re.sub(r"\s+", " ", grezzo)
    for sep in (" - ", " – ", " — ", " | "):
        if sep in grezzo:
            a, t = grezzo.split(sep, 1)
            if a.strip() and t.strip():
                return t.strip(), a.strip()
    canale = re.sub(r"\s*-\s*Topic$", "", info.get("uploader") or info.get("channel") or "").strip()
    return grezzo or "Canzone da YouTube", canale


def nome_file(titolo: str, artista: str, ext: str) -> str:
    base = f"{artista} - {titolo}" if artista else titolo
    base = re.sub(r'[\\/:*?"<>|\x00-\x1f]+', " ", base)
    base = re.sub(r"\s+", " ", base).strip(" .")[:80].strip(" .") or "youtube"
    return f"{base}.{ext}"


def _yt_dlp():
    try:
        import yt_dlp
    except ImportError:
        raise ErroreLeggio('Manca yt-dlp: su officina, nella cartella pc, '
                           '.venv\\Scripts\\pip install "yt-dlp[default]" deno')
    return yt_dlp


def scarica(url: str, cartella: Path, progresso=lambda f: None, limite_byte: int | None = None) -> Scaricato:
    """Scarica l'audio del video in `cartella` (che deve esistere). Errori: ErroreLeggio in italiano."""
    pulito = link_valido(url)
    if pulito is None:
        raise ErroreLeggio(MSG_LINK)
    yt_dlp = _yt_dlp()
    cartella = Path(cartella)
    tmp = cartella / "yt"
    tmp.mkdir(exist_ok=True)

    def aggancio(d):
        if d.get("status") == "downloading":
            totale = d.get("total_bytes") or d.get("total_bytes_estimate")
            if totale:
                progresso(min(d.get("downloaded_bytes", 0) / totale, 1.0))

    opzioni = {
        "format": "bestaudio/best",
        "outtmpl": str(tmp / "audio.%(ext)s"),
        "noplaylist": True,          # un link «watch?v=…&list=…» scarica solo quel video
        "quiet": True,
        "no_warnings": True,
        "noprogress": True,
        "progress_hooks": [aggancio],
        "retries": 3,
        "socket_timeout": 30,
        "postprocessors": [],        # niente conversioni: decodifica ffmpeg dopo
    }
    if limite_byte:
        opzioni["max_filesize"] = limite_byte
    try:
        deno = shutil.which("deno")
        if deno is None:
            try:
                import deno as _deno_pip  # pacchetto pip «deno»: porta l'eseguibile
                deno = _deno_pip.find_deno_bin()
            except Exception:
                deno = None
        if deno:
            opzioni["js_runtimes"] = {"deno": {"path": deno}}
        with yt_dlp.YoutubeDL(opzioni) as ydl:
            info = ydl.extract_info(pulito, download=False)  # prima solo le informazioni
            if info is None:
                raise ErroreLeggio(MSG_AGGIORNA)
            if (info.get("duration") or 0) > DURATA_MASSIMA:
                raise ErroreLeggio(MSG_LUNGO)
            info = ydl.process_ie_result(info, download=True)
    except yt_dlp.utils.DownloadError as e:
        testo = str(e).lower()
        if "larger than max-filesize" in testo or "max_filesize" in testo:
            raise ErroreLeggio(MSG_GRANDE)
        # prima la rete: «Unable to download API page» non è un video non disponibile
        if any(k in testo for k in ("timed out", "connection", "resolve", "network", "proxy",
                                    "unable to download api page", "getaddrinfo")):
            raise ErroreLeggio(MSG_RETE)
        if any(k in testo for k in ("private video", "video unavailable", "removed", "sign in",
                                    "age-restricted", "confirm your age", "not available in your country")):
            raise ErroreLeggio(MSG_NON_DISPONIBILE)
        raise ErroreLeggio(MSG_AGGIORNA)
    file = next((f for f in tmp.iterdir() if f.name.startswith("audio.") and f.suffix != ".part"), None)
    if file is None:
        peso = (info or {}).get("filesize") or (info or {}).get("filesize_approx") or 0
        if limite_byte and peso > limite_byte:  # yt-dlp salta il download senza errore
            raise ErroreLeggio(MSG_GRANDE)
        raise ErroreLeggio(MSG_AGGIORNA)
    titolo, artista = titolo_artista(info)
    finale = cartella / nome_file(titolo, artista, file.suffix.lstrip(".") or "m4a")
    shutil.move(str(file), finale)
    shutil.rmtree(tmp, ignore_errors=True)
    progresso(1.0)
    return Scaricato(finale, titolo, artista)
