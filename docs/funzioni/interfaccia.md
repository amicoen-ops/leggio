# L'interfaccia per il tablet (Leggio, parte 2)

## Cosa fa

Un piccolo server sul PC mostra le canzoni elaborate dal motore in una pagina web da aprire sul tablet, appoggiato sul leggio:

- **Libreria**: l'elenco delle canzoni, con il tasto per aprirle o eliminarle. Da qui si carica anche un nuovo file audio: il PC lo elabora in coda e mostra l'avanzamento.
- **Suona**: il testo a righe grandi, con gli accordi in giallo sopra le parole. La riga corrente è evidenziata e si accende parola per parola, come nel karaoke (le parole già cantate chiare, quella di adesso in ciano, le prossime spente); il testo scorre da solo. Le righe solo strumentali si vedono come `| C | G | Am | F |`.
- **Testo / Spartito / Entrambi** (in alto, la scelta resta ricordata; la prima volta vale Testo):
  - **Testo**: solo il testo con gli accordi, come sopra.
  - **Spartito**: la melodia cantata in chiave di violino, con gli accordi in giallo sopra il pentagramma e le sillabe sotto le note, al posto del testo. Un cursore ciano segue la musica nota per nota e lo spartito scorre da solo, in modo che la riga che si sta suonando stia nella parte alta dello schermo. Segue anche i salti (±5 s, barra), il loop A–B e la velocità ridotta, perché usa lo stesso orologio del testo.
  - **Entrambi**: lo spartito sopra (circa 60% dell'altezza sul tablet, la metà sul telefono in verticale) e il testo sotto. Qui lo spartito non ha le sillabe, perché il testo c'è già sotto. Sul telefono in orizzontale non c'è posto per tutti e due: «Entrambi» mostra solo lo spartito (con le sillabe) e lo dice con una piccola nota gialla.
  - **Trasposizione**: lo spartito è scritto per lo strumento scelto. Concert = suoni reali; **Si♭** = due semitoni sopra (+2); **Mi♭** = nove semitoni sopra (+9). Per Si♭ e Mi♭ il server sceglie anche l'ottava che porta più note nell'estensione comoda del sax. Con **Ukulele** si vede lo spartito Concert. Cambiando strumento mentre si suona, lo spartito si ridisegna e il cursore torna subito al punto giusto; l'audio continua (su un tablet lento può avere un breve inciampo, vedi «Limiti noti»). Se lo spartito del nuovo strumento non arriva, quello vecchio sparisce e al suo posto compare «Spartito non caricato: …»; si riprova scegliendo di nuovo lo strumento.
  - **Zoom**: i tasti − e + sul bordo destro dello spartito, in una colonna tutta loro (non coprono mai la musica), lo rimpiccioliscono o lo ingrandiscono; lo zoom resta ricordato. All'inizio è grande sul tablet (leggibile a un metro) e più piccolo sul telefono.
  - Se la canzone non ha la melodia (nessuna nota), o ha un metro diverso da 3/4, 4/4 e 6/8, al posto dello spartito compare «Spartito non disponibile per questa canzone».
- **Strumento**: Concert, Si♭, Mi♭ o Ukulele. Cambiando strumento cambiano gli accordi (per il sax in Mi♭, C diventa A) e l'audio non si ferma. Con l'ukulele si vedono i diagrammi dell'accordo di adesso e del prossimo. **Do-Re-Mi** scrive gli accordi del testo con i nomi italiani; sopra lo spartito restano i nomi in lettere (C, Am).
- **Mixer**: un cursore per ogni traccia (base, base senza sax, sax, voce solista, cori, secondo la canzone), il tasto Muto e la percentuale. I volumi si salvano per canzone. Sul tablet il mixer si apre accanto al testo, che va a capo nello spazio che resta; sul telefono copre il testo e si chiude con ✕.
- **Tablet in verticale**: la barra in alto sta su due righe (indietro, titolo, Do-Re-Mi e Mixer; poi lo strumento, e Testo/Spartito/Entrambi sopra o sotto secondo il posto). Sul tablet la barra è compatta, in modo che il titolo resti leggibile anche a 1024 px di larghezza.
- **Telefono**: in verticale la barra in alto va su tre righe (titolo e Mixer; strumento e Do-Re-Mi; Testo/Spartito/Entrambi); in orizzontale si vedono solo tre righe (quella prima, quella di adesso in mezzo e quella dopo) con i diagrammi dell'ukulele accanto, e i comandi stanno su una riga.
- **Comandi grandi** in basso: ▶︎/⏸, −5 s e +5 s, velocità dal 50% al 100% a passi del 5% (l'intonazione resta quella originale), loop A–B, conteggio d'attacco. Dalla tastiera o da un pedale: spazio = suona/pausa, frecce = ±5 s.
- Lo schermo resta acceso mentre si suona.
- **Menu ⋯** (in alto a destra): **Modifica accordi e testo**, **Stampa / PDF** e **Guida**.
- **Guida con tour iniziale**: la prima volta che si apre la libreria e la prima volta che si apre una canzone, un fumetto alla volta mostra le parti importanti (strumento, Testo/Spartito, comandi, mixer, menu ⋯). Si va avanti con «Avanti» (o freccia destra), si chiude con «Salta» (o Esc). Si rivede quando si vuole dal tasto **Guida** della libreria o da ⋯ › Guida.

### Modalità Modifica (⋯ › Modifica accordi e testo)

Sotto la barra compare un pannello giallo; la riproduzione si ferma e il testo non scorre più da solo (si scorre con il dito). Se era scelto «Spartito», si vede anche il testo (Entrambi; sul telefono in orizzontale solo il testo, con tutte le righe). Gli accordi toccabili hanno un bordo tratteggiato.

- **Cambiare un accordo**: si tocca la parola (o l'accordo sopra). Si apre una griglia con le 12 note e i tipi (maggiore, minore, 7, maj7, m7, sus2, sus4, dim, aug); «Nuovo: …» mostra cosa si salverà. **Salva** lo mette da quella parola fino al cambio d'accordo dopo.
  - Gli accordi si scelgono **come si leggono sullo strumento scelto**: in Mi♭, dove c'è A si può mettere D; il programma salva l'accordo vero (in Concert, F) e lo riscrive giusto per tutti gli strumenti, nella grafia della tonalità.
  - Il primo accordo di una riga, se continua dalla riga prima, cambia solo da quella parola in poi: la riga prima resta com'era.
  - Un accordo con il basso (C/E) scelto dalla griglia perde il basso.
- **Togliere un accordo**: «Togli accordo»; continua a suonare l'accordo di prima.
- **Spostare un accordo**: «Sposta», poi si tocca un'altra parola **della stessa riga** (toccando di nuovo la stessa parola, o con Esc, si annulla). Non si può scavalcare un altro cambio d'accordo, né spostare l'accordo che continua dalla riga prima.
- **Righe strumentali** (`| C | G |`): si tocca l'accordo di una battuta e si sceglie quello nuovo; cambia solo quella battuta.
- **Testo di una riga**: «Modifica il testo della riga». Con lo stesso numero di parole restano i tempi di prima (il karaoke resta preciso); se cambia il numero di parole, il tempo della riga si divide fra le parole nuove in proporzione alla lunghezza. Una riga non può restare vuota.
- **Spartito**: **1/4 · 1/8 · 1/16** sceglie la griglia della melodia: **1/4 semplice** (al massimo una nota per quarto: la più leggibile, anche sul telefono; predefinita per le canzoni nuove), 1/8 crome, 1/16 semicrome (più dettagli ritmici, spartito più fitto). In ogni casella della griglia resta **una sola nota**, quella che suona di più; le note troppo fitte spariscono invece di spingere avanti le altre; **Ottava − / +** sposta lo spartito dello strumento scelto di un'ottava (da −2 a +2); **Auto** torna all'ottava scelta dal programma (per Si♭ e Mi♭ quella più comoda per il sax). L'ukulele usa l'ottava di Concert.
- **Torna all'originale**: dopo una conferma, rimette la canzone com'era dopo l'elaborazione (accordi, testo, griglia e ottave).
- **Fine** chiude la modalità Modifica.

Ogni modifica si salva subito sul PC; testo e spartito si ridisegnano da soli.

### Stampa / PDF (⋯ › Stampa / PDF)

Una pagina con un foglio bianco, come uscirà dalla stampante:

- **Spartito**: la melodia con accordi e sillabe, per Concert, Si♭ o Mi♭ (con Ukulele si stampa lo spartito Concert).
- **Canzoniere**: testo con gli accordi sopra le parole e le righe strumentali; con **Ukulele** in alto ci sono i diagrammi di tutti gli accordi della canzone. **Do-Re-Mi** scrive gli accordi con i nomi italiani.

**Stampa / Salva PDF** apre la finestra di stampa del browser (nell'app Android la stampa di Android): per avere il file si sceglie **«Salva come PDF»** come stampante. Lo spartito si disegna sempre largo come la pagina A4, anche dal telefono (a video il foglio scorre di lato). Per suonare il PDF sulla base senza il canto: nel **Mixer** si abbassano a zero Voce e Cori. Il nome proposto è, per esempio, «Titolo - spartito Si♭». Funziona dal PC e dal tablet; non serve installare niente.

**Canzone da link YouTube:** sotto «Carica canzone» c'è il campo «Link YouTube» con il tasto «Elabora link»: l'audio lo scarica officina. Dettagli in [link-youtube.md](link-youtube.md).

## Cosa non fa

- Non si modificano le singole note dello spartito: si cambiano solo griglia e ottava (le note vengono dalla voce).
- La modifica funziona solo collegati al PC (le modifiche si salvano lì).
- Funziona solo nella rete di casa, in HTTP in chiaro, senza account e senza password: chiunque sia sulla stessa rete può aprirla.
- Non elabora le canzoni da sola: lo fa il motore ([motore.md](motore.md)) sul PC, e per questo servono i pesi dei modelli.
- Non cambia la tonalità dell'audio: cambiano solo gli accordi scritti.
- A velocità ridotta l'intonazione è corretta in tempo reale e su alcuni tablet può avere piccoli difetti (la pagina lo avvisa quando non può correggerla).

## Come provarlo

Dalla cartella `pc/`, con l'ambiente virtuale attivo:

```
python -m leggio server
python -m leggio server --porta 8770
```

Il programma stampa l'indirizzo, per esempio `http://192.168.1.20:8000`, e un QR code nel terminale.

1. Collegare il tablet alla **stessa rete Wi-Fi** del PC.
2. Inquadrare il QR code con la fotocamera del tablet, oppure scrivere l'indirizzo nel browser.
3. Su Windows, la prima volta compare l'avviso del firewall: scegliere **Consenti l'accesso** per le **reti private**. Senza, il tablet non riesce a collegarsi.
4. Toccare una canzone e poi ▶︎.

Le canzoni stanno nella cartella Documenti, in `Leggio\canzoni`. Su Windows è la cartella Documenti vera, anche se è stata spostata (per esempio su OneDrive); se non si può usare, il server ripiega su `%USERPROFILE%\Leggio\canzoni`. All'avvio il server scrive nel terminale quale cartella usa («Libreria delle canzoni: ...»). Per usare un'altra cartella, impostare la variabile d'ambiente `LEGGIO_CANZONI`. Ogni canzone è una cartella con i file prodotti dal motore; il nome della cartella è il suo identificativo. Il nome della cartella può avere solo lettere minuscole, cifre e trattini (`call-me`, non `Call_Me` o `Call Me`): una cartella con un nome diverso non compare nella libreria e il server lo scrive nel terminale; basta rinominarla, per esempio `Call_Me` → `call-me`.

Se mancano i pacchetti del server (`fastapi`, `uvicorn[standard]`, `python-multipart`, `qrcode`; sono già in `pyproject.toml`), si installano con `pip install -e ".[dev]"` come descritto nell'installazione del motore.

Test automatici:

```
python -m pytest -q -m "not modelli"      # veloci, senza browser
python -m pytest -q -m e2e                # prova nel browser (vedi sotto)
node --test "www/test/*.test.js"          # dalla radice del progetto
```

La prova `e2e` (`pc/tests/test_e2e_interfaccia.py`) crea una canzone sintetica con testo inventato, avvia il server e guida Chromium con Playwright a 1180×820: controlla libreria, righe e accordi gialli, avanzamento durante la riproduzione, Mi♭, mixer e salti ±5 s. La canzone sintetica ha anche una melodia inventata (una nota per sillaba): una terza prova controlla che il MusicXML abbia note, che in Spartito ci sia l'svg di OSMD con le teste di nota, che passando a Mi♭ il cursore resti nella stessa misura, che con ▶︎ il cursore vada avanti, la divisione di Entrambi senza sillabe, lo zoom, il telefono in verticale e in orizzontale (Entrambi → Spartito con la nota) e il messaggio per la melodia vuota. Una quarta prova controlla che con Testo lo spartito non si ridisegni (mixer e finestra più stretta), che tornando a Spartito si ridisegni una volta sola con il cursore al tempo giusto, che uno strumento che non si carica tolga il foglio vecchio, che i tasti dello zoom stiano fuori dal foglio (tablet e telefono) e che la barra lasci leggere il titolo a 1024×768 e stia su due righe a 820×1180. Una seconda prova apre la stessa canzone su un telefono in verticale (390×844: la barra sta nello schermo e Mixer si tocca), su un telefono in orizzontale (844×390: si vedono esattamente tre righe, anche con l'ukulele) e sul tablet (il mixer sta accanto al testo e i cursori sono lunghi uguali). Usa `/opt/pw-browsers/chromium` (o il browser indicato da `LEGGIO_CHROMIUM`); se manca, il test si salta. Queste prove segnano la guida iniziale come già vista. `pc/tests/test_e2e_modifica.py` prova invece la guida (si vede una volta, si salta, si rivede), la modalità Modifica sul tablet (accordo nuovo, sposta, testo della riga, 1/16, ottava +1, errore in italiano, torna all'originale), sul telefono in Mi♭ (A → D salvato come F) e la pagina di stampa (spartito Si♭ e canzoniere con i diagrammi dell'ukulele, anche con il foglio come in stampa). Non gira nella suite veloce, solo con `-m e2e`. Con la variabile `LEGGIO_SCREENSHOT=<cartella>` salva gli screenshot (mai dentro il repository).

## Parte tecnica

**Server** (`pc/leggio/server/`): `app.py` (`crea_app(cartella)`, FastAPI), `libreria.py` (elenco, lettura e cancellazione delle canzoni), `coda.py` (elaborazione dei file caricati, un lavoro alla volta). Il comando `python -m leggio server` (`leggio/__main__.py`) ascolta su `0.0.0.0` e stampa indirizzo LAN e QR.

Rotte:

| Rotta | Cosa fa |
| --- | --- |
| `GET /api/canzoni` | elenco |
| `GET /api/canzoni/{id}` | `song.json` più i volumi salvati (`mixer`) e `modificata` (vero se c'è `song.originale.json`); `id` è il nome della cartella |
| `GET /api/canzoni/{id}/vista?strumento=&doremi=` | righe e accordi già trasposti (`vista.py`) |
| `GET /api/canzoni/{id}/spartito?strumento=` | MusicXML trasportato per lo strumento (`concert`, `sib`, `mib`) |
| `GET /api/canzoni/{id}/spartito/battute` | tempi delle misure in secondi (`battute`), per il cursore; lista vuota se non ci sono note o battiti o se il metro non è 3, 4 o 6 |
| `GET /api/canzoni/{id}/file/{nome}` | tracce audio, con `Range` |
| `GET /api/canzoni/{id}/spartito/impostazioni?strumento=` | griglia e ottava dello spartito (`{"griglia", "ottava", "automatica"}`) |
| `POST /api/canzoni/{id}/modifica` | modifica a mano (vedi «Modifica» sotto); errori 422 con messaggio in italiano |
| `POST /api/canzoni/{id}/ripristina` | torna all'originale (404 se la canzone non è stata modificata) |
| `PUT /api/canzoni/{id}/mixer` | salva i volumi (`mixer.json` nella cartella) |
| `DELETE /api/canzoni/{id}` | elimina la canzone |
| `POST /api/canzoni`, `GET/DELETE /api/lavori` | carica un file e segue la coda |

La pagina (`www/`, moduli ES senza compilazione, nessuna risorsa da internet: caratteri e SoundTouch sono in `www/vendor/`): `index.html`, `js/app.js` (router a `#/`), `libreria.js`, `suona.js` (vista), `mixer.js`, `lettore.js`, `tempo.js` (funzioni pure: riga corrente, loop, velocità), `intonazione.js` e `intonazione-worklet.js`, `ukulele-svg.js`, `schermo.js`, `api.js`, `spartito.js` (spartito con OpenSheetMusicDisplay, in `www/vendor/opensheetmusicdisplay/`), `modifica.js` (modalità Modifica), `stampa.js` (pagina di stampa, `#/stampa/{id}`), `guida.js` (guida con tour iniziale).

**Modifica** (`pc/leggio/modifica.py`, funzioni pure; piano `docs/superpowers/plans/2026-12-09-leggio-2c-modifica-stampa.md`). Gli accordi nel tempo (`song.accordi`) sono l'unica fonte: ogni modifica cambia quella lista e poi le righe si ricompongono con `aggancio.componi_righe`, la stessa funzione del motore, così testo, ukulele e spartito restano d'accordo. Il corpo di `POST /modifica` è `{"op", "strumento", ...}`:

| `op` | Campi | Cosa fa |
| --- | --- | --- |
| `accordo` | `riga`, `parola`, `simbolo` (o `null` per togliere) | accordo sulla parola, fino al cambio dopo |
| `sposta` | `riga`, `da`, `a` | sposta il cambio d'accordo su un'altra parola della riga |
| `strumentale` | `riga`, `indice`, `simbolo` | accordo di una battuta di una riga strumentale |
| `testo` | `riga`, `testo` | nuove parole della riga |
| `spartito` | `griglia` (8/16), `ottava` (−2…+2) o `ottava_automatica: true` | impostazioni dello spartito per `strumento` |

Il simbolo arriva com'è scritto per `strumento` e si salva in Concert (`trasporta(-semitoni)`). Alla prima modifica il server copia `song.json` in `song.originale.json`; ogni salvataggio scrive un file temporaneo e lo sostituisce (`os.replace`), sotto un lucchetto, e riscrive `melodia.musicxml`. Nuovo campo `ottave` in `song.json` (strumento → ottava); i `song.json` vecchi senza il campo si leggono uguale.

**Regola del motore corretta (2026-12-09).** In `componi_righe`, quando due righe sono attaccate (una finisce dove comincia l'altra) un cambio d'accordo in quel punto andava sull'ultima parola della riga prima, e lì poteva cancellare un altro accordo. Ora va alla riga con la parola che comincia più vicino (a parità la prima): di solito la prima parola della riga dopo.

**Stampa.** Lo spartito si disegna con OSMD nei colori normali (nero su bianco, zoom 0,85); il canzoniere riusa `htmlRiga` e `diagrammaUkulele`. Con `@media print` restano solo il foglio e i margini A4 (12 mm).

**Guida.** `guida.js` mostra un fumetto per passo vicino all'elemento (sotto, sopra o al centro: `posizioneFumetto`) e lo evidenzia; salta i passi con elementi nascosti. In `localStorage`: `leggio.guida.libreria` e `leggio.guida.suona`.

**Lettore e intonazione.** Il lettore (`lettore.js`) scarica e decodifica tutte le tracce, poi le fa partire con lo stesso `when` e lo stesso offset su `AudioBufferSourceNode`, con un volume per traccia. Il tempo della canzone si calcola da `ctx.currentTime` e dalla velocità, mai da un elemento `<audio>`; ogni salto, cambio di velocità o loop ricrea le sorgenti dallo stesso istante, così le tracce restano allineate. A velocità minore di 1 le sorgenti usano `playbackRate = v` e dopo il mixer un correttore SoundTouch porta l'intonazione a `1/v`, così il tono resta originale. Il correttore è un **AudioWorklet** quando il browser lo offre; **su HTTP in chiaro** da un indirizzo di rete (non `localhost`) molti browser non espongono `AudioWorklet`, perché richiede un contesto sicuro, e si ricade su un **ScriptProcessor** (obsoleto, lavora sul thread principale, con blocchi da 4096 campioni e più latenza). Il tempo mostrato tiene conto della latenza del correttore.

**Un solo orologio:** a ogni fotogramma `suona.js` legge `lettore.tempo` e cambia solo classi CSS quando cambiano riga o parola; nello stesso fotogramma `Spartito.aggiorna(t)` sposta il cursore solo quando cambia la nota (ricerca binaria sulle misure, conteggi delle note per misura calcolati una volta al caricamento).

**Spartito nella vista Suona.** Lo spartito si carica solo quando la modalità lo chiede (Spartito o Entrambi) e resta passando dall'una all'altra; con Testo resta nella pagina alto 0, con la sua larghezza, così OSMD può ridisegnarlo. Le sillabe si accendono o spengono (`drawLyrics`) ridisegnando, senza ricaricare il MusicXML. Cambiando strumento si chiede il MusicXML di `strumentoSpartito(strumento)` (Ukulele → Concert): vale solo la risposta dell'ultima richiesta, così cambi veloci non lasciano lo spartito sbagliato. Ogni disegno di OSMD blocca la pagina (mezzo secondo o più su un tablet), quindi si ridisegna il meno possibile: niente `autoResize` di OSMD, ma un `ResizeObserver` di `Spartito` che ridisegna solo se la larghezza è cambiata davvero (`serveRidisegno`) e una volta sola alla fine di più ridimensionamenti di fila (250 ms). Con Testo il foglio è nascosto (`Spartito.mostra(false)`): mixer, rotazione, zoom o sillabe non lo ridisegnano; tornando a Spartito o Entrambi si ridisegna una volta, se serve. Mentre arriva il MusicXML di un altro strumento il foglio vecchio non si ridisegna (`attendiCarica`). Subito dopo ogni disegno il cursore si rimette al tempo di `lettore.tempo`. Funzioni pure in `suona.js`: `modalitaEffettiva(modalita, larghezza, altezza)` («Entrambi» → «Spartito» se l'altezza è al massimo 500 px) e `strumentoSpartito`. In `localStorage`: `leggio.modalita` e `leggio.zoomSpartito`.

## Limiti noti

- **Schermo acceso su HTTP:** il Wake Lock vero esiste solo in HTTPS. In HTTP la pagina usa un video nero muto di 1 s in loop (`www/media/acceso.mp4`), che parte dal primo tocco su ▶︎. Dipende dal tablet e può non bastare: se lo schermo si spegne, allungare il tempo di blocco nelle impostazioni.
- **Bluetooth:** le cuffie o la cassa Bluetooth aggiungono ritardo all'audio. Il conteggio d'attacco compensa la latenza che il browser dichiara, ma non sempre il Bluetooth la dichiara.
- **Intonazione a velocità ridotta:** con ScriptProcessor (vedi sopra) la qualità è un po' più bassa e un tablet lento può avere interruzioni.
- **Spartito fitto:** nei passaggi con molte note brevi le sillabe sotto le note possono sovrapporsi (per esempio «Unaluna»); in Entrambi le sillabe non ci sono e il testo si legge sotto. Lo spartito è la melodia trascritta in automatico, quindi può avere note sbagliate.
- **Ridisegno dello spartito:** ridisegnare lo spartito (aprire o chiudere il mixer accanto, cambiare strumento, zoom, passare da Spartito a Entrambi, ruotare il tablet) tiene occupata la pagina da mezzo secondo a un secondo per una canzone normale su un tablet medio, e qualche secondo per una canzone molto lunga. Il tempo della canzone non si sposta, ma in HTTP a velocità ridotta (correttore ScriptProcessor sul thread principale) l'audio può inciampare per un attimo. Con Testo lo spartito non si ridisegna mai.
- **Memoria:** tutte le tracce di una canzone si decodificano in memoria prima di suonare; una canzone di 3 minuti con 4 tracce occupa circa 270 MB (calcolo: float32 stereo a 44,1 kHz).
