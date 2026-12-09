# Modifica e stampa (piano 2c) Implementation Plan

**Goal:** dalla vista Suona si correggono a mano gli accordi e il testo, si cambia la griglia e l'ottava dello spartito, e si stampa (o si salva in PDF) lo spartito per lo strumento scelto e il canzoniere testo+accordi con i diagrammi dell'ukulele.

**Spec:** `docs/superpowers/specs/2026-12-03-leggio-design.md`
- §7.3 «Modalità Modifica»: tocca un accordo → scegli da una griglia (radice + tipo); trascina un accordo su un'altra parola; modifica il testo di una riga; ricalcola lo spartito con quantizzazione diversa (1/8 ⇄ 1/16) o con trasposizione d'ottava.
- §7.5: PDF dello spartito con testo e accordi (Concert/Si♭/Mi♭) e PDF canzoniere testo+accordi con diagrammi ukulele.

## Scelte (di Claude)

- **Una sola fonte per gli accordi.** `song.accordi` (accordi nel tempo) è la verità: ogni modifica cambia quella lista e poi le righe si ricompongono con `aggancio.componi_righe`, la stessa funzione del motore. Così testo, Ukulele e spartito restano sempre coerenti.
  - *Cambia accordo su una parola*: se la parola ha già un accordo si cambia il tratto che lo ha messo lì (quello con l'inizio più vicino alla parola, con lo stesso simbolo); se non ce l'ha, il tratto che suona in quel momento si divide all'inizio della parola.
  - *Togli accordo*: il tratto prende il simbolo del tratto prima (si fondono).
  - *Sposta accordo su un'altra parola della stessa riga*: l'inizio del tratto (e la fine di quello prima) va all'inizio della nuova parola; rifiutato se scavalca un altro cambio.
  - *Riga strumentale*: si cambia l'accordo della battuta (dal suo primo tempo al successivo).
  - L'utente sceglie sempre nella notazione dello strumento mostrato (per Mi♭ vede A dove suona C): il server riporta in Concert con `trasporta(-semitoni)`.
- **Testo di una riga.** Stesso numero di parole → restano i tempi; numero diverso → i tempi della riga si dividono in proporzione alle lettere. Riga vuota non ammessa. Anche `song.parole` si aggiorna.
- **Spartito.** `griglia` 8 ⇄ 16 in `song.griglia`. Ottava: nuovo campo `song.ottave` (strumento → −2…+2); senza valore resta la scelta automatica (`ottava_per_sax` per Si♭/Mi♭, 0 per Concert). L'ukulele usa l'ottava di Concert.
- **Sicurezza dei dati.** Alla prima modifica il server copia `song.json` in `song.originale.json`; ogni salvataggio è atomico (file temporaneo + `os.replace`); «Torna all'originale» rimette la copia. Dopo ogni modifica si riscrive anche `melodia.musicxml`.
- **Stampa/PDF senza programmi in più.** Una pagina di stampa nel browser (`#/stampa/{id}`) con il pulsante «Stampa / Salva PDF»: lo spartito si disegna con OpenSheetMusicDisplay già presente (con accordi e sillabe), il canzoniere usa i diagrammi SVG dell'ukulele già presenti. Dal PC (o dal tablet) si sceglie «Salva come PDF» nella finestra di stampa. Niente MuseScore/LilyPond da installare.
- **Guida iniziale.** Alla prima apertura della vista Suona parte un breve tour (strumento, Testo/Spartito, comandi, Modifica, Stampa); si rivede col tasto «?».

## API

- `POST /api/canzoni/{id}/modifica` con `{"op": ..., "strumento": ...}`:
  - `{"op":"accordo","riga":r,"parola":p,"simbolo":"Am"|null}`
  - `{"op":"sposta","riga":r,"da":p,"a":q}`
  - `{"op":"strumentale","riga":r,"indice":k,"simbolo":"G"}`
  - `{"op":"testo","riga":r,"testo":"nuove parole"}`
  - `{"op":"spartito","griglia":8|16,"ottava":-2…2|null}` (ottava per lo strumento indicato)
  - Risposta: `{"modificata": true}`; errori 422 con messaggio italiano.
- `POST /api/canzoni/{id}/ripristina` → rimette `song.originale.json` (404 se non c'è).
- `GET /api/canzoni/{id}` aggiunge `"modificata": bool` e `"ottave"`.

## Task

1. `pc/leggio/modifica.py` (funzioni pure su `Song`) + `pc/tests/test_modifica.py`.
2. Rotte nel server, salvataggio atomico, copia dell'originale, `melodia.musicxml` + `pc/tests/test_server_modifica.py`.
3. Ottava manuale in `spartito.musicxml` + test.
4. Interfaccia: tasto «Modifica» nella barra, griglia accordi (radice + tipo), sposta (tocca accordo → «Sposta» → tocca la parola), modifica riga, pannello spartito (1/8 ⇄ 1/16, ottava −/auto/+), «Torna all'originale». Funzioni pure testate con `node --test`.
5. Pagina di stampa (spartito / canzoniere) e tour iniziale.
6. Documentazione: `docs/funzioni/interfaccia.md`, backlog.

## Comandi di prova

- Python, da `pc/`: `.venv/bin/python -m pytest -q -m "not modelli"`.
- JS, dalla radice: `node --test "www/test/*.test.js"`.
