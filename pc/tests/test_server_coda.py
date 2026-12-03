"""Coda di elaborazione e caricamento (elabora finto: mai il motore vero)."""
import json
import re
import threading
import time

import pytest
from fastapi.testclient import TestClient

from leggio.audio import ErroreLeggio
from leggio.modello import Accordo, Parola, Riga, Ritmo, Song, Traccia, salva_json
from leggio.pipeline import Opzioni
from leggio.server import coda as modulo_coda
from leggio.server.app import crea_app


def _song(id):
    parole = [Parola("la", 0.0, 0.5)]
    return Song(1, id, "Finta", "Artista Finto", 1.0, "C", Ritmo(120.0, [0.0], [0.0], 4),
                [Accordo(0.0, 1.0, "C")], parole, [Riga(parole, {0: "C"}, [])], [], 8,
                "incollato", [Traccia("base", "Base", "base.mp3", 1.0)])


class Finto:
    def __init__(self):
        self.chiamate = []
        self.attesa = None  # Event: il lavoro resta fermo finche' non e' impostato
        self.partito = threading.Event()
        self.errore = {}  # nome file -> eccezione

    def __call__(self, sorgente, cartella, opzioni, progresso):
        self.chiamate.append((sorgente.name, opzioni))
        self.partito.set()
        progresso("Preparo l'audio", 0.5)
        if self.attesa is not None:
            assert self.attesa.wait(5)
        (cartella / "parziale.mp3").write_bytes(b"x")
        for nome, e in self.errore.items():
            if nome in sorgente.name:
                raise e
        salva_json(_song(cartella.name), cartella / "song.json")
        return _song(cartella.name)


def _aspetta(client, id, stato, tempo=5):
    fine = time.time() + tempo
    while time.time() < fine:
        for l in client.get("/api/lavori").json():
            if l["id"] == id and l["stato"] == stato:
                return l
        time.sleep(0.01)
    raise AssertionError(f"{id} non e' arrivato a {stato}: {client.get('/api/lavori').json()}")


def _app(tmp_path, finto, monkeypatch=None):
    app = crea_app(tmp_path, elabora=finto)
    return TestClient(app)


def _carica(client, nome="Brano Uno.mp3", **dati):
    return client.post("/api/canzoni", files={"file": (nome, b"audio finto")}, data=dati)


def test_caricamento_e_pronta(tmp_path):
    c = _app(tmp_path, Finto())
    r = _carica(c)
    assert r.status_code == 202
    l = r.json()
    assert l["titolo"] == "Brano Uno" and l["stato"] in ("in_coda", "in_corso", "pronta")
    fine = _aspetta(c, l["id"], "pronta")
    assert fine["avanzamento"] == 1.0
    assert [v["id"] for v in c.get("/api/canzoni").json()] == [l["id"]]
    assert (tmp_path / l["id"] / "lavoro.json").is_file()


def test_opzioni_passate(tmp_path):
    f = Finto()
    c = _app(tmp_path, f)
    l = _carica(c, togli_sax="true", veloce="true", testo="la luna", senza_internet="true").json()
    _aspetta(c, l["id"], "pronta")
    assert f.chiamate[0][1] == Opzioni(qualita="veloce", togli_sax=True,
                                       testo_incollato="la luna", testo_online=False)
    l = _carica(c, "due.mp3").json()
    _aspetta(c, l["id"], "pronta")
    assert f.chiamate[1][1] == Opzioni()


def test_uno_alla_volta(tmp_path):
    f = Finto()
    f.attesa = threading.Event()
    c = _app(tmp_path, f)
    a = _carica(c, "a.mp3").json()
    assert f.partito.wait(5)
    b = _carica(c, "b.mp3").json()
    stati = {l["id"]: l["stato"] for l in c.get("/api/lavori").json()}
    assert stati == {a["id"]: "in_corso", b["id"]: "in_coda"}
    assert len(f.chiamate) == 1
    f.attesa.set()
    _aspetta(c, b["id"], "pronta")
    assert len(f.chiamate) == 2


def test_errore_leggio_e_coda_continua(tmp_path):
    f = Finto()
    f.errore = {"cattivo": ErroreLeggio("Il file non e' un audio valido")}
    c = _app(tmp_path, f)
    a = _carica(c, "cattivo.txt").json()
    b = _carica(c, "buono.mp3").json()
    e = _aspetta(c, a["id"], "errore")
    assert e["messaggio"] == "Il file non e' un audio valido"
    _aspetta(c, b["id"], "pronta")
    assert [p.name for p in (tmp_path / a["id"]).iterdir()] == ["lavoro.json"]
    assert c.get("/api/canzoni").json()[0]["id"] == b["id"]


def test_errore_imprevisto(tmp_path):
    f = Finto()
    f.errore = {"rotto": RuntimeError("boom")}
    c = _app(tmp_path, f)
    a = _carica(c, "rotto.mp3").json()
    assert _aspetta(c, a["id"], "errore")["messaggio"] == "Errore imprevisto: boom"


def test_riavvio_marca_interrotto(tmp_path):
    for id, stato in [("a-111111", "in_corso"), ("b-222222", "in_coda")]:
        d = tmp_path / id
        d.mkdir()
        (d / "parziale.mp3").write_bytes(b"x")
        (d / "lavoro.json").write_text(json.dumps(
            {"id": id, "titolo": id, "stato": stato, "passo": "x", "avanzamento": 0.3,
             "messaggio": ""}), encoding="utf-8")
    c = _app(tmp_path, Finto())
    lavori = {l["id"]: l for l in c.get("/api/lavori").json()}
    assert {l["stato"] for l in lavori.values()} == {"errore"}
    assert [p.name for p in (tmp_path / "a-111111").iterdir()] == ["lavoro.json"]
    assert lavori["a-111111"]["messaggio"] == "Elaborazione interrotta, ricaricala"
    # una canzone gia' pronta non viene toccata
    assert c.delete("/api/lavori/a-111111").status_code == 204
    assert not (tmp_path / "a-111111").exists()
    assert c.delete("/api/lavori/zzz").status_code == 404


def test_elimina_solo_errori(tmp_path):
    f = Finto()
    c = _app(tmp_path, f)
    l = _carica(c).json()
    _aspetta(c, l["id"], "pronta")
    assert c.delete(f"/api/lavori/{l['id']}").status_code == 409
    assert (tmp_path / l["id"]).is_dir()


def test_file_troppo_grande_413(tmp_path, monkeypatch):
    monkeypatch.setattr(modulo_coda, "LIMITE_BYTE", 10)
    f = Finto()
    c = _app(tmp_path, f)
    r = c.post("/api/canzoni", files={"file": ("x.mp3", b"0123456789ABC")})
    assert r.status_code == 413
    assert r.json()["errore"] == "File troppo grande"
    assert list(tmp_path.iterdir()) == [] and f.chiamate == []


def test_slug_id(tmp_path):
    c = _app(tmp_path, Finto())
    l = _carica(c, "Mr. Saxobeat (Radio Edit).mp3").json()
    assert re.fullmatch(r"mr-saxobeat-radio-edit-[0-9a-f]{6}", l["id"])
    lungo = _carica(c, "a" * 100 + ".mp3").json()["id"]
    assert re.fullmatch(r"a{40}-[0-9a-f]{6}", lungo)
    assert re.fullmatch(r"canzone-[0-9a-f]{6}", _carica(c, "???.mp3").json()["id"])


def test_caricato_con_nome_del_motore(tmp_path):
    """Un upload chiamato base.mp3 non deve toccare i file prodotti dal motore."""
    visto = {}

    def elabora(sorgente, cartella, opzioni, progresso):
        visto["titolo"] = sorgente.stem
        (cartella / "base.mp3").write_bytes(b"generato")
        (cartella / "originale.mp3").write_bytes(b"copia")
        salva_json(_song(cartella.name), cartella / "song.json")

    c = _app(tmp_path, elabora)
    l = _carica(c, "base.mp3").json()
    _aspetta(c, l["id"], "pronta")
    assert visto["titolo"] == "base"
    assert (tmp_path / l["id"] / "base.mp3").read_bytes() == b"generato"
    assert (tmp_path / l["id"] / "originale.mp3").read_bytes() == b"copia"
    assert not (tmp_path / l["id"] / ".caricato").exists()
