"""Server: libreria, file con Range, indice e IP LAN (testi inventati, audio finto)."""
import socket

import pytest
from fastapi.testclient import TestClient

from leggio import __main__ as cli
from leggio.modello import Accordo, Parola, Riga, Ritmo, Song, Traccia, salva_json
from leggio.server import libreria
from leggio.server.app import crea_app


def _song(id: str, titolo: str) -> Song:
    parole = [Parola("la", 0.0, 0.5), Parola("luna", 0.5, 1.0)]
    return Song(1, id, titolo, "Artista Finto", 12.0, "C",
                Ritmo(120.0, [0.0, 0.5], [0.0], 4),
                [Accordo(0.0, 1.0, "C")], parole,
                [Riga(parole, {0: "C"}, [])], [], 8,
                "incollato", [Traccia("base", "Base", "base.mp3", 1.0)])


@pytest.fixture
def client(tmp_path):
    for id, titolo in [("zeta", "Zeta"), ("alfa-1", "Alfa")]:
        d = tmp_path / id
        d.mkdir()
        salva_json(_song(id, titolo), d / "song.json")
        (d / "base.mp3").write_bytes(bytes(range(40)))
    (tmp_path / "in-corso").mkdir()  # senza song.json: non è pronta
    (tmp_path / "segreto.txt").write_text("fuori", encoding="utf-8")
    return TestClient(crea_app(tmp_path))


def test_elenco_e_dettaglio(client):
    voci = client.get("/api/canzoni").json()
    assert [v["id"] for v in voci] == ["alfa-1", "zeta"]
    assert voci[0] == {"id": "alfa-1", "titolo": "Alfa", "artista": "Artista Finto",
                       "durata": 12.0, "tonalita": "C", "fonte_testo": "incollato",
                       "tracce": ["base"]}
    d = client.get("/api/canzoni/alfa-1").json()
    assert d["titolo"] == "Alfa" and d["mixer"] == {}
    assert client.get("/api/canzoni/nuova").json() == {"errore": "Canzone non trovata"}
    assert client.get("/api/canzoni/nuova").status_code == 404


def test_elenco_salta_nomi_non_validi(client, tmp_path):
    # Call_Me non si potrebbe aprire né eliminare: non compare nell'elenco
    for nome in ["Call_Me", "Una Canzone"]:
        d = tmp_path / nome
        d.mkdir()
        salva_json(_song(nome, "Non valida"), d / "song.json")
    assert [v["id"] for v in client.get("/api/canzoni").json()] == ["alfa-1", "zeta"]
    assert client.get("/api/canzoni/Call_Me").status_code == 404


def test_mixer_salvato(client, tmp_path):
    (tmp_path / "alfa-1" / "mixer.json").write_text('{"base": 0.5}', encoding="utf-8")
    assert client.get("/api/canzoni/alfa-1").json()["mixer"] == {"base": 0.5}


def test_file_con_range(client):
    r = client.get("/api/canzoni/alfa-1/file/base.mp3", headers={"Range": "bytes=0-9"})
    assert r.status_code == 206
    assert r.content == bytes(range(10))


def test_nome_file_fuori_cartella_404(client):
    assert client.get("/api/canzoni/alfa-1/file/../song.json").status_code == 404
    assert client.get("/api/canzoni/alfa-1/file/%2e%2e/x").status_code == 404
    assert client.get("/api/canzoni/alfa-1/file/%2e%2e%2fsegreto.txt").status_code == 404
    assert client.get("/api/canzoni/alfa-1/file/non-esiste.mp3").status_code == 404


def test_id_non_valido_404(client):
    assert client.get("/api/canzoni/Alfa_1").status_code == 404
    assert client.get("/api/canzoni/%2e%2e").status_code == 404
    assert client.delete("/api/canzoni/%2e%2e").status_code == 404


def test_libreria_errori(tmp_path):
    with pytest.raises(ValueError):
        libreria.carica("../x", tmp_path)
    with pytest.raises(KeyError):
        libreria.carica("manca", tmp_path)


def test_elimina(client, tmp_path):
    assert client.delete("/api/canzoni/zeta").status_code == 204
    assert not (tmp_path / "zeta").exists()
    assert client.delete("/api/canzoni/zeta").status_code == 404
    assert [v["id"] for v in client.get("/api/canzoni").json()] == ["alfa-1"]


def test_indice_servito(client):
    r = client.get("/")
    assert r.status_code == 200 and "Leggio" in r.text


def test_cartella_da_variabile(monkeypatch, tmp_path):
    monkeypatch.setenv("LEGGIO_CANZONI", str(tmp_path / "x" / "canzoni"))
    c = libreria.cartella_canzoni()
    assert c == tmp_path / "x" / "canzoni" and c.is_dir()


def test_cartella_nei_documenti_veri(monkeypatch, tmp_path):
    # su Windows i Documenti possono essere spostati (OneDrive): si chiede la cartella vera
    monkeypatch.delenv("LEGGIO_CANZONI", raising=False)
    monkeypatch.setattr(libreria, "_cartella_documenti", lambda: tmp_path / "OneDrive" / "Documenti")
    c = libreria.cartella_canzoni()
    assert c == tmp_path / "OneDrive" / "Documenti" / "Leggio" / "canzoni" and c.is_dir()


def test_documenti_non_creabili_ripiego_nella_home(monkeypatch, tmp_path):
    monkeypatch.delenv("LEGGIO_CANZONI", raising=False)
    bloccato = tmp_path / "file"
    bloccato.write_text("non una cartella")
    monkeypatch.setattr(libreria, "_cartella_documenti", lambda: bloccato / "Documents")
    monkeypatch.setattr(libreria.Path, "home", classmethod(lambda cls: tmp_path / "home"))
    c = libreria.cartella_canzoni()
    assert c == tmp_path / "home" / "Leggio" / "canzoni" and c.is_dir()


def test_ip_lan_ripiego(monkeypatch):
    class Rotto:
        def __init__(self, *a, **k):
            raise OSError("nessuna rete")

    monkeypatch.setattr(socket, "socket", Rotto)
    assert cli._ip_lan() == "127.0.0.1"


def test_dettaglio_usa_il_nome_della_cartella_come_id(client, tmp_path):
    (tmp_path / "zeta").rename(tmp_path / "zeta-copia")
    assert client.get("/api/canzoni/zeta-copia").json()["id"] == "zeta-copia"
