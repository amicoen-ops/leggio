"""Link YouTube: riconoscimento, titolo/artista, download con yt-dlp finto (mai la rete)."""
import sys
import types

import pytest

from leggio import scarica_link as sl
from leggio.audio import ErroreLeggio


@pytest.mark.parametrize("url", [
    "https://www.youtube.com/watch?v=abc123",
    "https://youtube.com/watch?v=abc123&list=PL123&index=4",
    "https://m.youtube.com/watch?v=abc123",
    "https://music.youtube.com/watch?v=abc123&si=xyz",
    "https://youtu.be/abc123?si=xyz",
    "youtu.be/abc123",
    "https://www.youtube.com/shorts/abc123",
    "  https://www.youtube.com/watch?v=abc123  ",
])
def test_link_validi(url):
    assert sl.link_valido(url)


@pytest.mark.parametrize("url", [
    "", "ciao", "https://example.com/watch?v=abc", "https://youtube.com.evil.it/watch?v=a",
    "https://www.youtube.com/", "https://www.youtube.com/playlist?list=PL1", "https://youtu.be/",
    "ftp://youtube.com/watch?v=a", "https://www.youtube.com/@canale",
])
def test_link_non_validi(url):
    assert sl.link_valido(url) is None


def test_titolo_da_youtube_music():
    assert sl.titolo_artista({"track": "Mr. Saxobeat", "artist": "Alexandra Stan, Altri",
                              "title": "qualsiasi"}) == ("Mr. Saxobeat", "Alexandra Stan")


@pytest.mark.parametrize("titolo, atteso", [
    ("Alexandra Stan - Mr. Saxobeat (Official Video)", ("Mr. Saxobeat", "Alexandra Stan")),
    ("Alexandra Stan - Mr. Saxobeat [HD]", ("Mr. Saxobeat", "Alexandra Stan")),
    ("Vasco Rossi – Albachiara (Videoclip Ufficiale)", ("Albachiara", "Vasco Rossi")),
    ("Mr. Saxobeat (Lyrics)", ("Mr. Saxobeat", "Canale")),
])
def test_titolo_da_titolo_video(titolo, atteso):
    assert sl.titolo_artista({"title": titolo, "uploader": "Canale - Topic"}) == atteso


def test_nome_file_sicuro():
    assert sl.nome_file('A/B: "x"?', "AC/DC", "webm") == "AC DC - A B x.webm"
    assert sl.nome_file("", "", "m4a") == "youtube.m4a"


class _ErroreDownload(Exception):
    pass


def _yt_finto(monkeypatch, info, errore=None, scrivi="audio.m4a"):
    """Sostituisce il modulo yt_dlp con uno finto che 'scarica' un file."""
    registro = {}

    class YDL:
        def __init__(self, opzioni):
            registro["opzioni"] = opzioni

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def extract_info(self, url, download):
            registro["url"] = url
            if errore:
                raise _ErroreDownload(errore)
            return dict(info)

        def process_ie_result(self, info, download):
            registro["scaricato"] = True
            uscita = registro["opzioni"]["outtmpl"].replace("%(ext)s", scrivi.split(".")[-1])
            open(uscita, "wb").write(b"audio")
            for h in registro["opzioni"]["progress_hooks"]:
                h({"status": "downloading", "downloaded_bytes": 5, "total_bytes": 10})
            return info

    modulo = types.SimpleNamespace(YoutubeDL=YDL,
                                   utils=types.SimpleNamespace(DownloadError=_ErroreDownload))
    monkeypatch.setitem(sys.modules, "yt_dlp", modulo)
    return registro


def test_scarica(tmp_path, monkeypatch):
    reg = _yt_finto(monkeypatch, {"title": "Alexandra Stan - Mr. Saxobeat (Official Video)",
                                  "duration": 195})
    passi = []
    s = sl.scarica("https://youtu.be/abc", tmp_path, passi.append, limite_byte=1000)
    assert s.file == tmp_path / "Alexandra Stan - Mr. Saxobeat.m4a" and s.file.read_bytes() == b"audio"
    assert (s.titolo, s.artista) == ("Mr. Saxobeat", "Alexandra Stan")
    assert reg["opzioni"]["noplaylist"] is True and reg["opzioni"]["max_filesize"] == 1000
    assert reg["opzioni"]["postprocessors"] == []
    assert passi[0] == 0.5 and passi[-1] == 1.0
    assert not (tmp_path / "yt").exists()


def test_video_troppo_lungo_non_scaricato(tmp_path, monkeypatch):
    reg = _yt_finto(monkeypatch, {"title": "Concerto intero", "duration": 3 * 3600})
    with pytest.raises(ErroreLeggio, match="20 minuti"):
        sl.scarica("https://youtu.be/abc", tmp_path)
    assert "scaricato" not in reg


@pytest.mark.parametrize("testo, atteso", [
    ("ERROR: [youtube] abc: Private video. Sign in if you've been granted access", sl.MSG_NON_DISPONIBILE),
    ("ERROR: [youtube] abc: Video unavailable", sl.MSG_NON_DISPONIBILE),
    ("ERROR: Unable to download: <urlopen error timed out>", sl.MSG_RETE),
    ("ERROR: [youtube] abc: nsig extraction failed", sl.MSG_AGGIORNA),
])
def test_errori_in_italiano(tmp_path, monkeypatch, testo, atteso):
    _yt_finto(monkeypatch, {}, errore=testo)
    with pytest.raises(ErroreLeggio) as e:
        sl.scarica("https://youtu.be/abc", tmp_path)
    assert str(e.value) == atteso


def test_link_sbagliato_non_chiama_yt_dlp(tmp_path, monkeypatch):
    reg = _yt_finto(monkeypatch, {})
    with pytest.raises(ErroreLeggio, match="non è di YouTube"):
        sl.scarica("https://example.com/x.mp3", tmp_path)
    assert reg == {}


def test_errore_pagina_api_e_rete_non_video(tmp_path, monkeypatch):
    _yt_finto(monkeypatch, {}, errore="ERROR: [youtube] abc: Unable to download API page: Tunnel connection failed")
    with pytest.raises(ErroreLeggio) as e:
        sl.scarica("https://youtu.be/abc", tmp_path)
    assert str(e.value) == sl.MSG_RETE


def test_troppo_grande_saltato(tmp_path, monkeypatch):
    reg = _yt_finto(monkeypatch, {"title": "x", "duration": 100, "filesize": 5000})
    reg_processa = sys.modules["yt_dlp"].YoutubeDL.process_ie_result
    sys.modules["yt_dlp"].YoutubeDL.process_ie_result = lambda self, info, download: info  # salta
    with pytest.raises(ErroreLeggio) as e:
        sl.scarica("https://youtu.be/abc", tmp_path, limite_byte=1000)
    assert str(e.value) == sl.MSG_GRANDE
