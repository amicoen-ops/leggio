"""Server: modifiche a mano, copia dell'originale e «Torna all'originale»."""
import json

import pytest
from fastapi.testclient import TestClient

from leggio.modello import carica_json, salva_json
from leggio.server.app import crea_app
from test_modifica import _canzone


@pytest.fixture
def cartella(tmp_path):
    d = tmp_path / "prova"
    d.mkdir()
    salva_json(_canzone(), d / "song.json")
    return tmp_path


@pytest.fixture
def client(cartella):
    return TestClient(crea_app(cartella))


def test_modifica_salva_e_tiene_l_originale(client, cartella):
    assert client.get("/api/canzoni/prova").json()["modificata"] is False
    r = client.post("/api/canzoni/prova/modifica",
                    json={"op": "accordo", "riga": 1, "parola": 2, "simbolo": "Dm"})
    assert r.status_code == 200 and r.json() == {"modificata": True}
    d = cartella / "prova"
    assert carica_json(d / "song.json").righe[1].accordi[2] == "Dm"
    assert carica_json(d / "song.originale.json").righe[1].accordi[2] == "Am"
    assert "<score-partwise" in (d / "melodia.musicxml").read_text(encoding="utf-8")
    assert client.get("/api/canzoni/prova").json()["modificata"] is True
    vista = client.get("/api/canzoni/prova/vista").json()
    assert vista["righe"][1]["parole"][2]["accordo"] == "Dm"


def test_la_copia_dell_originale_resta_quella_della_prima_modifica(client, cartella):
    for simbolo in ["Dm", "Em"]:
        client.post("/api/canzoni/prova/modifica",
                    json={"op": "accordo", "riga": 1, "parola": 2, "simbolo": simbolo})
    d = cartella / "prova"
    assert carica_json(d / "song.json").righe[1].accordi[2] == "Em"
    assert carica_json(d / "song.originale.json").righe[1].accordi[2] == "Am"


def test_accordo_scelto_sullo_strumento_mostrato(client):
    client.post("/api/canzoni/prova/modifica",
                json={"op": "accordo", "riga": 0, "parola": 2, "simbolo": "E", "strumento": "sib"})
    assert client.get("/api/canzoni/prova/vista").json()["righe"][0]["parole"][2]["accordo"] == "D"
    assert client.get("/api/canzoni/prova/vista?strumento=sib").json()[
        "righe"][0]["parole"][2]["accordo"] == "E"


def test_ripristina(client, cartella):
    assert client.post("/api/canzoni/prova/ripristina").status_code == 404
    client.post("/api/canzoni/prova/modifica", json={"op": "testo", "riga": 0, "testo": "a b"})
    r = client.post("/api/canzoni/prova/ripristina")
    assert r.status_code == 200 and r.json() == {"modificata": False}
    d = cartella / "prova"
    assert not (d / "song.originale.json").exists()
    assert carica_json(d / "song.json").parole[0].testo == "uno"


@pytest.mark.parametrize("corpo", [
    {"op": "accordo", "riga": 9, "parola": 0, "simbolo": "C"},
    {"op": "accordo", "riga": 0, "parola": 0, "simbolo": "boh"},
    {"op": "testo", "riga": 0, "testo": ""},
    {"op": "spartito", "griglia": 5},
    {"op": "nessuna"},
    ["non", "un", "oggetto"],
])
def test_errori_in_italiano_e_nessun_salvataggio(client, cartella, corpo):
    prima = (cartella / "prova" / "song.json").read_text(encoding="utf-8")
    r = client.post("/api/canzoni/prova/modifica", json=corpo)
    assert r.status_code == 422 and isinstance(r.json()["errore"], str)
    assert (cartella / "prova" / "song.json").read_text(encoding="utf-8") == prima
    assert not (cartella / "prova" / "song.originale.json").exists()


def test_json_non_valido(client):
    r = client.post("/api/canzoni/prova/modifica", content=b"{rotto",
                    headers={"Content-Type": "application/json"})
    assert r.status_code == 422


def test_canzone_che_non_c_e(client):
    assert client.post("/api/canzoni/nessuna/modifica", json={"op": "testo"}).status_code == 404
    assert client.post("/api/canzoni/nessuna/ripristina").status_code == 404


def test_impostazioni_dello_spartito(client):
    assert client.get("/api/canzoni/prova/spartito/impostazioni?strumento=concert").json() == \
        {"griglia": 8, "ottava": 0, "automatica": True}
    client.post("/api/canzoni/prova/modifica",
                json={"op": "spartito", "griglia": 16, "ottava": -1, "strumento": "mib"})
    assert client.get("/api/canzoni/prova/spartito/impostazioni?strumento=mib").json() == \
        {"griglia": 16, "ottava": -1, "automatica": False}
    assert client.get("/api/canzoni/prova/spartito/impostazioni?strumento=x").status_code == 422
    client.post("/api/canzoni/prova/modifica",
                json={"op": "spartito", "ottava_automatica": True, "strumento": "mib"})
    assert client.get("/api/canzoni/prova/spartito/impostazioni?strumento=mib").json()[
        "automatica"] is True


def test_nessun_file_temporaneo_resta_nella_cartella(client, cartella):
    client.post("/api/canzoni/prova/modifica", json={"op": "testo", "riga": 0, "testo": "a b c d"})
    nomi = sorted(p.name for p in (cartella / "prova").iterdir())
    assert nomi == ["melodia.musicxml", "song.json", "song.originale.json"]
    json.loads((cartella / "prova" / "song.json").read_text(encoding="utf-8"))
