"""Test dello spartito MusicXML trasportato."""
import music21
import pytest

from leggio.melodia import battute, quantizza, tempo_in_unita
from leggio.modello import Accordo, Nota, Parola, Ritmo, Song
from fractions import Fraction as F

from leggio.spartito import _altezza, _spezza, musicxml, ottava_per_sax


def _ritmo(metro=4, n=16, bpm=120.0):
    passo = 60.0 / bpm
    beats = [i * passo for i in range(n * metro)]
    return Ritmo(bpm, beats, beats[::metro], metro)


def _song(note, accordi=(), parole=(), tonalita="C", ritmo=None, griglia=8):
    return Song(1, "x", "Titolo è", "Artista", 30.0, tonalita, ritmo or _ritmo(),
                list(accordi), list(parole), [], list(note), griglia)


def _do_mi_sol():
    # beat da 0,5 s: tre note di un battito ciascuna dal primo tempo forte
    return [Nota(60, 0.0, 0.5), Nota(64, 0.5, 1.0), Nota(67, 1.0, 1.5)]


def song_in_do():
    return _song(_do_mi_sol(),
                 accordi=[Accordo(0.0, 1.0, "C"), Accordo(1.0, 2.0, "N"),
                          Accordo(2.0, 4.0, "C")],
                 parole=[Parola("cia-", 0.02, 0.4), Parola("o", 0.5, 0.9)])


def _note(s):
    return list(s.recurse().getElementsByClass("Note"))


def _midi(s):
    return [n.pitch.midi for n in _note(s)]


def _parse(xml):
    return music21.converter.parseData(xml)


def test_mib_armatura_e_note():
    s = _parse(musicxml(song_in_do(), "mib"))
    assert s.recurse().getElementsByClass("KeySignature")[0].sharps == 3
    assert _midi(s)[:3] == [69, 73, 76]


def test_sib_trasporto():
    s = _parse(musicxml(song_in_do(), "sib"))
    assert _midi(s)[:3] == [62, 66, 69]
    assert s.recurse().getElementsByClass("KeySignature")[0].sharps == 2


def test_concert_uguale_alla_sorgente():
    for strumento in ("concert", "ukulele"):
        s = _parse(musicxml(song_in_do(), strumento))
        assert _midi(s)[:3] == [60, 64, 67]
        assert s.recurse().getElementsByClass("KeySignature")[0].sharps == 0


def test_ottava_per_sax():
    assert ottava_per_sax([50, 55, 62]) == 1
    assert ottava_per_sax([60, 64, 67]) == 0
    assert ottava_per_sax([]) == 0


def test_ottava_applicata_a_sib_e_mib():
    note = [Nota(40, 0.0, 0.5), Nota(43, 0.5, 1.0)]    # Mi2 Sol2 + 2 = 42, 45 -> +2 ottave
    s = _parse(musicxml(_song(note), "sib"))
    assert _midi(s)[:2] == [42 + 24, 45 + 24]
    s = _parse(musicxml(_song(note), "concert"))
    assert _midi(s)[:2] == [40, 43]


def test_accordi_e_sillabe_presenti():
    s = _parse(musicxml(song_in_do(), "sib"))
    armonie = list(s.recurse().getElementsByClass("ChordSymbol"))
    assert [h.figure for h in armonie] == ["D"]          # "N" saltato, doppione tolto
    note = _note(s)
    assert note[0].lyric == "cia-"
    assert note[1].lyric == "o"


def test_accordo_slash_e_minore_e_bemolle():
    song = _song(_do_mi_sol(), tonalita="F", accordi=[Accordo(0.0, 1.0, "Am7/G"), Accordo(1.0, 2.0, "Bb")])
    s = _parse(musicxml(song, "concert"))
    armonie = list(s.recurse().getElementsByClass("ChordSymbol"))
    figure, roots = [h.figure for h in armonie], [h.root().name for h in armonie]
    assert figure[0].startswith("Am7") and figure[0].endswith("/G")
    assert roots[1] == "B-"


def test_accordi_consecutivi_uguali_saltati():
    song = _song(_do_mi_sol(), accordi=[Accordo(0.0, 0.5, "C"), Accordo(0.5, 1.0, "C"),
                                        Accordo(1.0, 1.5, "G")])
    s = _parse(musicxml(song, "concert"))
    assert [h.figure for h in s.recurse().getElementsByClass("ChordSymbol")] == ["C", "G"]


def test_accordo_agganciato_alla_nota_piu_vicina():
    # 0,60 s = 1,2 battiti = unità 2,4: note a unità 0, 2, 4 -> la nota a unità 2 (Mi)
    song = _song(_do_mi_sol(), accordi=[Accordo(0.60, 1.5, "G")])
    s = _parse(musicxml(song, "concert"))
    h = s.recurse().getElementsByClass("ChordSymbol")[0]
    sulla_stessa = [n for n in h.activeSite.getElementsByClass("Note") if n.offset == h.offset]
    assert [n.pitch.midi for n in sulla_stessa] == [64]


def test_parole_unite_sulla_stessa_nota_e_scartate_se_lontane():
    parole = [Parola("a", 0.0, 0.1), Parola("b", 0.1, 0.2), Parola("lontana", 9.0, 9.5)]
    s = _parse(musicxml(_song(_do_mi_sol(), parole=parole), "concert"))
    note = _note(s)
    assert note[0].lyric == "a b"
    assert note[1].lyric is None and note[2].lyric is None
    assert "lontana" not in musicxml(_song(_do_mi_sol(), parole=parole), "concert")


def test_ortografia_bemolli_e_diesis():
    note = [Nota(70, 0.0, 0.5)]
    # Sib in Fa maggiore (bemolli) concert
    s = _parse(musicxml(_song(note, tonalita="F"), "concert"))
    assert _note(s)[0].pitch.name == "B-"
    # La# in Sol maggiore: si scrive Re maggiore... uso Do con trasporto sib: Do4 -> Re, nota 71 -> Do#5
    s = _parse(musicxml(_song([Nota(71, 0.0, 0.5)], tonalita="C"), "sib"))   # 73 in Re maggiore
    assert _note(s)[0].pitch.name == "C#"
    s = _parse(musicxml(_song([Nota(71, 0.0, 0.5)], tonalita="C"), "mib"))   # 80 in La maggiore
    assert _note(s)[0].pitch.name == "G#"
    s = _parse(musicxml(_song([Nota(60, 0.0, 0.5)], tonalita="Bb"), "concert"))
    assert s.recurse().getElementsByClass("KeySignature")[0].sharps == -2


def test_tonalita_minore():
    s = _parse(musicxml(_song(_do_mi_sol(), tonalita="Am"), "concert"))
    k = s.recurse().getElementsByClass("KeySignature")[0]
    assert k.sharps == 0 and getattr(k, "mode", "minor") == "minor"


def test_metro_tempo_titolo():
    xml = musicxml(song_in_do(), "concert")
    s = _parse(xml)
    assert s.recurse().getElementsByClass("TimeSignature")[0].ratioString == "4/4"
    assert round(s.recurse().getElementsByClass("MetronomeMark")[0].number) == 120
    assert "Titolo è" in xml and "Artista" in xml
    s3 = _parse(musicxml(_song(_do_mi_sol(), ritmo=_ritmo(3)), "concert"))
    assert s3.recurse().getElementsByClass("TimeSignature")[0].ratioString == "3/4"
    s6 = _parse(musicxml(_song(_do_mi_sol(), ritmo=_ritmo(6)), "concert"))
    assert s6.recurse().getElementsByClass("TimeSignature")[0].ratioString == "6/8"


def _misure_complete(s, anacrusi=False):
    misure = list(s.recurse().getElementsByClass("Measure"))
    for i, m in enumerate(misure):
        if anacrusi and i == 0:
            assert m.duration.quarterLength < m.barDuration.quarterLength
            continue
        assert m.duration.quarterLength == m.barDuration.quarterLength, (i, m.duration)
    return misure


def test_misure_complete_e_legature():
    # nota lunga 3 battiti a cavallo di barra: 4/4, beat 0,5 s
    note = [Nota(60, 1.5, 3.0), Nota(62, 3.0, 4.0)]
    song = _song(note, ritmo=_ritmo())
    s = _parse(musicxml(song, "concert"))
    misure = _misure_complete(s)
    assert len(misure) >= 2
    legature = [n for n in _note(s) if n.tie is not None]
    tipi = [n.tie.type for n in legature]
    assert "start" in tipi and "stop" in tipi


def test_anacrusi():
    # prima nota un battito prima del primo tempo forte (downbeat a 1,0 s)
    r = _ritmo()
    r = Ritmo(r.bpm, r.beats, r.beats[2::4], 4)
    note = [Nota(60, 0.5, 1.0), Nota(62, 1.0, 1.5), Nota(64, 1.5, 3.0)]
    s = _parse(musicxml(_song(note, ritmo=r), "concert"))
    misure = _misure_complete(s, anacrusi=True)
    assert misure[0].number == 0
    xml = musicxml(_song(note, ritmo=r), "concert")
    assert 'implicit="yes"' in xml and 'implicit="no" number="0"' not in xml
    assert misure[0].duration.quarterLength == 1.0


def test_durate_complesse_si_dividono_con_legature():
    # nota di 3 unità (1,5 quarti) a metà battito e nota di 5 unità: non scrivibili in una nota sola
    note2 = [Nota(60, 0.25, 1.0), Nota(62, 1.0, 2.25)]
    s = _parse(musicxml(_song(note2), "concert"))
    _misure_complete(s)
    assert all(n.duration.quarterLength in (0.25, 0.5, 0.75, 1, 1.5, 2, 3, 4)
               for n in _note(s))


def test_tempo_in_unita():
    r = _ritmo()
    assert tempo_in_unita(0.0, r, 8) == 0
    assert tempo_in_unita(0.5, r, 8) == 2
    assert tempo_in_unita(-0.25, r, 8) == -1
    r3 = _ritmo(6)
    assert tempo_in_unita(0.5, r3, 8) == 1     # 6/8: un'unità per battito


def test_spezza_secondo_il_metro():
    assert _spezza(F(3, 2), F(1), 4) == [F(1, 2), F(1, 2)]            # croma + croma alla metà battuta
    assert _spezza(F(2), F(3, 2), 4) == [F(3, 2)]                     # puntata sul terzo battito
    assert _spezza(F(3, 2), F(2), 4) == [F(1, 2), F(3, 2)]
    assert _spezza(F(1), F(3, 2), 4) == [F(1), F(1, 2)]
    assert _spezza(F(0), F(4), 4) == [F(4)]
    assert _spezza(F(0), F(3), 4) == [F(3)]
    assert _spezza(F(1), F(1), 6) == [F(1, 2), F(1, 2)]               # 6/8: non oltre 1,5
    assert _spezza(F(0), F(3, 2), 6) == [F(3, 2)]
    assert _spezza(F(0), F(3), 6) == [F(3)]
    assert _spezza(F(1), F(2), 3) == [F(2)]                           # 3/4: solo la stanghetta
    assert _spezza(F(0), F(5, 2), 4) == [F(2), F(1, 2)]


def test_accordo_cambia_durante_nota_tenuta():
    # Do minima dal primo tempo forte (1 s = 2 battiti); accordi C a 0, F al terzo battito, G alla battuta dopo
    song = _song([Nota(60, 0.0, 1.0), Nota(62, 2.0, 3.0)],
                 accordi=[Accordo(0.0, 1.0, "C"), Accordo(1.0, 2.0, "F"), Accordo(2.0, 3.0, "G")])
    s = _parse(musicxml(song, "concert"))
    armonie = list(s.recurse().getElementsByClass("ChordSymbol"))
    assert [h.figure for h in armonie] == ["C", "F", "G"]
    assert [(h.activeSite.number, h.offset) for h in armonie] == [(1, 0.0), (1, 2.0), (2, 0.0)]


def test_ortografia_sensibile_in_minore_e_do_bemolle():
    assert _altezza(72, "C#m").name == "B#" and _altezza(72, "C#m").midi == 72
    assert _altezza(65, "F#m").name == "E#" and _altezza(65, "F#m").midi == 65
    assert _altezza(71, "Gb").name == "C-" and _altezza(71, "Gb").midi == 71
    assert _altezza(71, "Ebm").name == "C-"
    assert _altezza(68, "Am").name == "G#"
    assert _altezza(70, "F").name == "B-"


def _otto_battute():
    # 4/4 a 120 BPM (battito 0,5 s, battuta 2 s): una nota per battuta, 8 battute
    note = [Nota(60, 2.0 * i, 2.0 * i + 1.0) for i in range(8)]
    return _song(note)


def test_tempi_battute_come_le_misure():
    from leggio.spartito import tempi_battute
    s = _otto_battute()
    t = tempi_battute(s)
    assert len(t) == musicxml(s, "concert").count("<measure ") == 8
    assert [b["numero"] for b in t] == list(range(1, 9))
    assert t[0]["inizio"] == 0.0 and t[0]["quarti"] == 4.0
    for a, b in zip(t, t[1:]):
        assert b["inizio"] > a["inizio"]
        assert a["fine"] == pytest.approx(b["inizio"])
    assert t[-1]["fine"] == pytest.approx(16.0)


def test_tempi_battute_levare():
    from leggio.spartito import tempi_battute
    r = _ritmo()
    r = Ritmo(r.bpm, r.beats, r.beats[2::4], 4)      # primo tempo forte a 1,0 s
    s = _song([Nota(60, 0.5, 1.0), Nota(62, 1.0, 1.5), Nota(64, 1.5, 3.0)], ritmo=r)
    t = tempi_battute(s)
    assert t[0]["numero"] == 0 and t[0]["inizio"] == pytest.approx(0.5)
    assert t[0]["fine"] == pytest.approx(1.0) and t[0]["quarti"] == 1.0
    assert t[1]["numero"] == 1 and t[1]["inizio"] == pytest.approx(1.0)
    assert len(t) == musicxml(s, "concert").count("<measure ")


def test_tempi_battute_downbeat_negativo():
    from leggio.spartito import tempi_battute
    r = _ritmo()
    r = Ritmo(r.bpm, [b - 1.0 for b in r.beats], [d - 1.0 for d in r.beats[::4]], 4)
    t = tempi_battute(_song([Nota(60, -1.0, 0.0)], ritmo=r))
    assert t[0]["numero"] == 1 and t[0]["inizio"] == pytest.approx(-1.0)


def test_tempi_battute_6_8():
    from leggio.spartito import tempi_battute
    r = _ritmo(metro=6, bpm=180.0)      # croma = 1/3 s, battuta 2 s
    t = tempi_battute(_song([Nota(60, 0.0, 1.0), Nota(62, 2.0, 3.0)], ritmo=r))
    assert [b["quarti"] for b in t] == [3.0, 3.0]
    assert t[0]["fine"] == pytest.approx(2.0)


def test_tempi_battute_oltre_l_ultimo_battito():
    from leggio.spartito import tempi_battute
    r = Ritmo(120.0, [0.0, 0.5, 1.0, 1.5], [0.0], 4)      # un solo battuta di battiti
    t = tempi_battute(_song([Nota(60, 0.0, 1.0), Nota(62, 2.0, 3.0)], ritmo=r))
    assert len(t) == 2 and t[1]["inizio"] == pytest.approx(2.0)
    assert t[1]["fine"] == pytest.approx(4.0)


def test_tempi_battute_senza_note():
    from leggio.spartito import tempi_battute
    assert tempi_battute(_song([])) == []


@pytest.mark.parametrize("metro", [2, 5])
def test_tempi_battute_metro_non_scrivibile(metro):
    # metri diversi da 3, 4, 6: il cursore andrebbe fuori tempo -> niente spartito
    from leggio.spartito import tempi_battute
    s = _song([Nota(60, 0.0, 1.0), Nota(62, 2.0, 3.0)], ritmo=_ritmo(metro=metro))
    assert tempi_battute(s) == []


def test_tempi_battute_senza_battiti():
    # song.json scritto a mano senza battiti: niente spartito, non un errore
    from leggio.spartito import tempi_battute
    s = _song([Nota(60, 0.0, 1.0)], ritmo=Ritmo(120.0, [], [], 4))
    assert tempi_battute(s) == []
