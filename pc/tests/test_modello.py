from leggio.modello import (
    Accordo, Nota, NotaQ, Parola, Riga, Ritmo, Song, carica_json, salva_json,
)


def esempio_song():
    parole = [Parola("Ciao", 1.0, 1.5), Parola("mondo", 1.5, 2.0)]
    return Song(
        versione=1,
        id="esempio",
        titolo="Canzone di prova",
        artista="Nessuno",
        durata=30.5,
        tonalita="C",
        ritmo=Ritmo(bpm=120.0, beats=[0.5, 1.0, 1.5], downbeats=[0.5], metro=4),
        accordi=[Accordo(0.0, 1.0, "N"), Accordo(1.0, 2.0, "Am7")],
        parole=parole,
        righe=[
            Riga(parole=parole, accordi={0: "Am7", 1: "F/A"}, strumentale=[]),
            Riga(parole=[], accordi={}, strumentale=["C", "G"]),
        ],
        note=[Nota(60, 1.0, 1.5)],
        griglia=4,
    )


def test_song_json_andata_ritorno(tmp_path):
    s = esempio_song()
    salva_json(s, tmp_path / "song.json")
    s2 = carica_json(tmp_path / "song.json")
    assert s2 == s
    assert list(s2.righe[0].accordi) == [0, 1]


def test_notaq_pausa_e_dict():
    n = NotaQ(midi=None, battuta=0, pos=0, durata=2)
    assert NotaQ.from_dict(n.to_dict()) == n


def test_versione_predefinita():
    assert esempio_song().versione == 1


def test_notaq_legata_predefinita_e_retrocompatibile():
    assert NotaQ(69, 1, 0, 2).legata is False
    n = NotaQ(69, 1, 6, 2, legata=True)
    assert NotaQ.from_dict(n.to_dict()) == n
    assert NotaQ.from_dict({"midi": 69, "battuta": 1, "pos": 0, "durata": 2}).legata is False


def test_fonte_testo_predefinita_e_retrocompatibile():
    s = esempio_song()
    assert s.fonte_testo == "voce"
    d = s.to_dict()
    assert d["fonte_testo"] == "voce"
    del d["fonte_testo"]
    assert Song.from_dict(d).fonte_testo == "voce"
    s.fonte_testo = "lrclib"
    assert Song.from_dict(s.to_dict()) == s
