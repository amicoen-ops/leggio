"""Test della pipeline completa con i modelli sostituiti da finti."""
import subprocess
import sys

import numpy as np
import pytest
import soundfile as sf

from leggio import pipeline
from leggio.modello import Accordo, Nota, Parola, Ritmo, carica_json
from leggio.pipeline import Opzioni, elabora

SR = 44100


@pytest.fixture
def mix(tmp_path):
    t = np.arange(SR * 12) / SR
    y = 0.3 * np.sin(2 * np.pi * 220 * t)
    p = tmp_path / "sintetico.wav"
    sf.write(str(p), np.stack([y, y], axis=1), SR)
    return p


@pytest.fixture
def finti(monkeypatch):
    chiamate = {"estendi": []}

    def separa(wav, cartella, qualita="alta", progresso=lambda p: None):
        chiamate["qualita"] = qualita
        y, sr = sf.read(str(wav))
        progresso(0.5)
        base, voce = cartella / "base.wav", cartella / "voce.wav"
        sf.write(str(base), y, sr)
        sf.write(str(voce), y, sr)
        progresso(1.0)
        return base, voce

    ritmo = Ritmo(120.0, [2.0 + 0.5 * i for i in range(20)], [2.0 + 2.0 * i for i in range(5)], 4)

    esteso = Ritmo(120.0, [0.0] + ritmo.beats, [0.0] + ritmo.downbeats, 4)
    chiamate["esteso"] = esteso

    def estendi(r, t):
        chiamate["estendi"].append(t)
        return esteso

    parole = [Parola("ciao", 3.0, 3.4), Parola("mondo", 3.5, 4.0), Parola("bello", 5.0, 5.5)]
    monkeypatch.setattr(pipeline.separazione, "separa", separa)
    monkeypatch.setattr(pipeline.ritmo, "analizza_ritmo", lambda w: ritmo)
    monkeypatch.setattr(pipeline.ritmo, "estendi_indietro", estendi)
    monkeypatch.setattr(pipeline.accordi, "riconosci_accordi",
                        lambda w: [Accordo(2.0, 6.0, "C"), Accordo(6.0, 10.0, "G")])
    def pulisci(g, r):
        chiamate["pulisci"] = r
        return g

    monkeypatch.setattr(pipeline.accordi, "pulisci_accordi", pulisci)
    orig_componi = pipeline.aggancio.componi_righe

    def componi(righe, acc, r):
        chiamate["componi"] = r
        return orig_componi(righe, acc, r)

    monkeypatch.setattr(pipeline.aggancio, "componi_righe", componi)

    def trascrivi(voce, lingua=None, modello="x"):
        chiamate["trascrivi"] = (lingua, modello)
        return list(parole)

    def allinea_con_righe(voce, testo, lingua=None, modello="x"):
        chiamate["allinea"] = testo
        return list(parole), [2]

    monkeypatch.setattr(pipeline.testo, "trascrivi", trascrivi)
    monkeypatch.setattr(pipeline.testo, "allinea_con_righe", allinea_con_righe)
    monkeypatch.setattr(pipeline.melodia, "altezza",
                        lambda v: (np.zeros(3), np.zeros(3), np.zeros(3)))
    monkeypatch.setattr(pipeline.melodia, "segmenta",
                        lambda t, f, c: [Nota(60, 2.5, 3.0), Nota(62, 3.0, 3.5), Nota(64, 5.0, 5.5)])
    chiamate["parole"] = parole
    return chiamate


def test_cartella_completa(tmp_path, mix, finti):
    song = elabora(mix, tmp_path / "c")
    assert {p.name for p in (tmp_path / "c").iterdir()} == {
        "originale.wav", "base.mp3", "voce.mp3", "song.json", "melodia.musicxml"}
    assert carica_json(tmp_path / "c" / "song.json") == song
    assert song.tonalita and song.accordi and song.note and song.righe
    assert "<score-partwise" in (tmp_path / "c" / "melodia.musicxml").read_text(encoding="utf-8")


def test_estendi_una_sola_volta_col_primo_inizio(tmp_path, mix, finti):
    elabora(mix, tmp_path / "c")
    assert finti["estendi"] == [2.5]  # nota 2.5 < parola 3.0
    song = carica_json(tmp_path / "c" / "song.json")
    assert finti["pulisci"] is finti["esteso"] and finti["componi"] is finti["esteso"]
    assert song.ritmo == finti["esteso"]


def test_qualita_e_lingua_passate(tmp_path, mix, finti):
    elabora(mix, tmp_path / "c", Opzioni(qualita="veloce", lingua="it"))
    assert finti["qualita"] == "veloce"
    assert finti["trascrivi"][0] == "it"


def test_testo_incollato_usa_allineamento_e_righe(tmp_path, mix, finti):
    song = elabora(mix, tmp_path / "c", Opzioni(testo_incollato="ciao mondo\nbello"))
    assert "trascrivi" not in finti and finti["allinea"] == "ciao mondo\nbello"
    cantate = [[p.testo for p in r.parole] for r in song.righe if r.parole]
    assert cantate == [["ciao", "mondo"], ["bello"]]


def test_avanzamento_cresce_fino_a_1(tmp_path, mix, finti):
    visti = []
    elabora(mix, tmp_path / "c", progresso=lambda m, f: visti.append((m, f)))
    frazioni = [f for _, f in visti]
    assert frazioni == sorted(frazioni) and frazioni[-1] == pytest.approx(1.0)
    assert 0 <= frazioni[0] <= 0.02
    messaggi = list(dict.fromkeys(m for m, _ in visti))
    assert messaggi == ["Preparo l'audio", "Separo la voce", "Cerco il tempo",
                        "Riconosco gli accordi", "Trascrivo il testo",
                        "Leggo la melodia", "Scrivo lo spartito"]


def test_senza_cantato_non_crolla(tmp_path, mix, finti, monkeypatch):
    monkeypatch.setattr(pipeline.testo, "trascrivi", lambda *a, **k: [])
    monkeypatch.setattr(pipeline.melodia, "segmenta", lambda *a, **k: [])
    song = elabora(mix, tmp_path / "c")
    assert song.note == [] and finti["estendi"] == []


def test_cli_file_corrotto_codice_2(tmp_path):
    cattivo = tmp_path / "x.mp3"
    cattivo.write_bytes(b"non sono audio")
    r = subprocess.run([sys.executable, "-m", "leggio", "elabora", str(cattivo),
                        "--out", str(tmp_path / "o")], capture_output=True, text=True)
    assert r.returncode == 2
    assert "File audio non leggibile" in r.stdout + r.stderr


def test_cli_testo_mancante_codice_2(tmp_path, mix):
    r = subprocess.run([sys.executable, "-m", "leggio", "elabora", str(mix), "--out",
                        str(tmp_path / "o"), "--testo", str(tmp_path / "nonce.txt")],
                       capture_output=True, text=True)
    assert r.returncode == 2 and "Traceback" not in r.stderr and "testo" in r.stderr
