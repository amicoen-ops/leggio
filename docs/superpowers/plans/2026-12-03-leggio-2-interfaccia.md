# Interfaccia per suonare (piano 2) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Il programma sul PC diventa un server: dal tablet si caricano le canzoni, si segue l'elaborazione e si suona. La vista Suona mostra il testo che scorre con gli accordi; ha il selettore dello strumento, i diagrammi dell'ukulele, il mixer delle tracce, la velocità, il loop A–B e il conteggio d'attacco.

**Architecture:**
- **Backend** FastAPI in `pc/leggio/server/`: libreria su disco, una coda con un solo lavoro alla volta, API JSON, file audio serviti con richieste Range.
- **Frontend** in JavaScript senza compilazione, come HORIZON: cartella `www/` alla radice del repository, moduli ES, servita dallo stesso server su `/`.
- **Trasposizione** fatta in Python (`armonia`, `spartito`): il frontend chiede la "vista" già trasposta per lo strumento. Il piano 3 metterà le viste precalcolate nei pacchetti `.leggio`.
- **Audio** con Web Audio: un `AudioContext` per tutte le tracce, che partono insieme sullo stesso istante. La velocità con intonazione invariata passa da un AudioWorklet SoundTouch messo dopo il mixer.

**Tech Stack:** Python 3.11, FastAPI, uvicorn, python-multipart, qrcode; JavaScript ES2022 nel browser; test JS con `node --test` (Node 22); prova completa con Playwright e Chromium (già installati: `require('playwright')`).

**Spec:**
- `docs/superpowers/specs/2026-12-03-leggio-design.md`: §2, §4, §5, §7.1, §7.3 (vista Suona), §7.6 (stile).
- `docs/superpowers/specs/2026-12-03-leggio-mixer-design.md`: §7.2 (mixer).

**Fuori da questo piano:**
- Piano 2b: spartito con cursore (OpenSheetMusicDisplay), modalità Modifica, PDF.
- Piano 3: pacchetti `.leggio`, app Android, GitHub Pages, installatore.

## Global Constraints

- Interfaccia in italiano, frasi semplici. Tema scuro di HORIZON: sfondo `#14171c` e `#1c2027`, testo `#e8edf3`, accento giallo `#ffd21e`, ciano `#33e1ff`, verde `#19c37d`. Caratteri `"Oxanium"` per i titoli e `"Rajdhani"` per il testo, con ripiego `system-ui`. Gli accordi sono in giallo accento.
- Tablet sul leggio: tasti grandi (almeno 56 px), si suona una canzone intera senza toccare lo schermo, lo schermo non si spegne.
- Solo rete di casa, HTTP in chiaro, nessun account. Il server ascolta su `0.0.0.0:8000` (porta cambiabile) e stampa l'indirizzo LAN e un QR code nel terminale.
- Libreria in `~/Documents/Leggio/canzoni/` (Windows: `%USERPROFILE%\Documents\Leggio\canzoni`). Variabile d'ambiente `LEGGIO_CANZONI` per cambiarla; i test la usano sempre con `tmp_path`.
- `song.json` resta in Concert. Strumenti: `concert`, `sib`, `mib`, `ukulele`, come `armonia.STRUMENTI`.
- Mixer: tracce da `song.tracce`. Se la lista è vuota (canzone vecchia): `base` 1.0 e `voce` 0.0. I volumi scelti si salvano per canzone in `mixer.json` nella sua cartella.
- Velocità 50–100% a passi di 5, intonazione invariata. Salti ±5 s. Loop A–B.
- Repository pubblico: niente audio, testi di canzoni o risultati nel repository. Fixture con testi inventati e audio sintetico generato nei test.
- Nessuna risorsa da internet nella pagina, perché il tablet può non avere rete fuori casa. Le librerie JS di terzi vanno messe in `www/vendor/` con la licenza, citate in `THIRD_PARTY.md`.
- Test Python da `pc/`: `.venv/bin/python -m pytest -q -m "not modelli"`. Test JS dalla radice: `node --test "www/test/*.test.js"`.

## Review Focus

- File caricato non audio, o troppo corto: il lavoro va in stato `errore` con il messaggio italiano di `ErroreLeggio`, la cartella parziale viene tolta e la coda continua con il lavoro successivo (test in Task 2).
- Server riavviato mentre una canzone è in elaborazione: alla ripartenza quella canzone non resta "in corso" per sempre, ma risulta `errore` con "Elaborazione interrotta, ricaricala" (test in Task 2).
- Canzone vecchia senza `tracce` e senza `mixer.json`: la vista Suona funziona con base e voce (test in Task 3 e Task 6).
- Riga strumentale (`strumentale` non vuota) e parola senza accordo: il layout non va a capo male e non mostra "N" (test in Task 7).
- Salto o loop mentre si suona a velocità 70%: testo e audio restano allineati, perché il tempo della canzone viene da un solo orologio (test in Task 6).

---

### Task 1: Server, libreria e file

**Files:**
- Create: `pc/leggio/server/__init__.py`, `pc/leggio/server/app.py`, `pc/leggio/server/libreria.py`
- Modify: `pc/leggio/__main__.py` (sottocomando `server`), `pc/pyproject.toml` (dipendenze `fastapi`, `uvicorn[standard]`, `python-multipart`, `qrcode`)
- Test: `pc/tests/test_server_libreria.py`

**Interfaces:**
- Produces:
  - `libreria.cartella_canzoni() -> Path`: legge `LEGGIO_CANZONI`, altrimenti `Path.home()/"Documents"/"Leggio"/"canzoni"`, e crea la cartella.
  - `libreria.elenco() -> list[dict]`: una voce per canzone pronta (`song.json` presente), ordinate per titolo. Campi: `id`, `titolo`, `artista`, `durata`, `tonalita`, `fonte_testo`, `tracce` (solo gli `id`).
  - `libreria.carica(id) -> Song`. Solleva `KeyError` se manca; `id` valido solo con `[a-z0-9-]+`, altrimenti `ValueError`, per evitare percorsi fuori dalla libreria.
  - `libreria.elimina(id) -> None`.
  - `app.crea_app(cartella: Path | None = None) -> FastAPI`.
  - Rotte:

    | Rotta | Comportamento |
    |---|---|
    | `GET /api/canzoni` | `elenco()` |
    | `GET /api/canzoni/{id}` | `song.to_dict()`, più `mixer` (contenuto di `mixer.json` o `{}`) |
    | `DELETE /api/canzoni/{id}` | cancella la canzone, risponde 204 |
    | `GET /api/canzoni/{id}/file/{nome}` | `FileResponse`, che gestisce i Range; `nome` solo fra i file della canzone, altrimenti 404 |
    | `GET /` | `www/index.html` (StaticFiles su `www/`) |

    Un `id` sconosciuto dà 404 con `{"errore": "Canzone non trovata"}`.
  - CLI: `python -m leggio server [--porta 8000]`. Stampa `Apri sul tablet: http://<ip-lan>:<porta>` e il QR code ASCII (`qrcode`, `print_ascii`). L'IP LAN si trova con un socket UDP verso 192.0.2.1 senza inviare nulla; ripiego `127.0.0.1`.

- [ ] **Step 1: test che falliscono** (`TestClient`, libreria in `tmp_path` con una canzone finta: `song.json` costruito con `modello` e testi inventati, più un `base.mp3` di pochi byte)
  - `test_elenco_e_dettaglio`
  - `test_file_con_range`: header `Range: bytes=0-9` → 206 con 10 byte.
  - `test_nome_file_fuori_cartella_404`: `../song.json` e `%2e%2e/x` → 404.
  - `test_id_non_valido_404`
  - `test_elimina`
  - `test_indice_servito`
  - `test_ip_lan_ripiego`: con il socket che fallisce → `127.0.0.1`.
- [ ] **Step 2:** FAIL.
- [ ] **Step 3:** implementare. Il percorso di `www/` si calcola da `Path(__file__)`. Creare un `www/index.html` minimo ("Leggio"), che il Task 5 sostituisce.
- [ ] **Step 4:** PASS + suite completa.
- [ ] **Step 5:** commit `server: libreria, file e comando server`.

### Task 2: Caricamento e coda di elaborazione

**Files:**
- Create: `pc/leggio/server/coda.py`
- Modify: `pc/leggio/server/app.py`
- Test: `pc/tests/test_server_coda.py`

**Interfaces:**
- Consumes: `pipeline.elabora(sorgente, cartella, opzioni, progresso)`, `pipeline.Opzioni`, `audio.ErroreLeggio`.
- Produces:
  - `coda.Coda(cartella: Path, elabora=pipeline.elabora)`: un thread lavoratore e una `queue.Queue`.
  - `coda.Lavoro` (dataclass): `id`, `titolo`, `stato` (`"in_coda"`, `"in_corso"`, `"pronta"`, `"errore"`), `passo: str`, `avanzamento: float`, `messaggio: str`.
  - `Coda.aggiungi(file_caricato: Path, nome_originale: str, opzioni: Opzioni) -> Lavoro`. L'`id` è lo slug del nome file (minuscole, `[a-z0-9-]`, massimo 40 caratteri) più `-` e 6 cifre esadecimali casuali.
  - `Coda.lavori() -> list[Lavoro]`: i lavori di questa sessione più quelli `errore` letti da disco.
  - Ogni lavoro scrive `canzoni/<id>/lavoro.json`. All'avvio, un `lavoro.json` `in_corso` o `in_coda` senza `song.json` diventa `errore` con "Elaborazione interrotta, ricaricala".
  - In caso di errore la cartella resta con solo `lavoro.json`, così l'errore si vede nella libreria.
  - Messaggi: `ErroreLeggio` → il suo testo; qualunque altra eccezione → "Errore imprevisto: <testo>".
  - Rotte:

    | Rotta | Comportamento |
    |---|---|
    | `POST /api/canzoni` | multipart con `file`, e facoltativi `togli_sax`, `veloce`, `testo`, `senza_internet`. Risposta 202 con il `Lavoro` |
    | `GET /api/lavori` | elenco dei lavori |
    | `DELETE /api/lavori/{id}` | solo per i lavori `errore`: toglie la cartella |

    Limite di caricamento 200 MB → 413 "File troppo grande".

- [ ] **Step 1: test che falliscono** (con un `elabora` finto che scrive un `song.json` minimo e chiama `progresso`)
  - `test_caricamento_e_pronta`
  - `test_opzioni_passate`: con `togli_sax`, `veloce` e `testo` arriva `Opzioni(qualita="veloce", togli_sax=True, testo_incollato=..., testo_online=...)`.
  - `test_uno_alla_volta`: due caricamenti; il secondo resta `in_coda` finché il primo non finisce. Sincronizzare con un `threading.Event`.
  - `test_errore_leggio_e_coda_continua`
  - `test_errore_imprevisto`
  - `test_riavvio_marca_interrotto`
  - `test_file_troppo_grande_413`
  - `test_slug_id`: per `"Mr. Saxobeat (Radio Edit).mp3"` l'id corrisponde a `^mr-saxobeat-radio-edit-[0-9a-f]{6}$`.
- [ ] **Step 2:** FAIL. **Step 3:** implementare. **Step 4:** PASS + suite completa.
- [ ] **Step 5:** commit `server: caricamento e coda di elaborazione`.

### Task 3: Vista per strumento, ukulele e mixer salvato

**Files:**
- Create: `pc/leggio/vista.py`, `pc/leggio/ukulele.py`
- Modify: `pc/leggio/server/app.py`
- Test: `pc/tests/test_vista.py`, `pc/tests/test_ukulele.py`

**Interfaces:**
- Consumes: `armonia.STRUMENTI`, `armonia.trasporta`, `armonia.tonalita_scritta`, `armonia.in_doremi`, `spartito.musicxml(song, strumento, griglia=None)`.
- Produces:
  - `ukulele.diagramma(simbolo: str) -> list[int] | None`: tasti per le corde G C E A; `0` vuota, `-1` muta. Con `"N"` o un simbolo non riconosciuto → `None`. Forme note di riferimento, da tenere come tabella:

    | Accordo | Tasti | Accordo | Tasti | Accordo | Tasti |
    |---|---|---|---|---|---|
    | C | `[0,0,0,3]` | G7 | `[0,2,1,2]` | A7 | `[0,1,0,0]` |
    | G | `[0,2,3,2]` | C7 | `[0,0,0,1]` | Cmaj7 | `[0,0,0,2]` |
    | Am | `[2,0,0,0]` | D7 | `[2,2,2,3]` | Dm | `[2,2,1,0]` |
    | F | `[2,0,1,0]` | E7 | `[1,2,0,2]` | Em | `[0,4,3,2]` |
    | D | `[2,2,2,0]` | Bb | `[3,2,1,1]` | E | `[4,4,4,2]` |
    | A | `[2,1,0,0]` | Bm | `[4,2,2,2]` | | |

    Le altre forme si ottengono spostando una forma mobile (per esempio Bb, Bm, una forma di 7) o con una ricerca entro il 5° tasto che copra tutte le note dell'accordo con la fondamentale presente. Il costruttore sceglie il metodo; il test verifica le note per tutti i 108 accordi (12 radici × 9 qualità del vocabolario).
  - `vista.vista(song: Song, strumento: str, doremi: bool = False) -> dict`. Restituisce:
    - `strumento`;
    - `tonalita` (scritta);
    - `righe`: per ogni riga, `parole: [{testo, inizio, fine, accordo|None}]` e `strumentale: [simboli]`, trasposti, con "N" tolto;
    - `accordi`: `[{inizio, fine, simbolo}]` trasposti, senza "N";
    - `ukulele`: `{simbolo: diagramma}`, solo con `strumento == "ukulele"`.
  - Rotte:

    | Rotta | Comportamento |
    |---|---|
    | `GET /api/canzoni/{id}/vista?strumento=mib&doremi=0` | `vista(...)` |
    | `GET /api/canzoni/{id}/spartito?strumento=sib` | MusicXML (`application/vnd.recordare.musicxml+xml`), per il piano 2b |
    | `PUT /api/canzoni/{id}/mixer` | corpo `{id_traccia: volume 0..1}`; id sconosciuti o volumi fuori intervallo → 422; salvato in `mixer.json` |

- [ ] **Step 1: test che falliscono**
  - `test_forme_note`: la tabella sopra.
  - `test_tutti_gli_accordi_suonano_le_note_giuste`: per ogni radice e qualità, le classi di altezza delle 4 corde (G4 C4 E4 A4 più i tasti) sono dentro l'accordo; la fondamentale è presente; i tasti sono ≤ 7.
  - `test_vista_mib_trasposta`: in una canzone in F con accordo `F` → per `mib` `D` e tonalità `D`.
  - `test_vista_senza_N`
  - `test_vista_doremi`: `Am` → `Lam`.
  - `test_vista_ukulele_diagrammi`
  - `test_vista_canzone_senza_tracce`
  - `test_mixer_salvato_e_letto`
  - `test_mixer_volume_fuori_intervallo_422`
  - `test_spartito_xml`
- [ ] **Step 2:** FAIL. **Step 3:** implementare. **Step 4:** PASS + suite completa.
- [ ] **Step 5:** commit `server: vista per strumento, diagrammi ukulele, mixer salvato`.

### Task 4: Strumenti JS puri (tempo, righe, loop)

**Files:**
- Create: `www/js/tempo.js`, `www/test/tempo.test.js`, `www/package.json` (`{"type":"module"}`, per `node --test`)

**Interfaces:**
- Produces (funzioni pure, esportate):
  - `indiceRiga(righe, t) -> number`: ricerca binaria. Riga corrente = l'ultima con `inizio` della prima parola ≤ `t`; −1 prima della prima. Le righe strumentali hanno `inizio` e `fine` presi dagli accordi della vista: il Task 3 aggiunge `inizio` e `fine` a ogni riga.
  - `indiceParola(riga, t) -> number`: l'ultima parola con `inizio ≤ t`.
  - `limitaLoop(t, a, b) -> number`: se `a < b` e `t ≥ b`, torna a `a + (t - b) % (b - a)`.
  - `passoVelocita(v, delta) -> number`: limitato a 0.5..1.0 a passi di 0.05, senza errori di virgola (arrotondare a 2 decimali).
  - `prossimoDownbeat(downbeats, t) -> number`.
  - `battiteConteggio(ritmo, t) -> number[]`: tempi dei 4 click (o tanti quanto `metro`) prima del downbeat da cui si parte.
- **Nota per il Task 3:** `vista.righe[i]` deve avere `inizio` e `fine` (secondi). Se il Task 3 è già chiuso, il primo passo di questo task lo aggiunge con un test in `test_vista.py`.

- [ ] **Step 1:** test `node --test` per ogni funzione, con casi limite: lista vuota, `t` prima dell'inizio, `t` esattamente sul confine, loop con `a == b`.
- [ ] **Step 2:** FAIL. **Step 3:** implementare. **Step 4:** PASS.
- [ ] **Step 5:** commit `interfaccia: funzioni del tempo (righe, loop, velocità, conteggio)`.

### Task 5: Libreria e caricamento (pagina)

**Files:**
- Create: `www/index.html`, `www/css/leggio.css`, `www/js/api.js`, `www/js/libreria.js`, `www/manifest.webmanifest`
- Test: `www/test/api.test.js` (`fetch` finto)

**Interfaces:**
- Consumes: le rotte dei Task 1–3.
- Produces:
  - `api.js` con `elencoCanzoni()`, `canzone(id)`, `vista(id, strumento, doremi)`, `carica(file, opzioni, suAvanzamento)` (XHR per l'avanzamento dell'upload), `lavori()`, `elimina(id)`, `salvaMixer(id, volumi)`, `urlFile(id, nome)`.
  - Pagina unica a viste, cambiate dall'hash `#/` (libreria) e `#/suona/<id>`.
  - Libreria:
    - elenco grande di titolo, artista e durata in `m:ss`;
    - pulsante **Carica canzone**: file e casella "Togli il sax"; sotto "Altre opzioni" le caselle "Veloce (qualità più bassa)" e "Senza internet (testo dalla voce)" e un'area "Incolla il testo (facoltativo)";
    - sezione **In elaborazione** con barra, nome del passo e percentuale, aggiornata ogni 2 s finché c'è un lavoro attivo;
    - lavori in errore con il messaggio e il tasto "Togli";
    - eliminazione di una canzone con conferma "Eliminare <titolo>?".
- [ ] **Step 1:** test di `api.js`: URL, metodi, corpo multipart con i nomi dei campi del Task 2, gestione degli errori HTTP → `Error` con il messaggio `errore` del server.
- [ ] **Step 2:** FAIL. **Step 3:** implementare pagina e stile (Global Constraints). **Step 4:** PASS.
- [ ] **Step 5:** commit `interfaccia: libreria e caricamento`.

### Task 6: Lettore multitraccia

**Files:**
- Create: `www/js/lettore.js`, `www/vendor/soundtouch/` (AudioWorklet SoundTouch, licenza LGPL-2.1, con il file di licenza), `www/test/lettore.test.js`
- Modify: `THIRD_PARTY.md`

**Interfaces:**
- Consumes: `api.urlFile`, `tempo.limitaLoop`, `tempo.passoVelocita`.
- Produces `class Lettore`:
  - `constructor(ctx = new AudioContext())`
  - `async carica(tracce: [{id, url, volume}])`: scarica e decodifica tutte le tracce prima di poter suonare.
  - `play()`, `pausa()`, `vaiA(t)`, `salta(delta)`
  - `volume(id, v)`, `muto(id, bool)`
  - `velocita(v)`, `loop(a, b)`, `togliLoop()`
  - `get tempo` (secondi della canzone), `get inRiproduzione`, `get durata`
  - `suFine(cb)`
- Regole:
  - Tutte le `AudioBufferSourceNode` partono con lo stesso `when` e lo stesso offset. Il tempo della canzone si calcola da `ctx.currentTime` e dalla velocità, mai da un elemento `<audio>`.
  - Ogni cambio di posizione, velocità o loop ricrea le sorgenti dallo stesso istante.
  - Velocità < 1: `playbackRate = v` su tutte le sorgenti, poi il worklet SoundTouch con pitch = 1/v dopo il mixer, così l'intonazione resta originale. Il costruttore può scegliere un'altra realizzazione equivalente con le stesse garanzie.
  - Tracce da `song.tracce`; se vuote, `base` 1.0 e `voce` 0.0. Volumi iniziali da `mixer.json` se presente, altrimenti dalle tracce.
- [ ] **Step 1: test che falliscono** (`AudioContext` finto che registra `start(when, offset)` e `currentTime` controllabile)
  - `test_sorgenti_partono_insieme`
  - `test_tempo_con_velocita`: a 0.7, dopo 10 s reali il tempo è 7 s.
  - `test_salto_in_loop_a_velocita_ridotta`: loop 10–20 a 0.7; si riparte da 10 e tutte le sorgenti ripartono insieme.
  - `test_volume_e_muto`
  - `test_canzone_senza_tracce`
- [ ] **Step 2:** FAIL. **Step 3:** implementare. **Step 4:** PASS.
- [ ] **Step 5:** commit `interfaccia: lettore multitraccia sincronizzato con velocità e loop`.

### Task 7: Vista Suona

**Files:**
- Create: `www/js/suona.js`, `www/js/ukulele-svg.js`, `www/js/schermo.js` (schermo acceso), `www/media/acceso.mp4` (video nero muto di 1 s generato con ffmpeg, pochi KB), `www/test/suona.test.js`
- Modify: `www/index.html`, `www/css/leggio.css`

**Interfaces:**
- Consumes: `api.vista`, `api.canzone`, `api.salvaMixer`, `Lettore`, `tempo.*`.
- Produces: la vista `#/suona/<id>`.
  - **Barra in alto:** titolo; selettore **Concert / Si♭ / Mi♭ / Ukulele** (ricarica la vista, l'audio non si ferma); interruttore **Do-Re-Mi**; tasto **Mixer**.
  - **Testo:** righe grandi. La riga corrente è centrata ed evidenziata, la parola corrente sottolineata. Gli accordi sono in giallo sopra la parola: ogni parola è un blocco con l'accordo sopra, così l'accordo resta allineato quando la riga va a capo. Le righe strumentali sono mostrate come `| C | G | Am | F |`. Scorrimento automatico morbido.
  - **Ukulele:** diagrammi SVG dell'accordo corrente e del successivo, in un riquadro laterale (orizzontale) o in basso (verticale).
  - **Mixer:** pannello con un cursore verticale grande per traccia, il nome, il tasto muto e la percentuale. Ogni cambio si applica subito; il salvataggio con `salvaMixer` avviene dopo 1 s senza cambi.
  - **Comandi in basso:**
    - ▶︎/⏸
    - −5 s / +5 s
    - velocità − e + con il valore in %
    - loop: tasto A, tasto B, tasto ✕
    - conteggio d'attacco, acceso o spento (ricordato in `localStorage`): prima di partire suona i click di `battiteConteggio` con un oscillatore breve
    - posizione `m:ss / m:ss` e barra di avanzamento toccabile
  - **Schermo acceso:** Wake Lock se disponibile (HTTPS o app); altrimenti il video muto in loop in un `<video playsinline muted loop>` avviato al primo ▶︎.
- [ ] **Step 1: test che falliscono** (funzioni pure estratte in `suona.js`)
  - `htmlRiga(riga)`: un blocco per parola, accordo sopra; nessuna "N"; la riga strumentale diventa `| C | G |`.
  - `accordoCorrenteESuccessivo(accordi, t)`.
  - `testoTempo(s)`: `65.4` → `"1:05"`.
- [ ] **Step 2:** FAIL. **Step 3:** implementare. **Step 4:** PASS.
- [ ] **Step 5:** commit `interfaccia: vista Suona (testo e accordi, strumento, ukulele, mixer, comandi)`.

### Task 8: Prova completa nel browser e documentazione

**Files:**
- Create: `pc/tests/test_e2e_interfaccia.py` (marcato `e2e`, escluso dalla suite veloce), `docs/funzioni/interfaccia.md`
- Modify: `pc/pyproject.toml` (marcatore `e2e`), `docs/funzioni/motore.md` (link)

- [ ] **Step 1:** test e2e con Playwright Python o un `node` script richiamato da pytest, a scelta del costruttore.
  - Il test crea in `tmp_path` una canzone sintetica: due tracce WAV/MP3 di 20 s generate con numpy, cioè un click ogni 0,5 s e un tono; `song.json` con 4 righe inventate e accordi C, G, Am, F.
  - Avvia `crea_app` con uvicorn in un thread su una porta libera e apre Chromium a 1180×820 (tablet orizzontale).
  - Verifica che:
    - la libreria mostri la canzone;
    - aprendola si vedano 4 righe e gli accordi in giallo;
    - dopo ▶︎ e 3 s la riga corrente sia cambiata almeno una volta;
    - Mi♭ cambi gli accordi (C → A);
    - il mixer abbia 2 cursori;
    - −5 s / +5 s cambino la posizione.
  - Salva gli screenshot `libreria.png` e `suona.png` (deviceScaleFactor 2) nello scratchpad, non nel repository.
- [ ] **Step 2:** eseguire: `.venv/bin/python -m pytest -q -m e2e` → PASS.
- [ ] **Step 3:** scrivere `docs/funzioni/interfaccia.md` come in HORIZON (cosa fa, cosa non fa, come provarlo, parte tecnica): avvio del server, indirizzo e QR, uso dal tablet, limiti (schermo acceso su HTTP con il video, niente spartito fino al piano 2b).
- [ ] **Step 4:** prova vera: `python -m leggio server` con una canzone già elaborata copiata in una libreria temporanea dello scratchpad (per esempio Call Me dalla prova del motore). Screenshot della vista Suona per l'utente, consegnati dal controller.
- [ ] **Step 5:** commit `interfaccia: prova completa nel browser e documentazione`.
