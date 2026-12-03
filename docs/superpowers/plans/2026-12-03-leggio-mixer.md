# Mixer delle tracce (motore) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Il motore produce, oltre a base e voce, le tracce per il mixer: voce solista e cori sempre (qualità alta), sax e base senza sax su richiesta. Le descrive in `song.json` come `tracce` e legge la melodia dalla voce solista.

**Architecture:** `separazione.py` diventa generico: lo stesso separatore a pezzi da 60 s con dissolvenza serve quattro "lavori" (`alta`, `veloce`, `cori`, `sax`). Per `cori` e `sax` la traccia complementare si calcola per sottrazione. `modello.py` riceve `Traccia` e `Song.tracce`. `pipeline.py` aggiunge due passi e la scelta della voce per melodia e testo.

**Tech Stack:** Python 3.11, audio-separator (MDXC RoFormer karaoke, VR Wind_Inst), numpy, soundfile, pytest.

**Spec:** `docs/superpowers/specs/2026-12-03-leggio-mixer-design.md` (il §10 contiene le decisioni dopo la verifica del costruttore). Progetto generale: `docs/superpowers/specs/2026-12-03-leggio-design.md`.

## Global Constraints

- Modello dei cori: `mel_band_roformer_karaoke_aufr33_viperx_sdr_10.1956.ckpt` + `mel_band_roformer_karaoke_aufr33_viperx_sdr_10.1956_config.yaml`. È MDXC e usa gli stessi `mdxc_params` di "alta" (`segment_size 256, batch 1, overlap 2`).
- Modello del sax: `17_HP-Wind_Inst-UVR.pth`. È VR; restano i parametri VR predefiniti di audio-separator. Pesi in `pc/modelli/separatori/`.
- Traccia principale: per i cori è lo stem `(Vocals)`, cioè la voce solista; per il sax è lo stem `(Woodwinds)`. Attenzione: `(No Woodwinds)` NON va preso. Traccia complementare = ingresso − principale, così la somma ricostruisce sempre l'ingresso.
- "veloce" salta i cori. Il sax si può togliere in entrambe le qualità.
- Volumi predefiniti: base / base senza sax 1.0, sax 0.0, cori 0.3, voce solista 0.0.
- Compatibilità: un `song.json` senza `tracce` si carica con `tracce == []`.
- I file `base.mp3` e `voce.mp3` restano sempre.
- Repository pubblico: niente audio, testi delle canzoni o risultati nel repository. Messaggi all'utente e docstring in italiano.
- Test da `pc/`: `.venv/bin/python -m pytest -q -m "not modelli"` (oggi 250 passano).

## Review Focus

- Un ingresso mono o con lunghezze diverse fra gli stem: la sottrazione deve allinearsi alla lunghezza minima, senza errori di forma (test in Task 1).
- Un nome di stem inatteso dal modello: errore in italiano che elenca i file trovati, non un `None` silenzioso (test in Task 1).
- Il peso del modello cori/sax mancante: `elabora` si ferma subito con `ErroreLeggio` e il nome del file, solo se quel passo serve (test in Task 3).
- Canzone vecchia senza `tracce`: carica e salva senza perdere campi (test in Task 2).
- `--veloce --togli-sax`: produce 3 tracce (base senza sax, sax, voce) e la melodia usa `voce.wav` (test in Task 3).

---

### Task 1: Separazione generica e tracce per sottrazione

**Files:**
- Modify: `pc/leggio/separazione.py`
- Test: `pc/tests/test_separazione.py`

**Interfaces:**
- Produces:
  - `MODELLI`, `FILE_MODELLI` e `STEM_PRINCIPALE` con le chiavi `"alta"`, `"veloce"`, `"cori"`, `"sax"`.
    `STEM_PRINCIPALE = {"alta": "(vocals)", "veloce": "(vocals)", "cori": "(vocals)", "sax": "(woodwinds)"}`, confronto senza maiuscole sul nome del file.
  - `pesi_richiesti(lavoro: str) -> list[Path]`, per qualunque chiave.
  - `separa(wav, cartella, qualita="alta", progresso) -> (base.wav, voce.wav)`: invariata nel comportamento.
  - `separa_cori(voce_wav: Path, cartella: Path, progresso) -> tuple[Path, Path]`: ritorna `(voce_solista.wav, cori.wav)`.
  - `togli_sax(base_wav: Path, cartella: Path, progresso) -> tuple[Path, Path]`: ritorna `(sax.wav, base_senza_sax.wav)`.

- [ ] **Step 1: test che falliscono** (separatore finto via `monkeypatch` su `_crea_separatore`, come i test esistenti)
  - `test_separa_cori_somma_uguale_ingresso`: il finto ritorna `(Vocals)` = metà dell'ingresso. Atteso: `voce_solista + cori ≈ ingresso` (`atol=1e-3`, tenendo conto del PCM_16) e `cori ≈ metà`.
  - `test_togli_sax_sceglie_woodwinds_non_no_woodwinds`: il finto produce file `x_(No Woodwinds)_m.wav` (ingresso intero) e `x_(Woodwinds)_m.wav` (zeri). Atteso: `sax` tutto ≈ 0, `base_senza_sax` ≈ ingresso.
  - `test_stem_principale_mancante_errore_italiano`: il finto produce solo `(Instrumental)` con lavoro `"sax"`. Atteso: `RuntimeError` con il messaggio che contiene "Nessuna traccia" e il nome del file trovato.
  - `test_pesi_richiesti_cori_sax`: i nomi dei file corrispondono a quelli di Global Constraints.
  - `test_lunghezze_diverse_allineate`: il finto ritorna uno stem principale più corto di 100 campioni. Nessun errore, e le uscite hanno la lunghezza dell'ingresso.
- [ ] **Step 2:** eseguire `pytest tests/test_separazione.py -q` → FAIL (funzioni mancanti).
- [ ] **Step 3: implementazione.**
  - `_crea_separatore(lavoro, cartella)` usa `MODELLI[lavoro]`; i `mdxc_params` valgono per `"alta"` e `"cori"`.
  - `_separa_pezzo` sceglie lo stem con `STEM_PRINCIPALE[lavoro]`.
  - Il ciclo a pezzi con dissolvenza (oggi dentro `separa`) diventa `_separa_a_pezzi(wav, lavoro, progresso) -> (principale, resto, sr)`. Per `alta` e `veloce`, `resto` è la somma degli altri stem (come oggi); per `cori` e `sax`, `resto = ingresso − principale`, calcolato a pezzo ricomposto.
  - Il guadagno globale anti-clipping resta, applicato allo stesso fattore su entrambe le tracce.
  - Le uscite si scrivono in PCM_16.
- [ ] **Step 4:** `pytest tests/test_separazione.py -q` → PASS; suite completa → tutti PASS.
- [ ] **Step 5:** commit `motore: separazione generica, cori e sax con traccia complementare per sottrazione`.

### Task 2: Tracce in song.json

**Files:**
- Modify: `pc/leggio/modello.py`
- Test: `pc/tests/test_modello.py`

**Interfaces:**
- Produces:
  - `@dataclass Traccia(id: str, nome: str, file: str, volume: float)`, con `to_dict` e `from_dict`.
  - `Song.tracce: list[Traccia] = field(default_factory=list)` (ultimo campo, con default).
  - `tracce_predefinite(cori: bool, sax: bool) -> list[Traccia]`, funzione pura in `modello.py`.

  | `cori` | `sax` | Tracce, in quest'ordine (id → file) |
  |---|---|---|
  | sì | no | `base` → `base.mp3`; `voce_solista` → `voce_solista.mp3`; `cori` → `cori.mp3` |
  | sì | sì | `base_senza_sax` → `base_senza_sax.mp3`; `sax` → `sax.mp3`; `voce_solista`; `cori` |
  | no | no | `base`; `voce` → `voce.mp3`, volume 0.0 |
  | no | sì | `base_senza_sax`; `sax`; `voce` |

  Nomi mostrati: "Base", "Base senza sax", "Sax", "Voce solista", "Cori", "Voce". Volumi come in Global Constraints.

- [ ] **Step 1: test che falliscono**
  - `test_tracce_predefinite_quattro_casi`: id, file e volumi esatti per le 4 combinazioni della tabella.
  - `test_song_json_con_tracce_round_trip`: salva, carica, `==`.
  - `test_song_json_vecchio_senza_tracce`: un dict senza la chiave `tracce` si carica con `tracce == []`, e salvandolo di nuovo gli altri campi restano uguali.
- [ ] **Step 2:** FAIL. **Step 3:** implementare. **Step 4:** PASS + suite completa.
- [ ] **Step 5:** commit `motore: tracce del mixer in song.json`.

### Task 3: Pipeline e comando

**Files:**
- Modify: `pc/leggio/pipeline.py`, `pc/leggio/__main__.py`, `docs/funzioni/motore.md`
- Test: `pc/tests/test_pipeline.py`

**Interfaces:**
- Consumes: `separazione.separa_cori`, `separazione.togli_sax`, `separazione.pesi_richiesti` (Task 1); `tracce_predefinite`, `Song.tracce` (Task 2).
- Produces:
  - `Opzioni.togli_sax: bool = False`.
  - `pipeline.MELODIA_DA_SOLISTA: bool = True`: costante di modulo; Task 4 la può portare a `False`.
  - `pesi_mancanti(qualita: str, togli_sax: bool = False) -> list[Path]` e `controlla_pesi(qualita: str, togli_sax: bool = False)`. I pesi dei cori si chiedono solo con `qualita == "alta"`, quelli del sax solo con `togli_sax`.
  - CLI: `--togli-sax`. Il riepilogo stampa una riga `Tracce: base, voce solista, cori` con i nomi mostrati, separati da virgola.

- [ ] **Step 1: test che falliscono** (con i finti esistenti; aggiungere finti per `separa_cori` e `togli_sax` che scrivono WAV brevi)
  - `test_alta_produce_cori`: la cartella contiene anche `voce_solista.mp3` e `cori.mp3`; `song.tracce == tracce_predefinite(True, False)`.
  - `test_togli_sax_quattro_tracce`: con `Opzioni(togli_sax=True)` ci sono `sax.mp3` e `base_senza_sax.mp3`, e le tracce sono le 4 attese.
  - `test_veloce_togli_sax_tre_tracce_e_melodia_da_voce`: `qualita="veloce", togli_sax=True` → `separa_cori` non chiamata; tracce = `tracce_predefinite(False, True)`; `melodia.altezza` riceve `voce.wav`.
  - `test_melodia_e_testo_da_solista`: in "alta", `melodia.altezza` e l'allineamento del testo ricevono `voce_solista.wav`. Accordi e ritmo ricevono `base.wav`, anche con `togli_sax`.
  - `test_peso_cori_mancante_solo_se_serve`: con il peso dei cori mancante, "alta" → `ErroreLeggio` che nomina il file; "veloce" → nessun errore.
  - `test_wav_intermedi_cancellati`: nella cartella non resta nessun `.wav`.
  - `test_avanzamento_cresce_fino_a_1`: aggiornato con i nuovi passi; monotono, finisce a 1.0.
  - `test_cli_togli_sax`: `--togli-sax` arriva in `Opzioni`; il riepilogo contiene `Tracce:`.
- [ ] **Step 2:** FAIL.
- [ ] **Step 3: implementazione.**
  - Nuovi passi e pesi d'avanzamento (somma 100): `"Preparo l'audio"` 2, `"Separo la voce"` 35, `"Separo i cori"` 22, `"Tolgo il sax"` 8, `"Cerco il tempo"` 4, `"Riconosco gli accordi"` 6, `"Trascrivo il testo"` 13, `"Leggo la melodia"` 8, `"Scrivo lo spartito"` 2.
  - Un passo saltato si segna subito come completo.
  - Voce per melodia e testo: `voce_solista.wav` se i cori ci sono e `MELODIA_DA_SOLISTA`, altrimenti `voce.wav`.
  - Gli mp3 delle tracce si scrivono con `audio.in_mp3`; tutti i WAV intermedi vanno nella pulizia `finally`.
  - In `motore.md`: l'opzione, i file prodotti, i tempi stimati e i due pesi nuovi nella sezione di installazione.
- [ ] **Step 4:** PASS + suite completa.
- [ ] **Step 5:** commit `motore: passi cori e sax, tracce nella cartella, --togli-sax`.

### Task 4: Prova vera e decisione sulla melodia

**Files:**
- Modify: `docs/prove/2026-12-confronto-modelli.md`, `pc/leggio/pipeline.py` (solo `MELODIA_DA_SOLISTA`, se la misura lo chiede)
- Script di prova nello scratchpad, non nel repository.

- [ ] **Step 1:** melodia da `voce` contro `voce_solista` su almeno 2 canzoni con cori (per esempio `venus`, `heart_of_glass`, `dove_e_quando`). Usare le voci separate già presenti in `pc/prove/risultati/finale/*/voce.mp3` oppure separare con "alta", poi `separa_cori`. Annotare per ciascuna: numero di note di `segmenta`, salti d'ottava (intervalli > 12 semitoni fra note vicine) e numero di parole agganciate dal testo LRCLIB.
  - **Regola** (spec §10): se con la solista le note diminuiscono di oltre il 10%, o i salti d'ottava aumentano, su più di metà delle canzoni → `MELODIA_DA_SOLISTA = False` (con test aggiornati).
- [ ] **Step 2:** `python -m leggio elabora pc/prove/canzoni/mr_saxobeat.mp3 --out <scratchpad> --togli-sax`.
  - Annotare il tempo per passo e il residuo in dB delle somme: `voce_solista + cori` contro `voce`, `sax + base_senza_sax` contro `base`. Atteso sotto −60 dB.
  - Mettere i 4 mp3 delle tracce nella cartella dell'utente sul Drive per l'ascolto: `Leggio - prova mixer Mr Saxobeat`, id `19Oi1LUQn7eInEGlYks3Sbf5R2vF0C7_7`, sottocartella `motore`. Lo fa il controller.
- [ ] **Step 3:** annotare i risultati nel confronto (numeri, nessun testo di canzone) e commit `prove: mixer (cori, sax) e melodia dalla voce solista`.
