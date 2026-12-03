"""Test della pipeline completa con i modelli sostituiti da finti."""
import subprocess
import sys

import numpy as np
import pytest
import soundfile as sf

from leggio import pipeline
from leggio.__main__ import main
from leggio.modello import Accordo, Nota, Parola, Ritmo, carica_json, tracce_predefinite
from leggio.pipeline import Opzioni, elabora
from leggio.ritmo import analizza_ritmo as _analizza_ritmo_vero
from leggio.testo_online import TestoOnline as Online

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
    def separa_cori(voce, cartella, progresso=lambda p: None):
        chiamate["cori"] = voce.name
        progresso(1.0)
        y, sr = sf.read(str(voce))
        a, b = cartella / "voce_solista.wav", cartella / "cori.wav"
        # livelli diversi: i test controllano quale file finisce in quale mp3
        sf.write(str(a), y * 0.1, sr)
        sf.write(str(b), y, sr)
        return a, b

    def togli_sax(base, cartella, progresso=lambda p: None):
        chiamate["sax"] = base.name
        progresso(1.0)
        y, sr = sf.read(str(base))
        a, b = cartella / "sax.wav", cartella / "base_senza_sax.wav"
        sf.write(str(a), y * 0.1, sr)
        sf.write(str(b), y, sr)
        return a, b

    monkeypatch.setattr(pipeline.separazione, "separa", separa)
    monkeypatch.setattr(pipeline.separazione, "separa_cori", separa_cori)
    monkeypatch.setattr(pipeline.separazione, "togli_sax", togli_sax)
    def analizza_ritmo(base):
        chiamate["base_ritmo"] = base.name
        return ritmo

    monkeypatch.setattr(pipeline.ritmo, "analizza_ritmo", analizza_ritmo)
    monkeypatch.setattr(pipeline.ritmo, "estendi_indietro", estendi)
    def riconosci_accordi(wav):
        chiamate["audio_accordi"] = wav.name
        return [Accordo(2.0, 6.0, "C"), Accordo(6.0, 10.0, "G")]

    monkeypatch.setattr(pipeline.accordi, "riconosci_accordi", riconosci_accordi)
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
        chiamate["voce_testo"] = voce.name
        return list(parole)

    def allinea_con_righe(voce, testo, lingua=None, modello="x"):
        chiamate["allinea"] = testo
        chiamate["voce_testo"] = voce.name
        return list(chiamate.get("allineate", parole)), list(chiamate["a_capo"])

    chiamate["a_capo"] = [2]
    chiamate["online"] = None  # testo restituito dalla ricerca finta (niente rete nei test)

    def cerca_testo(titolo, artista, durata):
        chiamate["cerca"] = (titolo, artista, durata)
        return chiamate["online"]

    monkeypatch.setattr(pipeline.testo_online, "cerca_testo", cerca_testo)
    monkeypatch.setattr(pipeline.testo, "lingua_cantata", lambda voce, modello="x": "it")
    monkeypatch.setattr(pipeline.testo, "allinea_tratto", lambda *a, **k: ([], 0.0))

    monkeypatch.setattr(pipeline.testo, "trascrivi", trascrivi)
    monkeypatch.setattr(pipeline.testo, "allinea_con_righe", allinea_con_righe)
    def altezza(v):
        chiamate["voce_melodia"] = v.name
        return np.zeros(3), np.zeros(3), np.zeros(3)

    monkeypatch.setattr(pipeline.melodia, "altezza", altezza)

    monkeypatch.setattr(pipeline.melodia, "segmenta",
                        lambda t, f, c: [Nota(60, 2.5, 3.0), Nota(62, 3.0, 3.5), Nota(64, 5.0, 5.5)])
    chiamate["parole"] = parole
    monkeypatch.setattr(pipeline, "pesi_mancanti", lambda qualita, togli_sax=False: [])  # pesi finti: non servono
    return chiamate


def test_cartella_completa(tmp_path, mix, finti):
    song = elabora(mix, tmp_path / "c")
    assert {p.name for p in (tmp_path / "c").iterdir()} == {
        "originale.wav", "base.mp3", "voce.mp3", "voce_solista.mp3", "cori.mp3", "song.json",
        "melodia.musicxml"}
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
    assert messaggi == ["Preparo l'audio", "Separo la voce", "Separo i cori", "Cerco il tempo",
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


def _lrc(finti, inizi, tempi):
    """Testo LRC finto di una parola per riga, allineato agli `inizi` dati."""
    finti["online"] = Online([f"w{k}" for k in range(len(tempi))], tempi, "lrclib")
    finti["allineate"] = [Parola(f"w{k}", t, t + 0.4) for k, t in enumerate(inizi)]
    finti["a_capo"] = list(range(1, len(inizi)))


def test_testo_online_sincronizzato(tmp_path, mix, finti, monkeypatch):
    monkeypatch.setattr(pipeline.testo_online, "leggi_tag", lambda f: ("Canzone Finta", "I Finti"))
    _lrc(finti, [3.0, 4.0, 5.0, 6.0], [3.0, 4.0, 5.0, 6.0])
    song = elabora(mix, tmp_path / "c")
    assert finti["cerca"][:2] == ("Canzone Finta", "I Finti")
    assert finti["cerca"][2] == pytest.approx(12.0)
    assert "trascrivi" not in finti and finti["allinea"] == "w0\nw1\nw2\nw3"
    assert song.fonte_testo == "lrclib" and (song.titolo, song.artista) == ("Canzone Finta", "I Finti")
    assert (tmp_path / "c" / "testo.lrc").read_text(encoding="utf-8") == \
        "[00:03.00]w0\n[00:04.00]w1\n[00:05.00]w2\n[00:06.00]w3\n"
    assert [[p.testo for p in r.parole] for r in song.righe if r.parole] == [["w0"], ["w1"], ["w2"], ["w3"]]
    assert carica_json(tmp_path / "c" / "song.json").fonte_testo == "lrclib"


def test_testo_online_riga_sbagliata_presa_da_lrc(tmp_path, mix, finti):
    _lrc(finti, [3.0, 4.0, 5.0, 5.2], [3.0, 4.0, 5.0, 9.0])
    song = elabora(mix, tmp_path / "c")
    assert song.fonte_testo == "lrclib"
    assert [p.inizio for p in song.parole] == pytest.approx([3.0, 4.0, 5.0, 9.0])


def test_testo_online_non_sincronizzato(tmp_path, mix, finti):
    finti["online"] = Online(["ciao mondo", "bello"], None, "lrclib")
    song = elabora(mix, tmp_path / "c")
    assert song.fonte_testo == "lrclib" and song.parole == finti["parole"]
    assert (tmp_path / "c" / "testo.txt").read_text(encoding="utf-8") == "ciao mondo\nbello\n"
    assert not (tmp_path / "c" / "testo.lrc").exists()


def test_testo_online_sbagliato_ricade_su_whisper(tmp_path, mix, finti, caplog):
    _lrc(finti, [3.0, 3.5, 4.0, 4.5], [1.0, 6.0, 9.5, 11.0])
    song = elabora(mix, tmp_path / "c")
    assert "trascrivi" in finti and song.fonte_testo == "voce"
    assert "LRCLIB" in caplog.text and "voce" in caplog.text


def test_testo_incollato_prima_di_lrclib(tmp_path, mix, finti):
    finti["online"] = Online(["altro"], [3.0], "lrclib")
    song = elabora(mix, tmp_path / "c", Opzioni(testo_incollato="ciao mondo\nbello"))
    assert "cerca" not in finti and song.fonte_testo == "incollato"


def test_senza_internet_niente_ricerca(tmp_path, mix, finti):
    finti["online"] = Online(["altro"], [3.0], "lrclib")
    song = elabora(mix, tmp_path / "c", Opzioni(testo_online=False))
    assert "cerca" not in finti and "trascrivi" in finti and song.fonte_testo == "voce"


def test_niente_su_lrclib_usa_whisper(tmp_path, mix, finti):
    song = elabora(mix, tmp_path / "c")
    assert "cerca" in finti and "trascrivi" in finti and song.fonte_testo == "voce"
    assert song.titolo == "sintetico" and song.artista == ""


@pytest.mark.parametrize("fonte, file, attesa", [
    ("lrclib", "testo.lrc", "Testo: LRCLIB (sincronizzato)"),
    ("lrclib", "testo.txt", "Testo: LRCLIB (non sincronizzato)"),
    ("incollato", None, "Testo: incollato"),
    ("voce", None, "Testo: dalla voce"),
])
def test_cli_riepilogo_fonte_testo(tmp_path, mix, monkeypatch, capsys, fonte, file, attesa):
    from test_modello import esempio_song
    visto = {}

    def elabora_finto(sorgente, cartella, opzioni, progresso):
        visto["opzioni"] = opzioni
        cartella.mkdir(parents=True, exist_ok=True)
        if file:
            (cartella / file).write_text("x", encoding="utf-8")
        song = esempio_song()
        song.fonte_testo = fonte
        return song

    monkeypatch.setattr(pipeline, "elabora", elabora_finto)
    assert main(["elabora", str(mix), "--out", str(tmp_path / "o")]) == 0
    assert attesa in capsys.readouterr().out
    assert visto["opzioni"].testo_online is True


def test_cli_senza_internet(tmp_path, mix, monkeypatch, capsys):
    from test_modello import esempio_song
    visto = {}

    def elabora_finto(sorgente, cartella, opzioni, progresso):
        visto["opzioni"] = opzioni
        return esempio_song()

    monkeypatch.setattr(pipeline, "elabora", elabora_finto)
    assert main(["elabora", str(mix), "--out", str(tmp_path / "o"), "--senza-internet"]) == 0
    assert visto["opzioni"].testo_online is False


def test_testo_online_riga_persa_riallineata(tmp_path, mix, finti, monkeypatch):
    visti = []

    def allinea_tratto(audio16, inizio, fine, riga, lingua, modello="x"):
        visti.append((len(audio16), inizio, fine, riga, lingua))
        return [Parola("w3", 9.2, 9.6)], 0.9

    monkeypatch.setattr(pipeline.testo, "allinea_tratto", allinea_tratto)
    _lrc(finti, [3.0, 4.0, 5.0, 5.2], [3.0, 4.0, 5.0, 9.0])
    song = elabora(mix, tmp_path / "c")
    assert visti == [(12 * 16000, 7.0, 12.0, "w3", "it")]
    assert [(p.testo, p.inizio) for p in song.parole] == [("w0", 3.0), ("w1", 4.0), ("w2", 5.0), ("w3", 9.2)]


def test_errore_nell_allineamento_online_ricade_su_whisper(tmp_path, mix, finti, monkeypatch, caplog):
    def esplode(*a, **k):
        raise RuntimeError("allineatore rotto")

    monkeypatch.setattr(pipeline.testo_online, "allinea_testo", esplode)
    _lrc(finti, [3.0, 4.0, 5.0, 6.0], [3.0, 4.0, 5.0, 6.0])
    song = elabora(mix, tmp_path / "c")
    assert "trascrivi" in finti and song.fonte_testo == "voce"
    assert "LRCLIB" in caplog.text and "allineatore rotto" in caplog.text


def test_elabora_rende_disponibile_ffmpeg(tmp_path, mix, finti, monkeypatch):
    chiamate = []
    monkeypatch.setattr(pipeline.audio, "assicura_ffmpeg", lambda *a: chiamate.append(a))
    elabora(mix, tmp_path / "c")
    assert chiamate == [()]


def test_accordi_scritti_nella_tonalita(tmp_path, mix, finti, monkeypatch):
    monkeypatch.setattr(pipeline.accordi, "riconosci_accordi",
                        lambda w: [Accordo(2.0, 6.0, "A#"), Accordo(6.0, 10.0, "F")])
    monkeypatch.setattr(pipeline.tonalita, "stima_tonalita", lambda acc, note: "F")
    song = elabora(mix, tmp_path / "c")
    assert [a.simbolo for a in song.accordi] == ["Bb", "F"]
    simboli = {s for r in song.righe for s in list(r.accordi.values()) + r.strumentale}
    assert "A#" not in simboli and "Bb" in simboli
    assert [a.simbolo for a in carica_json(tmp_path / "c" / "song.json").accordi] == ["Bb", "F"]
    assert "A#" not in (tmp_path / "c" / "melodia.musicxml").read_text(encoding="utf-8")


def test_scrivi_nella_tonalita():
    from leggio.pipeline import scrivi_nella_tonalita
    acc = [Accordo(0, 1, "A#m7"), Accordo(1, 2, "D#"), Accordo(2, 3, "N"), Accordo(3, 4, "Bb")]
    assert [a.simbolo for a in scrivi_nella_tonalita(acc, "Gm")] == ["Bbm7", "Eb", "N", "Bb"]
    assert [a.simbolo for a in scrivi_nella_tonalita(acc, "E")] == ["A#m7", "D#", "N", "A#"]


def test_pesi_mancanti_errore_in_italiano_prima_della_separazione(tmp_path, mix, finti, monkeypatch):
    from leggio.audio import ErroreLeggio
    mancante = tmp_path / "modelli" / "rmvpe.pt"
    monkeypatch.setattr(pipeline, "pesi_mancanti", lambda qualita, togli_sax=False: [mancante])
    with pytest.raises(ErroreLeggio, match="Mancano i file dei pesi") as e:
        elabora(mix, tmp_path / "c")
    assert "rmvpe.pt" in str(e.value) and str(mancante.parent) in str(e.value)
    assert "qualita" not in finti  # la separazione non è partita
    assert not (tmp_path / "c" / "_mix.wav").exists()


def test_pesi_mancanti_per_qualita(tmp_path, monkeypatch):
    monkeypatch.setattr(pipeline.separazione, "CARTELLA_MODELLI", tmp_path / "sep")
    monkeypatch.setattr(pipeline.accordi, "PESI_BTC", tmp_path / "btc.pt")
    monkeypatch.setattr(pipeline.melodia, "PESI_RMVPE", tmp_path / "rmvpe.pt")
    (tmp_path / "btc.pt").write_bytes(b"x")
    nomi = lambda q: [p.name for p in pipeline.pesi_mancanti(q)]
    assert nomi("alta") == [
        "vocals_mel_band_roformer.ckpt", "vocals_mel_band_roformer.yaml",
        "mel_band_roformer_karaoke_aufr33_viperx_sdr_10.1956.ckpt",
        "mel_band_roformer_karaoke_aufr33_viperx_sdr_10.1956_config.yaml", "rmvpe.pt"]
    assert nomi("veloce") == ["htdemucs.yaml", "955717e8-8726e21a.th", "rmvpe.pt"]


def test_cli_pesi_mancanti_codice_2_senza_traceback(tmp_path, mix, finti, monkeypatch, capsys):
    monkeypatch.setattr(pipeline, "pesi_mancanti", lambda q, s=False: [tmp_path / "btc_model_large_voca.pt"])
    assert main(["elabora", str(mix), "--out", str(tmp_path / "o")]) == 2
    err = capsys.readouterr().err
    assert "btc_model_large_voca.pt" in err and "Traceback" not in err


def test_cli_nessun_battito_codice_2(tmp_path, mix, finti, monkeypatch, capsys):
    from leggio import compat
    monkeypatch.setattr(pipeline.ritmo, "analizza_ritmo", _analizza_ritmo_vero)
    monkeypatch.setattr(compat, "battiti_madmom", lambda wav: np.zeros((0, 2)))
    assert main(["elabora", str(mix), "--out", str(tmp_path / "o")]) == 2
    err = capsys.readouterr().err
    assert "Non trovo il tempo" in err and "Traceback" not in err


def test_cli_errore_imprevisto_codice_1(tmp_path, mix, monkeypatch, capsys):
    def esplode(*a, **k):
        raise RuntimeError("guasto interno")

    monkeypatch.delenv("LEGGIO_DEBUG", raising=False)
    monkeypatch.setattr(pipeline, "elabora", esplode)
    assert main(["elabora", str(mix), "--out", str(tmp_path / "o")]) == 1
    err = capsys.readouterr().err
    assert "Errore imprevisto: guasto interno" in err and "Traceback" not in err
    monkeypatch.setenv("LEGGIO_DEBUG", "1")
    assert main(["elabora", str(mix), "--out", str(tmp_path / "o")]) == 1
    assert "Traceback" in capsys.readouterr().err


@pytest.mark.parametrize("dati", [
    "﻿perché sì\nseconda riga".encode("utf-8"),   # Blocco note: UTF-8 con BOM
    "perché sì\nseconda riga".encode("utf-8"),
    "perché sì\nseconda riga".encode("cp1252"),        # vecchio ANSI di Windows
])
def test_cli_testo_bom_e_cp1252(tmp_path, mix, monkeypatch, dati):
    from test_modello import esempio_song
    visto = {}

    def elabora_finto(sorgente, cartella, opzioni, progresso):
        visto["testo"] = opzioni.testo_incollato
        return esempio_song()

    (tmp_path / "t.txt").write_bytes(dati)
    monkeypatch.setattr(pipeline, "elabora", elabora_finto)
    assert main(["elabora", str(mix), "--out", str(tmp_path / "o"), "--testo", str(tmp_path / "t.txt")]) == 0
    assert visto["testo"] == "perché sì\nseconda riga"


def test_rielabora_originale_nella_stessa_cartella(tmp_path, mix, finti):
    elabora(mix, tmp_path / "c")
    originale = tmp_path / "c" / "originale.wav"
    prima = originale.read_bytes()
    song = elabora(originale, tmp_path / "c")
    assert originale.read_bytes() == prima and song.accordi


def test_alta_produce_cori(tmp_path, mix, finti):
    song = elabora(mix, tmp_path / "c")
    assert {"voce_solista.mp3", "cori.mp3"} <= {p.name for p in (tmp_path / "c").iterdir()}
    assert song.tracce == tracce_predefinite(True, False)
    assert carica_json(tmp_path / "c" / "song.json").tracce == song.tracce


def test_togli_sax_quattro_tracce(tmp_path, mix, finti):
    song = elabora(mix, tmp_path / "c", Opzioni(togli_sax=True))
    nomi = {p.name for p in (tmp_path / "c").iterdir()}
    assert {"sax.mp3", "base_senza_sax.mp3", "base.mp3", "voce.mp3"} <= nomi
    assert song.tracce == tracce_predefinite(True, True) and len(song.tracce) == 4
    assert finti["sax"] == "base.wav"


def test_veloce_togli_sax_tre_tracce_e_melodia_da_voce(tmp_path, mix, finti):
    song = elabora(mix, tmp_path / "c", Opzioni(qualita="veloce", togli_sax=True))
    assert "cori" not in finti
    assert song.tracce == tracce_predefinite(False, True) and len(song.tracce) == 3
    assert finti["voce_melodia"] == "voce.wav"


def test_melodia_e_testo_da_voce_intera_per_scelta(tmp_path, mix, finti):
    # Task 4: con la voce solista la melodia peggiorava su 3 canzoni su 3 (vedi il confronto)
    assert pipeline.MELODIA_DA_SOLISTA is False
    elabora(mix, tmp_path / "c", Opzioni(togli_sax=True))
    assert finti["cori"] == "voce.wav"  # i cori si separano lo stesso, per il mixer
    assert finti["voce_melodia"] == "voce.wav" and finti["voce_testo"] == "voce.wav"
    assert finti["base_ritmo"] == "base.wav"
    assert finti["audio_accordi"] == "_mix.wav"  # mai base_senza_sax.wav


def test_melodia_e_testo_da_solista_se_costante_vera(tmp_path, mix, finti, monkeypatch):
    monkeypatch.setattr(pipeline, "MELODIA_DA_SOLISTA", True)
    elabora(mix, tmp_path / "c", Opzioni(togli_sax=True))
    assert finti["voce_melodia"] == "voce_solista.wav"
    assert finti["voce_testo"] == "voce_solista.wav"  # Whisper
    assert finti["base_ritmo"] == "base.wav"
    assert finti["audio_accordi"] == "_mix.wav"  # mai base_senza_sax.wav
    elabora(mix, tmp_path / "d", Opzioni(testo_incollato="ciao"))
    assert finti["voce_testo"] == "voce_solista.wav"  # allineamento


def test_lrclib_allinea_su_solista_se_costante_vera(tmp_path, mix, finti, monkeypatch):
    monkeypatch.setattr(pipeline, "MELODIA_DA_SOLISTA", True)
    visto = {}

    def allinea(voce, *a, **k):
        visto["voce"] = voce.name
        raise RuntimeError("basta")

    monkeypatch.setattr(pipeline.testo_online, "allinea_testo", allinea)
    _lrc(finti, [3.0], [3.0])
    elabora(mix, tmp_path / "c")
    assert visto["voce"] == "voce_solista.wav"


def test_peso_cori_mancante_solo_se_serve(tmp_path, monkeypatch):
    from leggio.audio import ErroreLeggio
    monkeypatch.setattr(pipeline.separazione, "CARTELLA_MODELLI", tmp_path / "sep")
    monkeypatch.setattr(pipeline.accordi, "PESI_BTC", tmp_path / "btc.pt")
    monkeypatch.setattr(pipeline.melodia, "PESI_RMVPE", tmp_path / "rmvpe.pt")
    (tmp_path / "btc.pt").write_bytes(b"x")
    (tmp_path / "rmvpe.pt").write_bytes(b"x")
    (tmp_path / "sep").mkdir()
    for q in ("alta", "veloce"):
        for p in pipeline.separazione.pesi_richiesti(q):
            p.write_bytes(b"x")
    cori = pipeline.separazione.pesi_richiesti("cori")[0].name
    with pytest.raises(ErroreLeggio, match="Mancano") as e:
        pipeline.controlla_pesi("alta")
    assert cori in str(e.value)
    pipeline.controlla_pesi("veloce")  # nessun errore: i cori non servono
    pipeline.controlla_pesi("veloce", False)
    with pytest.raises(ErroreLeggio, match="17_HP-Wind_Inst-UVR.pth"):
        pipeline.controlla_pesi("veloce", True)


@pytest.mark.parametrize("q", ["cori", "sax", "boh"])
def test_qualita_non_valida(q):
    with pytest.raises(ValueError, match="qualita sconosciuta"):
        pipeline.controlla_pesi(q)


def test_wav_intermedi_cancellati(tmp_path, mix, finti):
    elabora(mix, tmp_path / "c", Opzioni(togli_sax=True))
    # resta solo la copia dell'originale (il sorgente di prova è un wav)
    assert [p.name for p in (tmp_path / "c").glob("*.wav")] == ["originale.wav"]


def test_wav_intermedi_cancellati_anche_con_errore(tmp_path, mix, finti, monkeypatch):
    monkeypatch.setattr(pipeline.testo, "trascrivi", lambda *a, **k: 1 / 0)
    with pytest.raises(ZeroDivisionError):
        elabora(mix, tmp_path / "c", Opzioni(togli_sax=True))
    assert [p.name for p in (tmp_path / "c").glob("*.wav")] == ["originale.wav"]


def test_cli_togli_sax(tmp_path, mix, monkeypatch, capsys):
    from test_modello import esempio_song
    visto = {}

    def elabora_finto(sorgente, cartella, opzioni, progresso):
        visto["opzioni"] = opzioni
        song = esempio_song()
        song.tracce = tracce_predefinite(True, False)
        return song

    monkeypatch.setattr(pipeline, "elabora", elabora_finto)
    assert main(["elabora", str(mix), "--out", str(tmp_path / "o"), "--togli-sax"]) == 0
    assert visto["opzioni"].togli_sax is True
    assert "Tracce: base, voce solista, cori" in capsys.readouterr().out


def _rms_mp3(p):
    from leggio import audio
    wav = p.with_suffix(".prova.wav")
    audio.decodifica(p, wav)
    y, _ = sf.read(str(wav))
    return float(np.sqrt(np.mean(np.square(y))))


def test_mp3_delle_tracce_nel_file_giusto(tmp_path, mix, finti):
    elabora(mix, tmp_path / "c", Opzioni(togli_sax=True))
    c = tmp_path / "c"
    # i finti scrivono la traccia principale a 0,1 e il resto a 1
    assert _rms_mp3(c / "cori.mp3") > 5 * _rms_mp3(c / "voce_solista.mp3")
    assert _rms_mp3(c / "base_senza_sax.mp3") > 5 * _rms_mp3(c / "sax.mp3")
