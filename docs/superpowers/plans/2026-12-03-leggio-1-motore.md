# Leggio — Piano 1: motore di elaborazione sul PC

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Da un file audio qualsiasi produrre, in una cartella canzone, `base.mp3`, `voce.mp3`, `song.json` (ritmo, accordi, testo con tempi, righe canzoniere, melodia) e `melodia.musicxml`, con un comando `python -m leggio elabora <file> --out <cartella>`.

**Architecture:** Pacchetto Python `leggio` in `pc/`. I passi con modelli (separazione, ritmo, accordi, testo, altezza della voce) sono moduli sottili attorno alle librerie; tutta la logica musicale (trasporto, aggancio accordi-parole, segmentazione e quantizzazione della melodia, tonalità, spartito) è in funzioni pure provate con dati sintetici. `pipeline.py` le collega e riporta l'avanzamento con una callback.

**Tech Stack:** Python 3.11, numpy, soundfile, ffmpeg (via `imageio-ffmpeg`), `audio-separator` (RoFormer) + `demucs`, `beat_this`, `faster-whisper` + `stable-ts`, RMVPE/`torchcrepe` per l'altezza, libreria accordi scelta nel Task 1, `music21`, pytest.

**Spec:** `docs/superpowers/specs/2026-12-03-leggio-design.md` (§7.2 pipeline, §1 tabella strumenti, §4 anti-obiettivi).

Piani successivi (non qui): 2 = server PC + interfaccia web; 3 = `.leggio`, Android/Capacitor, GitHub Pages, Actions, installatore Windows.

## Global Constraints

- Gira su **Windows 10/11, solo CPU** (riferimento i5/Ryzen 5, 8 GB). Nessun codice che richieda CUDA; `torch` CPU.
- Uso personale: ammesse librerie/modelli con licenza non commerciale o di ricerca; scegliere **le migliori per qualità**.
- Obiettivo ~10 min per canzone di 4 min in qualità standard; se non si raggiunge si sacrifica il tempo, non la qualità.
- Testi, commenti, messaggi di avanzamento, commit: **in italiano**, frasi semplici (convenzione HORIZON).
- Accordi in notazione anglosassone nei dati (`C`, `Am`, `G7`, `Bb`); la resa in Do-Re-Mi è solo una funzione di visualizzazione.
- `song.json` contiene sempre i dati in **Concert**; il trasporto è calcolato a parte (`armonia.py`, `spartito.py`), così accordi e spartito restano coerenti.
- Strumenti (intervallo di trasporto scritto, modulo 12): `concert` 0, `sib` 2, `mib` 9, `ukulele` 0. L'ottava dello spartito trasportato si sceglie per stare nell'estensione scritta del sax **Si♭3–Fa6 (MIDI 58–89)**; questo copre sia sax tenore (nona) sia contralto (sesta) senza chiedere il modello di sax. [interpretazione del costruttore dello §1 della spec]
- Canzoni di prova reali **mai nel repository** (`pc/prove/canzoni/` in `.gitignore`).

## Review Focus

1. **Canzone senza voce o con voce solo in parte** (intro lunghe, strumentali): niente parole inventate da Whisper (allucinazioni su silenzio), accordi comunque presenti, righe strumentali `| C | G |`. → test in Task 5 e Task 6.
2. **Ortografia enarmonica**: `A#` contro `Bb`, e tonalità trasportate con troppe alterazioni (concert Mi maggiore per Mi♭ → `Db` e non `C#`). → test in Task 2.
3. **File audio "strani"**: mono, 48 kHz, m4a/ogg, durata < 10 s, file corrotto → errore chiaro in italiano, non un traceback. → test in Task 3.
4. **Vibrato, portamenti e note tenute** della voce che diventano molte note brevi → spartito illeggibile (anti-obiettivo §4). → test in Task 7.
5. **Tempo che varia** (rubato, rallentando finale): la quantizzazione deve seguire i beat rilevati, non un BPM fisso. → test in Task 7.

---

### Task 1: Ambiente, prova comparativa dei modelli e decisione

Spike: decide le librerie per accordi e altezza della voce, misura i tempi su CPU. Codice di prova, non di prodotto.

**Files:**
- Create: `pc/pyproject.toml`, `pc/leggio/__init__.py`, `.gitignore`, `pc/prove/confronto.py`, `docs/prove/2026-12-confronto-modelli.md`

- [ ] **Step 1:** `pyproject.toml` con dipendenze (sezione sopra) e extra `[dev]` con pytest; `.gitignore` con `pc/prove/canzoni/`, `pc/prove/risultati/`, `__pycache__`, `*.wav`, `*.mp3`.
- [ ] **Step 2:** Installare in un venv; verificare `python -c "import torch, demucs, faster_whisper, music21"`. Se un modello non si scarica (rete), annotarlo nel documento e proseguire con gli altri.
- [ ] **Step 3:** `confronto.py <cartella canzoni>`: per ogni canzone esegue i candidati e salva in `pc/prove/risultati/<canzone>/` stem, accordi come `.lab` (`inizio fine simbolo`), melodia come MIDI, e un CSV dei tempi. Candidati:
  - separazione: `audio-separator` con il miglior modello voce Mel-Band/BS-RoFormer disponibile, contro `htdemucs`;
  - accordi: almeno due tra BTC (ISMIR19), madmom `CNNChordFeatureProcessor`+`CRFChordRecognitionProcessor`, Chordino (`chord-extractor`);
  - altezza voce: RMVPE contro `torchcrepe` (modello `full`) sulla voce separata;
  - testo: `faster-whisper` `large-v3-turbo` int8 contro `small`.
- [ ] **Step 4:** Eseguire su 5–10 canzoni dell'utente (italiane e inglesi, pop/rock/cantautorato) messe in `pc/prove/canzoni/`. Se l'utente non le ha ancora date, usare 2 brani di pubblico dominio/licenza libera e segnarlo.
- [ ] **Step 5:** Scrivere `docs/prove/2026-12-confronto-modelli.md`: tabella tempi CPU per passo, giudizio su accordi e melodia (ascolto + confronto con accordi noti della canzone), **scelta finale per ogni passo** con motivo. I Task 4–7 usano queste scelte.
- [ ] **Step 6:** Commit `prova: confronto dei modelli e scelte`.

---

### Task 2: Modello dati e armonia (trasporto, ortografia, Do-Re-Mi)

**Files:**
- Create: `pc/leggio/modello.py`, `pc/leggio/armonia.py`
- Test: `pc/tests/test_modello.py`, `pc/tests/test_armonia.py`

**Interfaces:**
- Produces (`modello.py`, dataclass con `to_dict()`/`from_dict()`):
  - `Accordo(inizio: float, fine: float, simbolo: str)` — simbolo `"N"` = nessun accordo
  - `Parola(testo: str, inizio: float, fine: float)`
  - `Nota(midi: int, inizio: float, fine: float)`
  - `NotaQ(midi: int | None, battuta: int, pos: int, durata: int)` — `pos`/`durata` in unità di griglia; `midi=None` = pausa
  - `Ritmo(bpm: float, beats: list[float], downbeats: list[float], metro: int)` — `metro` = beat per battuta (3, 4, 6)
  - `Riga(parole: list[Parola], accordi: dict[int, str], strumentale: list[str])` — `accordi`: indice parola → simbolo; `strumentale` non vuoto = riga solo accordi
  - `Song(versione: int, id: str, titolo: str, artista: str, durata: float, tonalita: str, ritmo: Ritmo, accordi: list[Accordo], parole: list[Parola], righe: list[Riga], note: list[Nota], griglia: int)`; `salva_json(song, path)`, `carica_json(path) -> Song`; `versione = 1`
- Produces (`armonia.py`):
  - `STRUMENTI: dict[str, int] = {"concert": 0, "sib": 2, "mib": 9, "ukulele": 0}`
  - `analizza(simbolo: str) -> tuple[int, str, int | None]` — (radice 0–11, qualità, basso o None); accetta `C`, `C#m7`, `Bbmaj7`, `F/A`, `Gsus4`, `Bdim`, `N`
  - `tonalita_scritta(tonalita: str, semitoni: int) -> str` — tonalità di destinazione con meno alterazioni (es. `"E"` +9 → `"Db"`, non `"C#"`); `tonalita` come `"C"`, `"Am"`, `"F#m"`
  - `trasporta(simbolo: str, semitoni: int, tonalita_dest: str) -> str` — ortografia secondo la tonalità di destinazione
  - `in_doremi(simbolo: str) -> str` — `"Am7"` → `"Lam7"`, `"Bb"` → `"Si♭"`, `"F#m"` → `"Fa#m"`

- [ ] **Step 1: test che falliscono**

```python
def test_song_json_andata_ritorno(tmp_path):
    s = esempio_song()                # costruttore di comodo nel test
    salva_json(s, tmp_path/"song.json")
    assert carica_json(tmp_path/"song.json") == s

def test_trasporto_sib_e_mib():
    assert trasporta("C", 2, "D") == "D"
    assert trasporta("Am7", 9, "A") == "F#m7"
    assert trasporta("F/A", 2, "G") == "G/B"

def test_ortografia_per_tonalita():
    assert trasporta("A#", 0, "F") == "Bb"
    assert tonalita_scritta("E", 9) == "Db"
    assert tonalita_scritta("Bb", 2) == "C"
    assert tonalita_scritta("F#m", 9) == "Ebm"

def test_nessun_accordo_resta_N():
    assert trasporta("N", 9, "A") == "N"

def test_doremi():
    assert in_doremi("Am7") == "Lam7"
    assert in_doremi("Bb") == "Si♭"
    assert in_doremi("F#m") == "Fa#m"

def test_simbolo_non_valido():
    with pytest.raises(ValueError):
        analizza("H7")
```

- [ ] **Step 2:** `pytest pc/tests -q` → FAIL (moduli mancanti).
- [ ] **Step 3:** Implementare le firme sopra. Ortografia: per ogni tonalità di destinazione usare la scala di diesis o bemolli del suo circolo; `tonalita_scritta` sceglie tra le due grafie enarmoniche quella con meno alterazioni (a parità, bemolli).
- [ ] **Step 4:** `pytest pc/tests -q` → PASS.
- [ ] **Step 5:** Commit `motore: modello dati e trasporto degli accordi`.

---

### Task 3: Decodifica audio e separazione voce/base

**Files:**
- Create: `pc/leggio/audio.py`, `pc/leggio/separazione.py`
- Test: `pc/tests/test_audio.py`, `pc/tests/test_separazione.py`

**Interfaces:**
- Produces:
  - `class ErroreAudio(Exception)` — messaggio in italiano per l'utente
  - `decodifica(sorgente: Path, dest_wav: Path) -> float` — WAV 44,1 kHz stereo 16 bit con ffmpeg; ritorna la durata in s; `ErroreAudio("File audio non leggibile: …")` se ffmpeg fallisce, `ErroreAudio("Canzone troppo corta (meno di 10 secondi)")` se < 10 s
  - `in_mp3(wav: Path, mp3: Path, kbps: int = 192) -> None`
  - `separa(wav: Path, cartella: Path, qualita: str = "alta", progresso: Callable[[float], None] = lambda p: None) -> tuple[Path, Path]` — ritorna `(base.wav, voce.wav)`; `qualita` `"alta"` = modello RoFormer scelto nel Task 1, `"veloce"` = `htdemucs`

- [ ] **Step 1: test che falliscono** (audio sintetico generato nel test con numpy + soundfile; ffmpeg per gli altri formati)

```python
def test_mono_48k_diventa_stereo_44k(tmp_path): ...   # durata ≈ 12.0 ± 0.05, sf.info: 44100 Hz, 2 canali
def test_ogg_e_m4a_accettati(tmp_path): ...
def test_file_corrotto_errore_italiano(tmp_path):
    (tmp_path/"x.mp3").write_bytes(b"non audio")
    with pytest.raises(ErroreAudio, match="non leggibile"):
        decodifica(tmp_path/"x.mp3", tmp_path/"o.wav")
def test_troppo_corta(tmp_path): ...                    # 5 s → match "troppo corta"

@pytest.mark.modelli
def test_separa_mix_sintetico(tmp_path):
    # mix = accordo sostenuto (sinusoidi 220/277/330 Hz) + "voce" (sinusoide con vibrato 5 Hz a 440 Hz, a tratti)
    base, voce = separa(mix, tmp_path, qualita="veloce")
    # energia della voce nei tratti senza "voce" < 10% di quella nei tratti con "voce"
```

- [ ] **Step 2:** `pytest pc/tests -q -m "not modelli"` → FAIL.
- [ ] **Step 3:** Implementare; ffmpeg da `imageio_ffmpeg.get_ffmpeg_exe()` (nessuna installazione a mano su Windows). `separa` esegue il modello a segmenti, per restare in 8 GB.
- [ ] **Step 4:** `pytest pc/tests -q` (con `-m modelli` se i modelli sono scaricabili) → PASS.
- [ ] **Step 5:** Commit `motore: decodifica e separazione della voce`.

---

### Task 4: Ritmo, accordi e tonalità

**Files:**
- Create: `pc/leggio/ritmo.py`, `pc/leggio/accordi.py`, `pc/leggio/tonalita.py`
- Test: `pc/tests/test_accordi.py`, `pc/tests/test_tonalita.py`

**Interfaces:**
- Consumes: `Ritmo`, `Accordo`, `Nota` (Task 2)
- Produces:
  - `analizza_ritmo(base_wav: Path) -> Ritmo` — `beat_this` (beat + downbeat); `metro` = moda dei beat tra downbeat
  - `riconosci_accordi(base_wav: Path) -> list[Accordo]` — libreria scelta nel Task 1; simboli normalizzati al vocabolario `maj, m, 7, maj7, m7, sus2, sus4, dim, aug` (altri ridotti al più vicino)
  - `pulisci_accordi(grezzi: list[Accordo], ritmo: Ritmo) -> list[Accordo]` — pura: inizi agganciati al beat più vicino; accordi più corti di 1 beat fusi col precedente; uguali consecutivi fusi
  - `stima_tonalita(accordi: list[Accordo], note: list[Nota]) -> str` — pura: profili Krumhansl-Schmuckler su durate di radici/terze degli accordi + note della melodia; ritorna `"C"`…`"B"` o `"Am"`… con grafia della tonalità più semplice

- [ ] **Step 1: test che falliscono**

```python
def test_aggancio_al_beat():
    r = Ritmo(120, [i*0.5 for i in range(40)], [i*2.0 for i in range(10)], 4)
    out = pulisci_accordi([Accordo(0.1,1.95,"C"), Accordo(1.95,2.2,"F"), Accordo(2.2,4.02,"G")], r)
    assert [(a.inizio, a.simbolo) for a in out] == [(0.0,"C"), (2.0,"G")]   # F di 0,25 s fuso; G 2,2 → beat 2,0

def test_uguali_consecutivi_fusi(): ...
def test_tonalita_do_maggiore():   # C F G C Am F G C con note della scala di Do
    assert stima_tonalita(accordi, note) == "C"
def test_tonalita_la_minore(): ...  # Am Dm E Am → "Am"
def test_tonalita_bemolle(): ...    # Bb Eb F → "Bb" (non "A#")
```

- [ ] **Step 2:** FAIL. **Step 3:** Implementare. **Step 4:** PASS (+ `-m modelli` su un estratto di 20 s della canzone di prova: almeno un downbeat ogni 2,5 s, accordi non vuoti).
- [ ] **Step 5:** Commit `motore: ritmo, accordi e tonalità`.

---

### Task 5: Testo con tempi per parola e righe

**Files:**
- Create: `pc/leggio/testo.py`
- Test: `pc/tests/test_testo.py`

**Interfaces:**
- Consumes: `Parola` (Task 2)
- Produces:
  - `trascrivi(voce_wav: Path, lingua: str | None = None, modello: str = "large-v3-turbo") -> list[Parola]` — faster-whisper int8, `word_timestamps=True`, `vad_filter=True`, `condition_on_previous_text=False`; scarta parole con probabilità < 0,3 o in tratti dove la voce separata è sotto −45 dBFS (contro le allucinazioni)
  - `allinea(voce_wav: Path, testo: str, lingua: str | None = None) -> list[Parola]` — `stable-ts` `align` col testo incollato; le righe del testo incollato diventano righe vere (vedi sotto)
  - `in_righe(parole: list[Parola], a_capo: list[int] | None = None) -> list[list[Parola]]` — pura: nuova riga se pausa ≥ 0,8 s, o dopo 9 parole, o agli indici `a_capo` (dal testo incollato)

- [ ] **Step 1: test che falliscono**

```python
def test_righe_per_pausa():
    p = [Parola("ciao",0,0.4), Parola("amore",0.5,1.0), Parola("mio",2.0,2.4)]
    assert [[w.testo for w in r] for r in in_righe(p)] == [["ciao","amore"],["mio"]]
def test_righe_max_9_parole(): ...
def test_righe_da_testo_incollato(): ...   # a_capo=[2] spezza dopo la 2ª parola anche senza pausa

@pytest.mark.modelli
def test_silenzio_nessuna_parola(tmp_path):
    # 20 s di silenzio + rumore a −60 dBFS
    assert trascrivi(silenzio) == []
```

- [ ] **Step 2:** FAIL. **Step 3:** Implementare. **Step 4:** PASS.
- [ ] **Step 5:** Commit `motore: testo con tempi per parola`.

---

### Task 6: Accordi sopra le parole (righe canzoniere)

**Files:**
- Create: `pc/leggio/aggancio.py`
- Test: `pc/tests/test_aggancio.py`

**Interfaces:**
- Consumes: `Accordo`, `Parola`, `Riga`, `Ritmo` (Task 2), `in_righe` (Task 5)
- Produces: `componi_righe(righe_parole: list[list[Parola]], accordi: list[Accordo], ritmo: Ritmo) -> list[Riga]` — pura. Regole:
  - un cambio d'accordo che cade dentro una riga cantata va sulla parola il cui `inizio` è più vicino (anticipo/ritardo massimo 1 beat); se due cambi finiscono sulla stessa parola, resta l'ultimo;
  - l'accordo che suona all'inizio di ogni riga cantata è sempre scritto sulla prima parola, anche se non cambia lì;
  - tratti senza parole lunghi ≥ 2 battute (prima, tra e dopo le righe) diventano `Riga(parole=[], accordi={}, strumentale=[…])` con un simbolo per battuta (accordo al downbeat; ripetuto se dura);
  - `"N"` non compare mai nelle righe.

- [ ] **Step 1: test che falliscono**

```python
def test_cambio_su_parola_vicina(): ...        # G a 2,05 s, parole a 1,6/2,0/2,4 → accordi {0:"C",1:"G"}
def test_primo_accordo_ripetuto_a_inizio_riga(): ...
def test_intro_strumentale():                   # 4 battute senza voce: C G Am F
    assert righe[0].strumentale == ["C","G","Am","F"]
def test_canzone_senza_parole():                # parole=[] → solo righe strumentali, nessun errore
def test_N_mai_mostrato(): ...
```

- [ ] **Step 2:** FAIL. **Step 3:** Implementare. **Step 4:** PASS.
- [ ] **Step 5:** Commit `motore: accordi sopra le parole`.

---

### Task 7: Melodia — altezza, note, quantizzazione

**Files:**
- Create: `pc/leggio/melodia.py`
- Test: `pc/tests/test_melodia.py`

**Interfaces:**
- Consumes: `Nota`, `NotaQ`, `Ritmo` (Task 2)
- Produces:
  - `altezza(voce_wav: Path) -> tuple[np.ndarray, np.ndarray, np.ndarray]` — tempi (s), f0 (Hz, 0 = non sonoro), confidenza; modello scelto nel Task 1, passo 10 ms
  - `segmenta(t, f0, conf, soglia_conf: float = 0.5) -> list[Nota]` — pura: altezza in semitoni mediata; nuova nota quando la mediana mobile (90 ms) si sposta di ≥ 0,7 semitoni per ≥ 60 ms; vibrato e portamenti dentro ±0,7 semitoni restano una nota; note < 90 ms scartate; buchi non sonori < 120 ms ricuciti
  - `quantizza(note: list[Nota], ritmo: Ritmo, griglia: int = 8) -> list[NotaQ]` — pura: `battuta` conta da 1 dal primo downbeat (note prima del primo downbeat = battuta 0, levare), `pos` da 0; `griglia` = suddivisioni per battuta in 4/4 (8 = crome, 16 = semicrome); posizioni calcolate **interpolando tra i beat rilevati** (non BPM fisso); durata minima 1 unità; pause < 1 unità assorbite dalla nota precedente; pause riempiono i vuoti così ogni battuta somma esattamente `griglia` unità (in 3/4: `griglia*3//4`; in 6/8: 6 crome con griglia 8)

- [ ] **Step 1: test che falliscono** (f0 sintetici)

```python
def test_vibrato_resta_una_nota():
    # 1 s di La4 con vibrato ±0,5 semitoni a 5,5 Hz
    assert [n.midi for n in segmenta(t, f0, conf)] == [69]
def test_portamento_due_note(): ...            # Do4 0,5 s, scivolata 80 ms, Mi4 0,5 s → [60, 64]
def test_note_brevissime_scartate(): ...       # spunto di 50 ms → ignorato
def test_battute_complete():
    for b in battute(quantizza(note, ritmo4_4, 8)):
        assert sum(n.durata for n in b) == 8
def test_segue_il_rallentando():
    # beat che si allargano da 0,5 a 0,7 s; nota sul 3° beat della battuta 5 → battuta 5, pos 4
def test_griglia_16_piu_fine(): ...
```

- [ ] **Step 2:** FAIL. **Step 3:** Implementare. **Step 4:** PASS.
- [ ] **Step 5:** Commit `motore: melodia dalla voce`.

---

### Task 8: Spartito MusicXML trasportato

**Files:**
- Create: `pc/leggio/spartito.py`
- Test: `pc/tests/test_spartito.py`

**Interfaces:**
- Consumes: `Song`, `NotaQ` (Task 2), `STRUMENTI`, `trasporta`, `tonalita_scritta` (Task 2), `quantizza` (Task 7)
- Produces:
  - `ottava_per_sax(midi_scritti: list[int]) -> int` — pura: spostamento in ottave (−2…+2) che massimizza le note in 58–89; a parità, quello più vicino a 0
  - `musicxml(song: Song, strumento: str, griglia: int | None = None) -> str` — con `music21`: chiave di violino, armatura = `tonalita_scritta(song.tonalita, STRUMENTI[strumento])`, metro da `song.ritmo.metro`, BPM, note trasportate di `STRUMENTI[strumento]` + `12*ottava_per_sax(...)` (per `concert`/`ukulele` nessuno spostamento d'ottava), **sillabe** delle parole sotto la nota che inizia più vicina, **simboli d'accordo** trasportati sopra; titolo e artista; ascii senza simboli speciali nei nomi file

- [ ] **Step 1: test che falliscono**

```python
def test_mib_armatura_e_note():
    xml = musicxml(song_in_do(), "mib")       # Do maggiore concert, melodia Do4-Mi4-Sol4
    s = music21.converter.parseData(xml)
    assert s.recurse().getElementsByClass("KeySignature")[0].sharps == 3   # La maggiore
    assert [p.midi for p in s.pitches][:3] == [69, 73, 76]   # +9, già in 58–89
def test_sib_trasporto(): ...                 # +2, Do4 → Re4 (62)
def test_ottava_per_sax():
    assert ottava_per_sax([50, 55, 62]) == 1   # +1 e +2 tutte in 58–89: vince il più vicino a 0
    assert ottava_per_sax([60, 64, 67]) == 0
def test_accordi_e_sillabe_presenti(): ...     # harmony "D" in sib; lyric "cia-" sotto la prima nota
def test_concert_uguale_alla_sorgente(): ...
```

- [ ] **Step 2:** FAIL. **Step 3:** Implementare. **Step 4:** PASS.
- [ ] **Step 5:** Commit `motore: spartito trasportato`.

---

### Task 9: Pipeline completa e comando

**Files:**
- Create: `pc/leggio/pipeline.py`, `pc/leggio/__main__.py`
- Test: `pc/tests/test_pipeline.py`

**Interfaces:**
- Consumes: tutto quanto sopra
- Produces:
  - `Opzioni(qualita: str = "alta", lingua: str | None = None, testo_incollato: str | None = None, griglia: int = 8, modello_testo: str = "large-v3-turbo")`
  - `elabora(sorgente: Path, cartella: Path, opzioni: Opzioni = Opzioni(), progresso: Callable[[str, float], None] = …) -> Song` — passi e pesi d'avanzamento: `"Preparo l'audio"` 2%, `"Separo la voce"` 50%, `"Cerco il tempo"` 5%, `"Riconosco gli accordi"` 8%, `"Trascrivo il testo"` 20%, `"Leggo la melodia"` 12%, `"Scrivo lo spartito"` 3%; scrive in `cartella`: `originale.<ext>`, `base.mp3`, `voce.mp3`, `song.json`, `melodia.musicxml` (Concert); i WAV intermedi si cancellano alla fine; con `testo_incollato` usa `allinea` invece di `trascrivi`
  - `python -m leggio elabora <file> --out <cartella> [--veloce] [--lingua it] [--testo testo.txt] [--griglia 16]` — stampa l'avanzamento in italiano, termina con il riepilogo (durata, tonalità, BPM, n. accordi, n. righe, n. note, tempo impiegato per passo); con `ErroreAudio` stampa il messaggio ed esce con codice 2

- [ ] **Step 1: test che falliscono** (passi con modelli sostituiti da finti via `monkeypatch`)

```python
def test_cartella_completa(tmp_path, finti):
    song = elabora(mix_sintetico, tmp_path/"c")
    assert {p.name for p in (tmp_path/"c").iterdir()} == {"originale.wav","base.mp3","voce.mp3","song.json","melodia.musicxml"}
    assert carica_json(tmp_path/"c"/"song.json") == song
def test_avanzamento_cresce_fino_a_1(tmp_path, finti): ...
def test_cli_file_corrotto_codice_2(tmp_path): ...
```

- [ ] **Step 2:** FAIL. **Step 3:** Implementare. **Step 4:** PASS.
- [ ] **Step 5: prova vera** — `python -m leggio elabora pc/prove/canzoni/<una>.mp3 --out pc/prove/risultati/finale` su 2 canzoni di prova; aprire `melodia.musicxml` (render con `music21` → PNG via MuseScore se presente, o controllo a mano dell'XML), annotare in `docs/prove/2026-12-confronto-modelli.md` tempi totali e giudizio. Il giudizio finale «spartito leggibile / accordi giusti» lo dà l'utente ascoltando.
- [ ] **Step 6:** Commit `motore: pipeline completa e comando elabora`; documentazione `docs/funzioni/motore.md` (cosa fa, cosa non fa, come provarlo, parte tecnica) come in HORIZON.
