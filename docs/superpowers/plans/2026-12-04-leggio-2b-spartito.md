# Spartito da suonare (piano 2b) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Nella vista Suona c'è lo spartito della melodia in chiave di violino, trasportato per lo strumento scelto (Concert, Si♭, Mi♭), con un cursore che segue la musica e lo scorrimento automatico. Si sceglie fra Testo, Spartito ed Entrambi.

**Architecture:**
- **Spartito.** Il server dà già il MusicXML trasportato (`GET /api/canzoni/{id}/spartito?strumento=`). Si aggiunge una rotta con i tempi di inizio di ogni battuta, in secondi e nello stesso ordine delle misure del MusicXML.
- **Disegno e cursore.** Il browser disegna lo spartito con OpenSheetMusicDisplay, messo in `www/vendor/` (licenza BSD-3). Il cursore si muove dal tempo del `Lettore`, cioè dallo stesso orologio dell'audio: secondi → battuta e frazione di battuta → posizione nella battuta.

**Tech Stack:** Python 3.11 (music21, già usato), OpenSheetMusicDisplay (JavaScript, BSD-3), moduli ES senza compilazione, `node --test`, Playwright Python per la prova completa.

**Spec:** `docs/superpowers/specs/2026-12-03-leggio-design.md`
- §2 (selettore strumento: Ukulele → spartito Concert);
- §5 punti 8–9 (melodia quantizzata, trasporto al momento della visualizzazione);
- §7.3: modalità **Testo+accordi ⇄ Spartito ⇄ Entrambi** (spartito sopra, testo sotto); spartito disegnato con OpenSheetMusicDisplay, con **cursore che segue la musica** e scorrimento per sistema.

**Fuori da questo piano:**
- modalità Modifica e PDF (piano 2c);
- «voce guida» (è il mixer: voce solista).

## Global Constraints

- **Spartito.** Si♭ = +2 semitoni, Mi♭ = +9, più l'ottava scelta da `spartito.ottava_per_sax`. La fonte è già il MusicXML del server: il browser non traspone niente.
- **Ukulele.** In modalità Ukulele lo spartito mostrato è quello Concert.
- **Tempo.** Il cursore e lo scorrimento si calcolano dal tempo del `Lettore`, che è lo stesso del testo: nessun secondo orologio.
- **Tablet sul leggio.** Pentagramma leggibile a un metro (zoom predefinito grande, regolabile con − e +). Lo scorrimento è automatico, in modo che il sistema corrente stia nella parte alta dello schermo. Nessun lavoro pesante a ogni fotogramma: il cursore si sposta solo quando cambia la posizione di nota.
- **Interfaccia in italiano.** Mantenere lo stile HORIZON (vedi `www/css/leggio.css`). Lo spartito si disegna chiaro su fondo scuro: note e righe in `#e8edf3`, accordi in giallo accento `#ffd21e`, cursore ciano `#33e1ff` semitrasparente.
- **Nessuna risorsa da internet nella pagina.** OpenSheetMusicDisplay va in `www/vendor/opensheetmusicdisplay/` con la LICENSE e una riga in `THIRD_PARTY.md`.
- **Repository pubblico.** Solo testi inventati e audio sintetico nelle prove.
- **Comandi di prova.**
  - Python veloce, da `pc/`: `.venv/bin/python -m pytest -q -m "not modelli"`.
  - Prova completa: `-m e2e`.
  - JS, dalla radice: `node --test "www/test/*.test.js"`.

## Review Focus

- **Levare (anacrusi).** La misura 0 del MusicXML deve avere il suo tempo di inizio, e il cursore non deve sfasare di una battuta (test nel Task 1 e nel Task 2).
- **Strumento cambiato mentre suona.** Lo spartito si ridisegna, il cursore torna subito alla posizione giusta e l'audio non si ferma (Task 3).
- **Salto, loop A–B e velocità 70%.** Il cursore segue il tempo, senza restare indietro né andare avanti (Task 2 e Task 3).
- **Canzone senza note (melodia vuota).** Al posto dello spartito compare un messaggio italiano, senza errori (Task 1 e Task 3).
- **Schermo del telefono (390×844).** Lo spartito è leggibile con lo zoom e scorre senza coprire i comandi (Task 3).

---

### Task 1: Tempi delle battute dal server

**Files:**
- Modify: `pc/leggio/spartito.py`, `pc/leggio/server/app.py`
- Test: `pc/tests/test_spartito.py`, `pc/tests/test_server_vista.py` (o il file dei test della vista, se si chiama diversamente)

**Interfaces:**
- Produces: `spartito.tempi_battute(song: Song, griglia: int | None = None) -> list[dict]`. Restituisce una voce per misura, nello stesso ordine e con lo stesso numero delle misure di `musicxml(song, ...)`. Ogni voce è `{"numero": int, "inizio": float, "fine": float, "quarti": float}`:
  - `numero` è il numero della misura nel MusicXML (0 per il levare);
  - `inizio` e `fine` sono i secondi della canzone, ricavati da `song.ritmo` come fa la quantizzazione;
  - `quarti` è la durata della misura in semiminime: 4 in 4/4, 3 in 6/8, quella reale del levare.
- Rotta: `GET /api/canzoni/{id}/spartito/battute`. Risponde `{"battute": [...], "metro": int}`. La lista è vuota se la canzone non ha note.
- `musicxml` e `tempi_battute` devono usare la stessa scomposizione in misure, per esempio una funzione interna comune. Il costruttore sceglie come.

- [ ] **Step 1: test che falliscono**
  - `test_tempi_battute_come_le_misure`: con una canzone sintetica di 8 battute in 4/4 a 120 BPM, il numero di voci è uguale al numero di `<measure` nel MusicXML. I `numero` coincidono, `inizio` cresce sempre e `fine[i] == inizio[i+1]`.
  - `test_tempi_battute_levare`: con una nota prima del primo tempo forte, la prima voce ha `numero == 0`, `fine` uguale al primo downbeat e `quarti` uguale alla durata del levare.
  - `test_tempi_battute_6_8`: `quarti == 3`.
  - `test_rotta_battute` e `test_rotta_battute_canzone_senza_note`: con nessuna nota, `battute` è vuota e la risposta ha stato 200.
- [ ] **Step 2:** verificare che i test falliscano (FAIL).
- [ ] **Step 3:** implementare.
- [ ] **Step 4:** verificare che i test passino (PASS), poi la suite completa.
- [ ] **Step 5:** commit `spartito: tempi delle battute per il cursore`.

### Task 2: Spartito nel browser con cursore

**Files:**
- Create: `www/vendor/opensheetmusicdisplay/` (file `.min.js` più LICENSE, da `npm pack opensheetmusicdisplay`), `www/js/spartito.js`, `www/test/spartito.test.js`
- Modify: `www/js/api.js` (`spartito(id, strumento)` restituisce il testo XML; `battute(id)`), `THIRD_PARTY.md`

**Interfaces:**
- Consumes: le rotte del Task 1; `GET /api/canzoni/{id}/spartito?strumento=` (MusicXML).
- Produces:
  - `posizioneBattuta(battute, t) -> {indice, frazione}`: funzione pura con ricerca binaria. `indice` è la misura con `inizio ≤ t < fine`, mentre `frazione` (da 0 a 1) è la parte trascorsa della misura. Prima della prima misura dà `{indice: 0, frazione: 0}`, dopo l'ultima dà l'ultima misura con frazione 1.
  - `class Spartito`:
    - `constructor(contenitore)`;
    - `async carica(xml, battute)`;
    - `aggiorna(t)`: muove il cursore OSMD alla nota della misura `indice` il cui tempo (in quarti dall'inizio misura) è l'ultimo `≤ frazione × quarti`. Lo fa solo se la posizione cambia, poi scorre il sistema corrente nella parte alta;
    - `zoom(fattore)` e `chiudi()`.
  - Implementazione: lo spartito OSMD si disegna con `drawTitle: false`, `followCursor` disattivato (lo scorrimento è nostro) e colori chiari (vedi Global Constraints). Per andare a una misura si azzera il cursore e lo si fa avanzare fino alla misura; durante la riproduzione, se la nuova posizione è più avanti di quella corrente, lo si fa solo avanzare, per non ripartire ogni volta dall'inizio.
- [ ] **Step 1: test che falliscono**
  - Test `node --test` di `posizioneBattuta`:
    - lista vuota;
    - tempo prima dell'inizio;
    - tempo esattamente sul confine fra due misure;
    - levare (misura 0);
    - tempo dopo la fine.
  - Test della scelta della nota dentro la misura (funzione pura `indiceNotaInBattuta(tempiNote, frazione, quarti)`):
    - tempi delle note `[0, 1, 2, 3]` in quarti con frazione 0.6 su 4 quarti → indice 2;
    - frazione 0 → 0.
- [ ] **Step 2:** verificare che i test falliscano (FAIL).
- [ ] **Step 3:** implementare e mettere OSMD in `www/vendor/`. Verificare a mano nel browser, con una pagina di prova nello scratchpad (fuori dal repository), che il MusicXML del server si disegni in modo leggibile.
- [ ] **Step 4:** verificare che i test passino (PASS).
- [ ] **Step 5:** commit `interfaccia: spartito con cursore (OpenSheetMusicDisplay)`.

### Task 3: Modalità Testo / Spartito / Entrambi nella vista Suona

**Files:**
- Modify: `www/js/suona.js`, `www/css/leggio.css`, `www/index.html` se serve, `pc/tests/test_e2e_interfaccia.py`, `docs/funzioni/interfaccia.md`
- Test: `www/test/suona.test.js`

**Interfaces:**
- Consumes: `Spartito`, `api.spartito`, `api.battute`, il `Lettore` esistente.
- Produces:
  - **Barra in alto:** nuovo selettore **Testo / Spartito / Entrambi**, ricordato in `localStorage`. Al primo avvio vale «Testo».
  - **Spartito:** lo spartito occupa la zona del testo.
  - **Entrambi:** lo spartito sta sopra (circa 60%) e il testo sotto (circa 40%) sul tablet in orizzontale e in verticale. Sul telefono in verticale, uno sopra l'altro con lo spartito più piccolo. Sul telefono in orizzontale «Entrambi» si comporta come «Spartito», e lo si dice con una piccola nota.
  - **Cambio di strumento:** il MusicXML si ricarica per lo strumento (per Ukulele quello Concert) senza fermare l'audio. Il cursore torna subito alla posizione corrente.
  - **Zoom:** tasti − e + per lo spartito, ricordati in `localStorage`.
  - **Melodia vuota** (`battute` vuote): al posto dello spartito compare la scritta «Spartito non disponibile per questa canzone».
  - **Aggiornamento:** `aggiorna(lettore.tempo)` nel ciclo `requestAnimationFrame` che già esiste.
  - **Uscita dalla vista:** `spartito.chiudi()`.
- [ ] **Step 1: test che falliscono** (funzioni pure in `suona.js`)
  - `modalitaEffettiva(modalita, larghezza, altezza)` → `"spartito"` per «entrambi» su schermi alti ≤ 500 px;
  - `strumentoSpartito("ukulele")` → `"concert"`; `strumentoSpartito("mib")` → `"mib"`.
- [ ] **Step 2:** verificare che i test falliscano (FAIL).
- [ ] **Step 3:** implementare.
- [ ] **Step 4:** verificare che i test passino (PASS). Estendere la prova e2e:
  - la canzone sintetica ha già le note: verificare che il MusicXML abbia note;
  - in modalità Spartito c'è un `svg` di OSMD con almeno una testa di nota;
  - passando a Mi♭ il cursore resta nella stessa misura;
  - dopo ▶︎ e circa 3 s il cursore è avanzato.
  - Screenshot nello scratchpad, mai nel repository: tablet Spartito, tablet Entrambi, telefono verticale Spartito.
- [ ] **Step 5:** aggiornare `docs/funzioni/interfaccia.md` (come si usa lo spartito, la trasposizione, i limiti) e fare il commit `interfaccia: spartito nella vista Suona (Testo, Spartito, Entrambi)`.
