"""Cartella di lavoro su Drive: tonalità comoda, trasposizione, giro completo con un Drive finto."""
import json
import os
import shutil
from pathlib import Path

import pytest

from leggio import fabbrica, semplifica
from leggio.armonia import STRUMENTI, tonalita_scritta
from leggio.drive import FileDrive
from leggio.modello import carica_json


# --- tonalità comoda

@pytest.mark.parametrize("tonalita,attesa", [("Bb", 0), ("Eb", 0), ("Gm", 0), ("Cm", 0),
                                              ("C", -2), ("Bm", 1), ("E", -1), ("Am", -2)])
def test_trasposizione_comoda(tonalita, attesa):
    assert semplifica.trasposizione_comoda(tonalita) == attesa


def test_ogni_tonalita_diventa_comoda_entro_tre_semitoni():
    for t in ["C", "Db", "D", "Eb", "E", "F", "F#", "G", "Ab", "A", "Bb", "B",
              "Cm", "C#m", "Dm", "Ebm", "Em", "Fm", "F#m", "Gm", "G#m", "Am", "Bbm", "Bm"]:
        s = semplifica.trasposizione_comoda(t)
        assert -3 <= s <= 3
        assert semplifica.costo(t, s) <= 2, t      # al massimo un'alterazione per strumento
        assert semplifica.costo(t, s) <= semplifica.costo(t, 0)


def test_alterazioni():
    assert [semplifica.alterazioni(t) for t in ["C", "G", "F", "Bb", "F#", "Am", "Bm", "Gm"]] == \
        [0, 1, 1, 2, 6, 0, 2, 2]


def test_trasporta_song_sposta_tutto():
    from test_modifica import _canzone
    s = _canzone()
    t = semplifica.trasporta_song(s, -2)
    assert t.tonalita == "Bb" and t.griglia == 4 and t.ottave == {}
    assert [a.simbolo for a in t.accordi] == ["Bb", "F", "Gm", "Eb"]
    assert t.righe[1].accordi == {0: "F", 2: "Gm"}
    assert t.righe[2].strumentale == ["Gm", "Gm", "Eb", "Eb"]
    assert t.note[0].midi == s.note[0].midi - 2
    assert s.tonalita == "C"  # l'originale non cambia
    assert semplifica.trasporta_song(s, 0).tonalita == "C"


def test_trasporta_audio(tmp_path):
    np = pytest.importorskip("numpy")
    io = pytest.importorskip("pedalboard.io")
    sr = 44100
    x = (0.3 * np.sin(2 * np.pi * 440 * np.arange(sr * 3) / sr)).astype("float32")[None, :]
    sorgente = tmp_path / "base.mp3"
    with io.AudioFile(str(sorgente), "w", sr, 1) as f:
        f.write(x)
    semplifica.trasporta_audio(sorgente, tmp_path / "su.mp3", 3)
    with io.AudioFile(str(tmp_path / "su.mp3")) as f:
        y, sr2 = f.read(f.frames)[0], f.samplerate
    spettro = np.abs(np.fft.rfft(y[sr2 // 2: sr2 * 2]))
    picco = np.argmax(spettro) * sr2 / (len(y[sr2 // 2: sr2 * 2]))
    assert picco == pytest.approx(440 * 2 ** (3 / 12), rel=0.01)
    assert abs(len(y) / sr2 - 3) < 0.1
    semplifica.trasporta_audio(sorgente, tmp_path / "uguale.mp3", 0)
    assert (tmp_path / "uguale.mp3").read_bytes() == sorgente.read_bytes()


# --- nomi e testo

def test_nome_uscita():
    assert fabbrica.nome_uscita("01 A Un Passo Dalla Luna.mp3") == "01 A Un Passo Dalla Luna"
    assert fabbrica.nome_uscita('Ciao: "mondo"?.flac') == "Ciao mondo"
    assert fabbrica.nome_uscita("???.mp3") == "canzone"


def test_leggimi():
    t = fabbrica.leggimi("Canzone", "Bm", 1, "Cm")
    assert "Tonalità originale: Bm" in t and "+1 semitoni" in t
    assert "Si♭ (sax tenore e soprano, tromba): in Dm" in t and "Mi♭ (sax contralto e baritono): in Am" in t


# --- giro completo con un Drive finto

class DriveFinto:
    def __init__(self, cartella_file: Path):
        self.d = cartella_file
        self.cartelle: dict[tuple[str, str], str] = {}
        self.contenuto: dict[str, list] = {}      # cartella -> [FileDrive]
        self.caricati: dict[str, dict[str, bytes]] = {}

    def cartella(self, nome, genitore="root", crea=True):
        k = (genitore, nome)
        if k not in self.cartelle:
            self.cartelle[k] = f"c{len(self.cartelle)}"
        return self.cartelle[k]

    def metti(self, cartella, nome, dati, modificato="1"):
        p = self.d / f"{len(list(self.d.iterdir()))}-{nome}"
        p.write_bytes(dati)
        self.contenuto.setdefault(cartella, []).append(FileDrive(str(p), nome, "audio/mpeg", modificato))

    def file(self, cartella):
        return list(self.contenuto.get(cartella, []))

    def scarica(self, file_id, destinazione):
        shutil.copyfile(file_id, destinazione)
        return destinazione

    def carica(self, percorso, cartella, mime, nome=None):
        self.caricati.setdefault(cartella, {})[nome or Path(percorso).name] = Path(percorso).read_bytes()
        return "x"


def _elabora_finta(sorgente, cartella, opzioni, progresso):
    """Al posto dei modelli: la canzone di prova (in Do) con la sua base."""
    from test_e2e_interfaccia import _canzone
    assert opzioni.griglia == 4
    tmp = cartella.parent / "_prova"
    _canzone(tmp)
    shutil.move(str(tmp / "prova-finta"), str(cartella))
    shutil.rmtree(tmp)
    progresso("fatto", 1.0)


def _spartiti_finti(libreria, id, uscite):
    song = carica_json(Path(libreria) / id / "song.json")
    for s, p in uscite.items():
        Path(p).write_text(f"{s} {tonalita_scritta(song.tonalita, STRUMENTI[s])}")


def _fabbrica(tmp_path, spartiti=_spartiti_finti):
    (tmp_path / "drive").mkdir()
    drive = DriveFinto(tmp_path / "drive")
    f = fabbrica.Fabbrica(drive, tmp_path / "libreria", tmp_path / "stato.json",
                          elabora=_elabora_finta, spartiti=spartiti)
    originali, output = f.cartelle()
    return drive, f, originali, output


def test_giro_completo(tmp_path):
    drive, f, originali, output = _fabbrica(tmp_path)
    drive.metti(originali, "Canzone di prova.mp3", b"audio")
    drive.contenuto[originali].append(FileDrive("y", "copertina.jpg", "image/jpeg", "1"))
    assert f.giro() == 1
    uscita = drive.caricati[drive.cartella("Canzone di prova", output)]
    assert sorted(uscita) == ["Canzone di prova - Mib.pdf", "Canzone di prova - Sib.pdf",
                              "Canzone di prova - base (Bb).mp3", "LEGGIMI.txt"]
    assert uscita["Canzone di prova - Sib.pdf"] == b"sib C"
    assert uscita["Canzone di prova - Mib.pdf"] == b"mib G"
    assert b"-2 semitoni" in uscita["LEGGIMI.txt"]
    # la canzone resta nella libreria, nella tonalità originale
    canzoni = [p for p in (tmp_path / "libreria").iterdir() if (p / "song.json").exists()]
    assert len(canzoni) == 1 and carica_json(canzoni[0] / "song.json").tonalita == "C"
    stato = json.loads((tmp_path / "stato.json").read_text(encoding="utf-8"))
    assert [v["esito"] for v in stato.values()] == ["fatto"]
    # al giro dopo non si rifà; se il file cambia sì
    assert f.giro() == 0
    drive.contenuto[originali][0].modificato = "2"
    assert f.giro() == 1


def test_errore_scrive_errore_txt_e_continua(tmp_path):
    def rotta(*_):
        raise RuntimeError("Mancano i file dei pesi dei modelli")
    drive, f, originali, output = _fabbrica(tmp_path)
    f.elabora = rotta
    drive.metti(originali, "uno.mp3", b"a")
    drive.metti(originali, "due.mp3", b"b")
    assert f.giro() == 2
    for nome in ["uno", "due"]:
        testo = drive.caricati[drive.cartella(nome, output)]["ERRORE.txt"].decode()
        assert "Mancano i file dei pesi" in testo
    assert f.giro() == 0  # non si riprova finché il file non cambia


@pytest.mark.e2e
def test_giro_completo_con_pdf_veri(tmp_path):
    from test_e2e_interfaccia import CHROMIUM
    if not Path(CHROMIUM).exists():
        pytest.skip("Chromium non trovato")
    pytest.importorskip("playwright.sync_api")
    os.environ.setdefault("LEGGIO_CHROMIUM", CHROMIUM)
    from leggio.pdf import spartiti_pdf
    drive, f, originali, output = _fabbrica(tmp_path, spartiti=spartiti_pdf)
    drive.metti(originali, "Canzone di prova.mp3", b"audio")
    assert f.giro() == 1
    uscita = drive.caricati[drive.cartella("Canzone di prova", output)]
    for nome in ["Canzone di prova - Sib.pdf", "Canzone di prova - Mib.pdf"]:
        assert uscita[nome][:5] == b"%PDF-" and len(uscita[nome]) > 10_000
    mp3 = uscita["Canzone di prova - base (Bb).mp3"]
    assert mp3[:3] == b"ID3" or (mp3[0] == 0xFF and mp3[1] & 0xE0 == 0xE0)  # mp3 vero
