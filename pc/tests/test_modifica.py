"""Modalità Modifica: accordi, testo di una riga, impostazioni dello spartito."""
import copy

import pytest

from leggio import modifica, spartito
from leggio.aggancio import componi_righe
from leggio.modello import Accordo, Nota, Parola, Ritmo, Song
from leggio.modifica import ErroreModifica


def _canzone() -> Song:
    """120 bpm, 4/4 (battuta = 2 s). Riga 0: 2,0-3,9 s; riga 1: 6,0-7,9 s;
    poi un buco di 4 battute che diventa la riga strumentale 2."""
    ritmo = Ritmo(120.0, [i * 0.5 for i in range(41)], [i * 2.0 for i in range(11)], 4)
    r0 = [Parola(w, 2.0 + i * 0.5, 2.4 + i * 0.5) for i, w in enumerate("uno due tre quattro".split())]
    r1 = [Parola(w, 6.0 + i * 0.5, 6.4 + i * 0.5) for i, w in enumerate("cinque sei sette otto".split())]
    accordi = [Accordo(0.0, 4.0, "C"), Accordo(4.0, 7.0, "G"),
               Accordo(7.0, 12.0, "Am"), Accordo(12.0, 16.0, "F")]
    righe = componi_righe([r0, r1], accordi, ritmo)
    return Song(1, "prova", "Prova", "Artista Finto", 16.0, "C", ritmo, accordi,
                r0 + r1, righe, [Nota(60, 2.0, 2.4)], 8)


def _simboli(song):
    return [(a.inizio, a.fine, a.simbolo) for a in song.accordi]


def test_la_canzone_di_prova_e_come_previsto():
    s = _canzone()
    assert [r.accordi for r in s.righe[:2]] == [{0: "C"}, {0: "G", 2: "Am"}]
    assert s.righe[2].strumentale == ["Am", "Am", "F", "F"]


def test_cambia_un_accordo_esistente_cambia_tutto_il_tratto():
    s = _canzone()
    nuova = modifica.cambia_accordo(s, 1, 2, "Dm")
    assert _simboli(nuova)[2] == (7.0, 12.0, "Dm")
    assert nuova.righe[1].accordi == {0: "G", 2: "Dm"}
    assert nuova.righe[2].strumentale == ["Dm", "Dm", "F", "F"]
    assert _simboli(s)[2] == (7.0, 12.0, "Am")  # l'originale non cambia


def test_accordo_nuovo_su_una_parola_divide_il_tratto():
    nuova = modifica.cambia_accordo(_canzone(), 0, 2, "F")
    assert _simboli(nuova)[:2] == [(0.0, 3.0, "C"), (3.0, 4.0, "F")]
    assert nuova.righe[0].accordi == {0: "C", 2: "F"}


def test_togliere_un_accordo_lo_fonde_con_quello_prima():
    nuova = modifica.cambia_accordo(_canzone(), 1, 2, None)
    assert _simboli(nuova)[1] == (4.0, 12.0, "G")
    assert nuova.righe[1].accordi == {0: "G"}
    assert nuova.righe[2].strumentale == ["G", "G", "F", "F"]


def test_primo_accordo_che_continua_dalla_riga_prima_si_cambia_solo_da_qui():
    nuova = modifica.cambia_accordo(_canzone(), 1, 0, "E")
    assert _simboli(nuova)[1:3] == [(4.0, 6.0, "G"), (6.0, 7.0, "E")]
    assert nuova.righe[0].accordi == {0: "C"}
    assert nuova.righe[1].accordi == {0: "E", 2: "Am"}


def test_l_accordo_scelto_in_mib_si_salva_in_concert():
    nuova = modifica.cambia_accordo(_canzone(), 0, 2, "F#m", "mib")
    assert nuova.righe[0].accordi[2] == "Am"


def test_togliere_da_una_parola_senza_accordo_e_un_errore():
    with pytest.raises(ErroreModifica):
        modifica.cambia_accordo(_canzone(), 0, 1, None)


@pytest.mark.parametrize("simbolo", ["", "H", "Xm", "N"])
def test_accordo_non_valido(simbolo):
    with pytest.raises(ErroreModifica):
        modifica.cambia_accordo(_canzone(), 0, 1, simbolo)


def test_sposta_un_accordo_su_un_altra_parola():
    nuova = modifica.sposta_accordo(_canzone(), 1, 2, 3)
    assert _simboli(nuova)[1:3] == [(4.0, 7.5, "G"), (7.5, 12.0, "Am")]
    assert nuova.righe[1].accordi == {0: "G", 3: "Am"}


def test_non_si_sposta_su_una_parola_con_accordo_ne_il_primo_che_continua():
    s = _canzone()
    with pytest.raises(ErroreModifica):
        modifica.sposta_accordo(s, 1, 2, 0)
    with pytest.raises(ErroreModifica):
        modifica.sposta_accordo(s, 1, 0, 1)


def test_un_accordo_non_scavalca_un_altro_cambio():
    s = modifica.cambia_accordo(_canzone(), 0, 2, "F")
    s = modifica.cambia_accordo(s, 0, 3, "Dm")
    with pytest.raises(ErroreModifica):
        modifica.sposta_accordo(s, 0, 3, 1)


def test_cambia_una_battuta_della_riga_strumentale():
    nuova = modifica.cambia_strumentale(_canzone(), 2, 1, "C")
    assert _simboli(nuova)[2:] == [(7.0, 10.0, "Am"), (10.0, 12.0, "C"), (12.0, 16.0, "F")]
    assert nuova.righe[2].strumentale == ["Am", "C", "F", "F"]


def test_la_riga_strumentale_non_accetta_parole():
    with pytest.raises(ErroreModifica):
        modifica.cambia_accordo(_canzone(), 2, 0, "C")
    with pytest.raises(ErroreModifica):
        modifica.cambia_strumentale(_canzone(), 0, 0, "C")


def test_testo_con_lo_stesso_numero_di_parole_tiene_i_tempi():
    s = _canzone()
    nuova = modifica.cambia_testo(s, 0, "a b c d")
    assert [(p.testo, p.inizio) for p in nuova.righe[0].parole] == \
        [("a", 2.0), ("b", 2.5), ("c", 3.0), ("d", 3.5)]
    assert [p.testo for p in nuova.parole] == ["a", "b", "c", "d", "cinque", "sei", "sette", "otto"]
    assert s.parole[0].testo == "uno"


def test_testo_con_parole_diverse_divide_il_tempo_della_riga():
    nuova = modifica.cambia_testo(_canzone(), 0, "ciao mondo")
    parole = nuova.righe[0].parole
    assert [p.testo for p in parole] == ["ciao", "mondo"]
    assert parole[0].inizio == 2.0 and parole[-1].fine == pytest.approx(3.9)
    assert parole[0].fine == pytest.approx(parole[1].inizio)
    assert len(nuova.parole) == 6
    assert nuova.righe[0].accordi == {0: "C"}


def test_riga_vuota_non_ammessa():
    with pytest.raises(ErroreModifica):
        modifica.cambia_testo(_canzone(), 0, "   ")


def test_impostazioni_dello_spartito():
    s = modifica.cambia_spartito(_canzone(), griglia=16, ottava=1, strumento="sib")
    assert s.griglia == 16 and s.ottave == {"sib": 1}
    s = modifica.cambia_spartito(s, ottava=-1, strumento="ukulele")
    assert s.ottave == {"sib": 1, "concert": -1}
    s = modifica.cambia_spartito(s, strumento="sib", ottava_automatica=True)
    assert s.ottave == {"concert": -1}


@pytest.mark.parametrize("argomenti", [{"griglia": 12}, {"ottava": 3}, {"ottava": True},
                                       {"strumento": "tuba"}])
def test_impostazioni_dello_spartito_non_valide(argomenti):
    with pytest.raises(ErroreModifica):
        modifica.cambia_spartito(_canzone(), **argomenti)


def test_applica_smista_le_richieste():
    s = _canzone()
    assert modifica.applica(s, {"op": "accordo", "riga": 1, "parola": 2,
                                "simbolo": "Dm"}).righe[1].accordi[2] == "Dm"
    assert modifica.applica(s, {"op": "testo", "riga": 0, "testo": "x y z w"}).parole[0].testo == "x"
    for sbagliata in [{"op": "boh"}, {"op": "accordo", "riga": "1", "parola": 0, "simbolo": "C"},
                      {"op": "accordo", "riga": 0, "parola": 0, "simbolo": "C", "strumento": "x"},
                      {"op": "testo", "riga": 0, "testo": 5}, None]:
        with pytest.raises(ErroreModifica):
            modifica.applica(s, sbagliata)


def test_ottava_scelta_a_mano_nello_spartito():
    s = _canzone()
    assert spartito.ottava_spartito(s, "concert") == {"ottava": 0, "automatica": True}
    alta = modifica.cambia_spartito(s, ottava=1, strumento="concert")
    assert spartito.ottava_spartito(alta, "concert") == {"ottava": 1, "automatica": False}
    assert spartito.ottava_spartito(alta, "ukulele") == {"ottava": 1, "automatica": False}
    assert "<octave>4</octave>" in spartito.musicxml(s, "concert")
    xml = spartito.musicxml(alta, "concert")
    assert "<octave>5</octave>" in xml and "<octave>4</octave>" not in xml


def test_la_song_si_salva_e_si_ricarica_con_le_ottave(tmp_path):
    from leggio.modello import carica_json, salva_json
    s = modifica.cambia_spartito(_canzone(), ottava=-1, strumento="mib")
    salva_json(s, tmp_path / "song.json")
    assert carica_json(tmp_path / "song.json").ottave == {"mib": -1}
    vecchio = copy.deepcopy(s.to_dict())
    del vecchio["ottave"]
    assert Song.from_dict(vecchio).ottave == {}
