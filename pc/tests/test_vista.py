"""Test della vista per strumento e delle rotte vista, spartito e mixer."""
import json

import pytest
from fastapi.testclient import TestClient

from leggio.modello import Accordo, Nota, Parola, Riga, Ritmo, Song, Traccia, salva_json
from leggio.server.app import crea_app
from leggio.vista import vista


def _song(tracce=None, tonalita="F"):
    r1 = [Parola("la", 1.0, 1.5), Parola("luna", 1.5, 2.0)]
    r3 = [Parola("sole", 6.0, 6.5)]
    righe = [Riga(r1, {0: "F", 1: "N"}, []),
             Riga([], {}, ["Am", "N", "Dm"]),
             Riga(r3, {0: "Am"}, [])]
    ritmo = Ritmo(120.0, [i * 0.5 for i in range(32)], [i * 2.0 for i in range(8)], 4)
    return Song(1, "prova", "Prova", "Artista Finto", 12.0, tonalita, ritmo,
                [Accordo(0.0, 2.0, "F"), Accordo(2.0, 3.0, "N"), Accordo(3.0, 6.0, "Am")],
                r1 + r3, righe, [Nota(65, 1.0, 1.5), Nota(69, 1.5, 2.0)], 8,
                "incollato",
                [Traccia("base", "Base", "base.mp3", 1.0)] if tracce is None else tracce)


def test_vista_mib_trasposta():
    v = vista(_song(), "mib")
    assert v["strumento"] == "mib"
    assert v["tonalita"] == "D"
    assert v["righe"][0]["parole"][0]["accordo"] == "D"
    assert v["accordi"][0] == {"inizio": 0.0, "fine": 2.0, "simbolo": "D"}
    assert "ukulele" not in v


def test_vista_senza_N():
    v = vista(_song(), "concert")
    assert v["righe"][0]["parole"][1]["accordo"] is None
    assert v["righe"][1]["strumentale"] == ["Am", "Dm"]
    assert [a["simbolo"] for a in v["accordi"]] == ["F", "Am"]
    assert "N" not in json.dumps(v)


def test_vista_doremi():
    v = vista(_song(), "concert", doremi=True)
    assert v["righe"][2]["parole"][0]["accordo"] == "Lam"
    assert v["righe"][1]["strumentale"] == ["Lam", "Rem"]
    assert v["accordi"][1]["simbolo"] == "Lam"


def test_vista_ukulele_diagrammi():
    v = vista(_song(), "ukulele")
    assert v["ukulele"] == {"F": [2, 0, 1, 0], "Am": [2, 0, 0, 0], "Dm": [2, 2, 1, 0]}
    assert v["tonalita"] == "F"


def test_righe_con_inizio_e_fine():
    righe = vista(_song(), "concert")["righe"]
    assert (righe[0]["inizio"], righe[0]["fine"]) == (1.0, 2.0)
    assert (righe[1]["inizio"], righe[1]["fine"]) == (2.0, 6.0)  # strumentale
    assert (righe[2]["inizio"], righe[2]["fine"]) == (6.0, 6.5)


def test_riga_strumentale_prima_e_ultima():
    song = _song()
    song.righe = [Riga([], {}, ["F"]), song.righe[0], Riga([], {}, ["Am"])]
    righe = vista(song, "concert")["righe"]
    assert (righe[0]["inizio"], righe[0]["fine"]) == (0.0, 1.0)
    assert (righe[2]["inizio"], righe[2]["fine"]) == (2.0, 12.0)


def test_vista_canzone_senza_tracce(tmp_path):
    d = tmp_path / "vecchia"
    d.mkdir()
    salva_json(_song(tracce=[]), d / "song.json")
    c = TestClient(crea_app(tmp_path))
    assert c.get("/api/canzoni/vecchia/vista?strumento=sib&doremi=0").status_code == 200
    r = c.put("/api/canzoni/vecchia/mixer", json={"base": 1.0, "voce": 0.0})
    assert r.status_code == 200
    assert c.put("/api/canzoni/vecchia/mixer", json={"sax": 0.5}).status_code == 422


@pytest.fixture
def client(tmp_path):
    d = tmp_path / "prova"
    d.mkdir()
    salva_json(_song(), d / "song.json")
    return TestClient(crea_app(tmp_path))


def test_rotta_vista(client):
    r = client.get("/api/canzoni/prova/vista?strumento=mib&doremi=1")
    assert r.status_code == 200
    assert r.json()["righe"][0]["parole"][0]["accordo"] == "Re"
    assert client.get("/api/canzoni/prova/vista?strumento=tromba").status_code == 422
    assert client.get("/api/canzoni/nuova/vista").status_code == 404


def test_mixer_salvato_e_letto(client, tmp_path):
    r = client.put("/api/canzoni/prova/mixer", json={"base": 0.4})
    assert r.status_code == 200
    assert json.loads((tmp_path / "prova" / "mixer.json").read_text()) == {"base": 0.4}
    assert client.get("/api/canzoni/prova").json()["mixer"] == {"base": 0.4}
    assert client.put("/api/canzoni/nuova/mixer", json={"base": 0.4}).status_code == 404


@pytest.mark.parametrize("corpo", [{"base": 1.5}, {"base": -0.1}, {"base": "alto"},
                                   {"base": True}, {"altro": 0.5}, [0.5], {"base": None}])
def test_mixer_volume_fuori_intervallo_422(client, tmp_path, corpo):
    assert client.put("/api/canzoni/prova/mixer", json=corpo).status_code == 422
    assert not (tmp_path / "prova" / "mixer.json").exists()


def test_spartito_xml(client):
    r = client.get("/api/canzoni/prova/spartito?strumento=sib")
    assert r.status_code == 200
    assert r.headers["content-type"].startswith("application/vnd.recordare.musicxml+xml")
    assert "<score-partwise" in r.text
    assert client.get("/api/canzoni/prova/spartito?strumento=x").status_code == 422


def test_rotta_battute(client):
    r = client.get("/api/canzoni/prova/spartito/battute")
    assert r.status_code == 200
    j = r.json()
    assert "metro" not in j  # il client non lo usa
    assert [b["numero"] for b in j["battute"]] == [1]
    assert j["battute"][0]["inizio"] == 0.0 and j["battute"][0]["fine"] == 2.0
    assert j["battute"][0]["quarti"] == 4.0
    assert client.get("/api/canzoni/nuova/spartito/battute").status_code == 404


def test_rotta_battute_canzone_senza_note(tmp_path):
    d = tmp_path / "muta"
    d.mkdir()
    song = _song()
    song.note = []
    salva_json(song, d / "song.json")
    r = TestClient(crea_app(tmp_path)).get("/api/canzoni/muta/spartito/battute")
    assert r.status_code == 200
    assert r.json() == {"battute": []}
