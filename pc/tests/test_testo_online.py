"""Test dei testi sincronizzati da LRCLIB: niente rete, HTTP finto via monkeypatch.
I testi delle canzoni qui sono inventati."""
import http.client as httpc
import io
import json
import subprocess
import urllib.error
import urllib.parse

import imageio_ffmpeg
import numpy as np
import pytest
import soundfile as sf

from leggio import testo_online
from leggio.modello import Parola
from leggio.testo_online import ancore, cerca_testo, controlla_righe, leggi_lrc, leggi_tag

LRC_FINTO = "[00:10.00]Gatto blu sul tetto\n[00:14.50]Luna di cartone\n"


def risultato(durata, synced=LRC_FINTO, plain="Gatto blu sul tetto\nLuna di cartone", **extra):
    return {"trackName": "Canzone Finta", "artistName": "I Finti", "duration": durata,
            "instrumental": False, "syncedLyrics": synced, "plainLyrics": plain, **extra}


class RispostaFinta(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


@pytest.fixture
def http(monkeypatch):
    """Rete finta: `risposte[percorso]` è il JSON da restituire (o un'eccezione)."""
    stato = {"risposte": {}, "richieste": []}

    def urlopen(richiesta, timeout=None):
        url = urllib.parse.urlsplit(richiesta.full_url)
        stato["richieste"].append({"percorso": url.path, "parametri": dict(urllib.parse.parse_qsl(url.query)),
                                   "agente": richiesta.get_header("User-agent"), "timeout": timeout,
                                   "dati": richiesta.data})
        r = stato["risposte"].get(url.path)
        if r is None:
            raise urllib.error.HTTPError(richiesta.full_url, 404, "Not Found", {}, None)
        if isinstance(r, Exception):
            raise r
        return RispostaFinta(r if isinstance(r, bytes) else json.dumps(r).encode())

    monkeypatch.setattr(testo_online, "urlopen", urlopen)
    return stato


# --- leggi_lrc ---------------------------------------------------------------

def test_lrc_semplice():
    assert leggi_lrc(LRC_FINTO) == (["Gatto blu sul tetto", "Luna di cartone"], [10.0, 14.5])


def test_lrc_ignora_vuote_simboli_e_metadati():
    lrc = ("[ar:I Finti]\n[ti:Canzone Finta]\n[length:03:00]\n[00:01.00]\n[00:02.00] ♪\n"
           "[00:03.00]♪ ♪\n[00:05.20] Prima riga \nriga senza tempo\n[00:07.00]...\n")
    assert leggi_lrc(lrc) == (["Prima riga"], [5.2])


def test_lrc_piu_tempi_per_riga_ordinati():
    lrc = "[00:20.00][00:05.00]Ritornello finto\n[00:10.00]Strofa finta\n"
    assert leggi_lrc(lrc) == (["Ritornello finto", "Strofa finta", "Ritornello finto"], [5.0, 10.0, 20.0])


def test_lrc_offset_e_minuti():
    # offset positivo: il testo compare prima (tempo - offset)
    righe, tempi = leggi_lrc("[offset:+500]\n[01:02.5]Uno\n[00:00.20]Zero\n")
    assert righe == ["Zero", "Uno"]
    assert tempi == pytest.approx([0.0, 62.0])
    assert leggi_lrc("[offset:-250]\n[00:01.000]Uno\n")[1] == pytest.approx([1.25])


def test_lrc_toglie_tempi_per_parola():
    assert leggi_lrc("[00:01.00]<00:01.00>Gatto <00:01.50>blu\n") == (["Gatto blu"], [1.0])


# --- cerca_testo -------------------------------------------------------------

def test_get_sincronizzato(http):
    http["risposte"]["/api/get"] = risultato(181.0)
    t = cerca_testo("Canzone Finta", "I Finti", 180.4)
    assert t == testo_online.TestoOnline(["Gatto blu sul tetto", "Luna di cartone"], [10.0, 14.5], "lrclib")
    r = http["richieste"][0]
    assert r["parametri"] == {"track_name": "Canzone Finta", "artist_name": "I Finti", "duration": "180"}
    assert r["agente"] == "Leggio/0.1 (https://github.com/amicoen-ops/leggio)"
    assert r["timeout"] == 10 and r["dati"] is None
    assert len(http["richieste"]) == 1


def test_ricerca_sceglie_per_durata_e_preferisce_synced(http):
    http["risposte"]["/api/search"] = [
        risultato(150.0),                                      # durata troppo diversa
        risultato(181.0, synced=None, plain="Solo testo\nSenza tempi"),
        risultato(184.0, synced="[00:01.00]Lontana\n"),        # sincronizzata, entro 5 s
        risultato(182.0, synced="[00:01.00]Vicina\n"),         # sincronizzata, la più vicina
    ]
    t = cerca_testo("Canzone Finta", "I Finti", 180.0)
    assert t.righe == ["Vicina"] and t.tempi == [1.0]
    assert [r["percorso"] for r in http["richieste"]] == ["/api/get", "/api/search"]
    assert http["richieste"][1]["parametri"] == {"track_name": "Canzone Finta", "artist_name": "I Finti"}


def test_solo_testo_semplice(http):
    http["risposte"]["/api/search"] = [risultato(180.0, synced="", plain="Riga uno\n\n♪\nRiga due\n")]
    assert cerca_testo("Canzone Finta", "I Finti", 180.0) == testo_online.TestoOnline(["Riga uno", "Riga due"], None, "lrclib")


def test_risultati_malformati_ignorati(http):
    http["risposte"]["/api/search"] = [
        risultato(180.0, synced=["non", "testo"], plain={"a": 1}),
        risultato(180.0, synced=12, plain="Riga buona"),
        "non un dizionario",
    ]
    assert cerca_testo("Canzone Finta", "I Finti", 180.0) == testo_online.TestoOnline(["Riga buona"], None, "lrclib")


def test_nessun_risultato_valido(http):
    http["risposte"]["/api/search"] = [risultato(200.0), risultato(180.0, instrumental=True,
                                                                  synced=None, plain=None)]
    assert cerca_testo("Canzone Finta", "I Finti", 180.0) is None


def test_artisti_multipli_prova_il_primo(http, monkeypatch):
    def urlopen(richiesta, timeout=None):
        url = urllib.parse.urlsplit(richiesta.full_url)
        q = dict(urllib.parse.parse_qsl(url.query))
        http["richieste"].append((url.path, q["artist_name"]))
        if q["artist_name"] == "I Finti" and url.path == "/api/get":
            return RispostaFinta(json.dumps(risultato(180.0)).encode())
        raise urllib.error.HTTPError(richiesta.full_url, 404, "Not Found", {}, None)

    monkeypatch.setattr(testo_online, "urlopen", urlopen)
    t = cerca_testo("Canzone Finta", "I Finti,Ospite & Amici", 180.0)
    assert t is not None and t.tempi == [10.0, 14.5]
    assert http["richieste"] == [("/api/get", "I Finti,Ospite & Amici"),
                                 ("/api/search", "I Finti,Ospite & Amici"), ("/api/get", "I Finti")]


def test_senza_artista_cerca_solo_titolo(http):
    http["risposte"]["/api/search"] = [risultato(180.0)]
    assert cerca_testo("Canzone Finta", None, 180.0) is not None
    assert [r["parametri"] for r in http["richieste"]] == [{"track_name": "Canzone Finta"}]


@pytest.mark.parametrize("errore", [
    urllib.error.URLError("rete assente"), TimeoutError("lento"), ConnectionResetError(),
    httpc.IncompleteRead(b""), httpc.BadStatusLine("x"), httpc.LineTooLong("riga"),
    urllib.error.HTTPError("u", 500, "errore", {}, None), b"non json {", b'"una stringa"'])
def test_errori_di_rete_danno_none(http, errore):
    http["risposte"]["/api/get"] = errore
    http["risposte"]["/api/search"] = errore
    assert cerca_testo("Canzone Finta", "I Finti", 180.0) is None


def test_titolo_vuoto_nessuna_richiesta(http):
    assert cerca_testo("", "I Finti", 180.0) is None and http["richieste"] == []


# --- leggi_tag ---------------------------------------------------------------

def _wav(percorso, **metadati):
    grezzo = percorso.with_suffix(".grezzo.wav")
    sf.write(str(grezzo), np.zeros(4410), 44100)
    argomenti = [x for k, v in metadati.items() for x in ("-metadata", f"{k}={v}")]
    subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(), "-y", "-loglevel", "error", "-i", str(grezzo),
                    *argomenti, str(percorso)], check=True)
    grezzo.unlink()
    return percorso


def test_tag_dal_file(tmp_path):
    f = _wav(tmp_path / "x.mp3", title="Canzone = Finta; prova", artist="I Finti")
    assert leggi_tag(f) == ("Canzone = Finta; prova", "I Finti")


def test_tag_dal_nome_file(tmp_path):
    assert leggi_tag(_wav(tmp_path / "I Finti - Canzone Finta.wav")) == ("Canzone Finta", "I Finti")
    assert leggi_tag(_wav(tmp_path / "canzone_finta.wav")) == ("canzone_finta", None)


def test_tag_file_illeggibile(tmp_path):
    f = tmp_path / "rotto.mp3"
    f.write_bytes(b"niente")
    assert leggi_tag(f) == ("rotto", None)


# --- ancore e controlla_righe ----------------------------------------------

def test_ancore_tratti_di_almeno_tre_righe():
    # due tratti con scarto costante diverso (versione con intermezzo diverso): tutte ancore
    assert ancore([-9.0, -8.7, -9.1, 7.0, 6.5, 7.2]) == [True] * 6
    # salto di 1,7 s, scarti oltre 15 s, righe senza parole, tratto di sole 2 righe
    assert ancore([0.3, 0.4, 0.2, -1.5, -40.0, -40.2, -40.1, None, 2.0, 2.1]) == \
        [True, True, True] + [False] * 7


def test_ancore_deriva_lenta_tagliata_dalla_mediana():
    assert ancore([0.0, 1.4, 2.8, 4.2, 5.6, 7.0, 8.4]) == [False] + [True] * 5 + [False]


def _parole(*righe):
    """righe = [(inizio, ["parola", ...]), ...]: parole da 0,4 s ogni 0,5 s."""
    parole, a_capo = [], []
    for inizio, testi in righe:
        if parole:
            a_capo.append(len(parole))
        parole += [Parola(t, inizio + 0.5 * i, inizio + 0.5 * i + 0.4) for i, t in enumerate(testi)]
    return parole, a_capo


def _mai(k, a, b):
    raise AssertionError("non deve riallineare")


def test_controllo_tutte_ancore_niente_da_fare():
    parole, a_capo = _parole((11.0, ["a", "b"]), (21.2, ["c"]), (31.0, ["d"]), (47.0, ["e"]),
                             (57.0, ["f"]), (67.0, ["g"]))
    nuove, nuovo_a_capo, c = controlla_righe(parole, a_capo, ["a b", "c", "d", "e", "f", "g"],
                                             [10.0, 20.0, 30.0, 40.0, 50.0, 60.0], 100.0, _mai)
    assert nuove == parole and nuovo_a_capo == a_capo
    assert c.accettato and c.stati == ["ancora"] * 6
    assert c.scarti == pytest.approx([1.0, 1.2, 1.0, 7.0, 7.0, 7.0])


def test_controllo_righe_perse_riallineate_o_messe_sui_tempi_lrc():
    # righe 0-2 buone (scarto 0,5); 3-5 schiacciate dall'allineatore su 22 s
    parole, a_capo = _parole((0.5, ["z"]), (10.5, ["a"]), (20.5, ["b"]), (22.0, ["c", "d"]),
                             (22.5, ["e"]), (22.8, ["f"]))
    chiamate = []

    def riallinea(k, a, b):
        chiamate.append((k, round(a, 2), round(b, 2)))
        if k == 3:   # ritrovata: 0,3 s dopo il tempo atteso, probabilità alta
            return [Parola("c", 30.8, 31.2), Parola("d", 31.3, 31.6)], 0.8
        if k == 4:   # probabilità bassa: non si sente, si usano i tempi LRC
            return [Parola("e", a, a + 0.4)], 0.1
        return [Parola("f", 60.0, 60.4)], 0.9  # troppo lontana dal tempo atteso (50,8)

    nuove, nuovo_a_capo, c = controlla_righe(parole, a_capo, ["z", "a", "b", "c d", "e", "f"],
                                             [0.0, 10.0, 20.0, 30.0, 40.0, 50.0], 100.0, riallinea)
    assert c.stati == ["ancora"] * 3 + ["riallineata", "lrc", "lrc"]
    assert c.accettato  # 4 righe verificate su 6
    # finestre: dal tempo atteso - 2 s (non prima della fine della riga prima) al successivo + 2 s
    assert chiamate == [(3, 28.5, 42.5), (4, 38.8, 52.8), (5, 48.8, 58.8)]
    assert [p.testo for p in nuove] == list("zabcdef") and nuovo_a_capo == [1, 2, 3, 5, 6]
    assert (nuove[3].inizio, nuove[4].inizio) == (30.8, 31.3)
    assert nuove[5].inizio == pytest.approx(40.8)  # LRC + scarto locale (quello della riga 3)
    assert nuove[6].inizio == pytest.approx(50.8)
    assert all(p.fine - p.inizio <= 1.5 + 1e-9 for p in nuove)


def test_controllo_parole_lrc_distribuite_fino_alla_riga_dopo():
    parole, a_capo = _parole((1.0, ["z"]), (11.0, ["a"]), (21.0, ["b"]), (39.0, ["c", "d", "e"]),
                             (35.0, ["f"]), (41.0, ["g"]), (45.0, ["h"]))
    nuove, _, c = controlla_righe(parole, a_capo, ["z", "a", "b", "c d e", "f", "g", "h"],
                                  [0.0, 10.0, 20.0, 30.0, 34.0, 40.0, 44.0], 100.0,
                                  lambda k, a, b: ([], 0.0))
    assert c.stati == ["ancora"] * 3 + ["lrc"] + ["ancora"] * 3
    assert [p.inizio for p in nuove[3:6]] == pytest.approx([31.0, 31.0 + 4 / 3, 31.0 + 8 / 3], abs=1e-3)
    assert nuove[5].fine == pytest.approx(35.0, abs=1e-3)


def test_controllo_riga_lrc_senza_spazio_resta_in_ordine():
    # riga 3 persa, ma la riga dopo (ancora) parte prima della fine della riga 2:
    # le parole della riga 3 devono restare fra le vicine, con inizi crescenti
    parole, a_capo = _parole((0.0, ["a"]), (10.0, ["b"]), (19.6, ["c", "d"]), (90.0, ["e", "f"]),
                             (20.3, ["g"]), (30.0, ["h"]), (40.0, ["i"]))
    nuove, _, c = controlla_righe(parole, a_capo, ["a", "b", "c d", "e f", "g", "h", "i"],
                                  [0.0, 10.0, 19.6, 20.15, 20.3, 30.0, 40.0], 100.0, _mai)
    assert c.stati == ["ancora"] * 3 + ["lrc"] + ["ancora"] * 3
    inizi = [p.inizio for p in nuove]
    assert inizi == sorted(inizi)
    assert 20.1 <= nuove[4].inizio < nuove[5].inizio < 20.3 and nuove[5].fine <= 20.3 + 1e-9


def test_controllo_righe_oltre_la_fine_scartate():
    parole, a_capo = _parole((0.0, ["a"]), (10.0, ["b"]), (20.0, ["c"]), (29.0, ["d"]), (29.5, ["e"]))
    nuove, nuovo_a_capo, c = controlla_righe(parole, a_capo, list("abcde"), [0.0, 10.0, 20.0, 31.0, 40.0],
                                             30.0, lambda k, a, b: ([], 0.0))
    assert c.stati == ["ancora"] * 3 + ["fuori", "fuori"]
    assert [p.testo for p in nuove] == ["a", "b", "c"] and nuovo_a_capo == [1, 2] and c.accettato


def test_controllo_testo_sbagliato_scartato():
    # nessuna ancora e righe che non si sentono: testo non di questo audio
    parole, a_capo = _parole((3.0, ["a"]), (40.0, ["b"]), (41.0, ["c"]), (90.0, ["d"]))
    _, _, c = controlla_righe(parole, a_capo, list("abcd"), [10.0, 20.0, 30.0, 40.0], 100.0,
                              lambda k, a, b: ([Parola("x", a + 0.1, a + 0.5)], 0.15))
    assert not c.accettato and "ancora" not in c.stati


def test_controllo_senza_ancore_riallinea_con_scarto_zero():
    parole, a_capo = _parole((3.0, ["a"]), (3.5, ["b"]), (4.0, ["c"]))
    _, _, c = controlla_righe(parole, a_capo, list("abc"), [10.0, 20.0, 30.0], 100.0,
                              lambda k, a, b: ([Parola("x", a + 2.3, a + 2.6)], 0.7))
    assert c.accettato and c.stati == ["riallineata"] * 3


def test_controllo_a_capo_incompleti_usa_le_lettere():
    # l'allineatore ha perso gli a capo: le righe si ritrovano contando le lettere
    parole, _ = _parole((11.0, ["gatto", "blu"]), (21.0, ["luna"]), (31.0, ["sole"]))
    nuove, a_capo, c = controlla_righe(parole, [], ["gatto blu", "luna", "sole"], [10.0, 20.0, 30.0],
                                       100.0, _mai)
    assert a_capo == [2, 3] and c.accettato and c.scarti == pytest.approx([1.0, 1.0, 1.0])


def test_controllo_scarto_locale_dalla_riga_piu_vicina_nel_tempo():
    # prima dell'intermezzo scarto -9, dopo +7 (versione con intermezzo diverso):
    # la riga 3 (persa) si cerca con lo scarto della riga 4, più vicina nel tempo LRC
    parole, a_capo = _parole((1.0, ["a"]), (11.0, ["b"]), (21.0, ["c"]), (90.0, ["d"]),
                             (113.0, ["e"]), (117.0, ["f"]), (121.0, ["g"]))
    chiamate = []

    def riallinea(k, a, b):
        chiamate.append((k, a, b))
        return [Parola("d", 108.5, 108.9)], 0.8

    nuove, _, c = controlla_righe(parole, a_capo, list("abcdefg"),
                                  [10.0, 20.0, 30.0, 102.0, 106.0, 110.0, 114.0], 200.0, riallinea)
    assert c.stati == ["ancora"] * 3 + ["riallineata"] + ["ancora"] * 3
    assert chiamate == [(3, 107.0, 113.0)]  # atteso 102 + 7; fino all'inizio della riga 4
    assert nuove[3].inizio == 108.5
