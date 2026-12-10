"""Canzone da link YouTube: coda e indirizzo del server (download finto: mai la rete)."""
import threading

from fastapi.testclient import TestClient

from leggio import scarica_link
from leggio.audio import ErroreLeggio
from leggio.pipeline import Opzioni
from leggio.server import coda as modulo_coda
from leggio.server.app import crea_app

from test_server_coda import Finto, _aspetta

LINK = "https://www.youtube.com/watch?v=abc123XYZ_0"


class ScaricaFinto:
    def __init__(self, titolo="Mr. Saxobeat", artista="Alexandra Stan", errore=None):
        self.chiamate = []
        self.titolo, self.artista, self.errore = titolo, artista, errore
        self.attesa = None

    def __call__(self, url, cartella, progresso, limite_byte=None):
        self.chiamate.append((url, cartella, limite_byte))
        progresso(0.5)
        if self.attesa is not None:
            assert self.attesa.wait(5)
        if self.errore:
            raise self.errore
        f = cartella / scarica_link.nome_file(self.titolo, self.artista, "m4a")
        f.write_bytes(b"audio finto")
        return scarica_link.Scaricato(f, self.titolo, self.artista)


def _app(tmp_path, finto, scarica):
    return TestClient(crea_app(tmp_path, elabora=finto, scarica=scarica))


def test_link_scaricato_ed_elaborato(tmp_path):
    f, s = Finto(), ScaricaFinto()
    c = _app(tmp_path, f, s)
    r = c.post("/api/canzoni/link", json={"url": LINK, "togli_sax": True})
    assert r.status_code == 202
    l = r.json()
    assert l["titolo"] == modulo_coda.TITOLO_LINK and l["id"].startswith("youtube-")
    fine = _aspetta(c, l["id"], "pronta")
    assert fine["titolo"] == "Mr. Saxobeat"  # il titolo vero arriva dopo il download
    url, cartella, limite = s.chiamate[0]
    assert url == LINK and cartella.name == ".caricato" and limite == modulo_coda.LIMITE_BYTE
    nome, opzioni = f.chiamate[0]
    assert nome == "Alexandra Stan - Mr. Saxobeat.m4a"
    assert opzioni == Opzioni(togli_sax=True, titolo="Mr. Saxobeat", artista="Alexandra Stan")
    assert not (tmp_path / l["id"] / ".caricato").exists()  # pulito come per i file caricati


def test_passo_scarico_visibile(tmp_path):
    f, s = Finto(), ScaricaFinto()
    s.attesa = threading.Event()
    c = _app(tmp_path, f, s)
    l = c.post("/api/canzoni/link", json={"url": LINK}).json()
    lav = _aspetta(c, l["id"], "in_corso")
    assert lav["passo"] == modulo_coda.PASSO_SCARICO
    s.attesa.set()
    _aspetta(c, l["id"], "pronta")


def test_link_non_youtube_rifiutato_subito(tmp_path):
    c = _app(tmp_path, Finto(), ScaricaFinto())
    for corpo in ({"url": "https://example.com/canzone.mp3"}, {"url": ""}, {}, {"url": 3}):
        r = c.post("/api/canzoni/link", json=corpo)
        assert r.status_code == 400
        assert r.json()["errore"] == scarica_link.MSG_LINK
    assert c.get("/api/lavori").json() == []


def test_errore_download_diventa_lavoro_in_errore(tmp_path):
    f = Finto()
    c = _app(tmp_path, f, ScaricaFinto(errore=ErroreLeggio(scarica_link.MSG_NON_DISPONIBILE)))
    l = c.post("/api/canzoni/link", json={"url": LINK}).json()
    e = _aspetta(c, l["id"], "errore")
    assert e["messaggio"] == scarica_link.MSG_NON_DISPONIBILE
    assert f.chiamate == []  # il motore non parte
    assert [p.name for p in (tmp_path / l["id"]).iterdir()] == ["lavoro.json"]


def test_link_e_file_in_coda_insieme(tmp_path):
    f, s = Finto(), ScaricaFinto()
    c = _app(tmp_path, f, s)
    a = c.post("/api/canzoni/link", json={"url": LINK}).json()
    b = c.post("/api/canzoni", files={"file": ("b.mp3", b"x")}).json()
    _aspetta(c, a["id"], "pronta")
    _aspetta(c, b["id"], "pronta")
    assert [n for n, _ in f.chiamate] == ["Alexandra Stan - Mr. Saxobeat.m4a", "b.mp3"]
