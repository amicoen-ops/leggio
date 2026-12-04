# L'interfaccia per il tablet (Leggio, parte 2)

## Cosa fa

Un piccolo server sul PC mostra le canzoni elaborate dal motore in una pagina web da aprire sul tablet, appoggiato sul leggio:

- **Libreria**: l'elenco delle canzoni, con il tasto per aprirle o eliminarle. Da qui si carica anche un nuovo file audio: il PC lo elabora in coda e mostra l'avanzamento.
- **Suona**: il testo a righe grandi, con gli accordi in giallo sopra le parole. La riga corrente è evidenziata e si accende parola per parola, come nel karaoke (le parole già cantate chiare, quella di adesso in ciano, le prossime spente); il testo scorre da solo. Le righe solo strumentali si vedono come `| C | G | Am | F |`.
- **Strumento**: Concert, Si♭, Mi♭ o Ukulele. Cambiando strumento cambiano gli accordi (per il sax in Mi♭, C diventa A) e l'audio non si ferma. Con l'ukulele si vedono i diagrammi dell'accordo di adesso e del prossimo. **Do-Re-Mi** scrive gli accordi con i nomi italiani.
- **Mixer**: un cursore per ogni traccia (base, base senza sax, sax, voce solista, cori, secondo la canzone), il tasto Muto e la percentuale. I volumi si salvano per canzone. Sul tablet il mixer si apre accanto al testo, che va a capo nello spazio che resta; sul telefono copre il testo e si chiude con ✕.
- **Telefono**: in verticale la barra in alto va su due righe; in orizzontale si vedono solo tre righe (quella prima, quella di adesso in mezzo e quella dopo) con i diagrammi dell'ukulele accanto, e i comandi stanno su una riga.
- **Comandi grandi** in basso: ▶︎/⏸, −5 s e +5 s, velocità dal 50% al 100% a passi del 5% (l'intonazione resta quella originale), loop A–B, conteggio d'attacco. Dalla tastiera o da un pedale: spazio = suona/pausa, frecce = ±5 s.
- Lo schermo resta acceso mentre si suona.

## Cosa non fa

- Non mostra ancora lo spartito: arriva con il piano 2b. Il motore scrive già `melodia.musicxml`, ma la pagina non lo usa.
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

La prova `e2e` (`pc/tests/test_e2e_interfaccia.py`) crea una canzone sintetica con testo inventato, avvia il server e guida Chromium con Playwright a 1180×820: controlla libreria, righe e accordi gialli, avanzamento durante la riproduzione, Mi♭, mixer e salti ±5 s. Una seconda prova apre la stessa canzone su un telefono in verticale (390×844: la barra sta nello schermo e Mixer si tocca), su un telefono in orizzontale (844×390: si vedono esattamente tre righe, anche con l'ukulele) e sul tablet (il mixer sta accanto al testo e i cursori sono lunghi uguali). Usa `/opt/pw-browsers/chromium`; se manca, il test si salta. Non gira nella suite veloce, solo con `-m e2e`. Con la variabile `LEGGIO_SCREENSHOT=<cartella>` salva gli screenshot (mai dentro il repository).

## Parte tecnica

**Server** (`pc/leggio/server/`): `app.py` (`crea_app(cartella)`, FastAPI), `libreria.py` (elenco, lettura e cancellazione delle canzoni), `coda.py` (elaborazione dei file caricati, un lavoro alla volta). Il comando `python -m leggio server` (`leggio/__main__.py`) ascolta su `0.0.0.0` e stampa indirizzo LAN e QR.

Rotte:

| Rotta | Cosa fa |
| --- | --- |
| `GET /api/canzoni` | elenco |
| `GET /api/canzoni/{id}` | `song.json` più i volumi salvati (`mixer`); `id` è il nome della cartella |
| `GET /api/canzoni/{id}/vista?strumento=&doremi=` | righe e accordi già trasposti (`vista.py`) |
| `GET /api/canzoni/{id}/spartito?strumento=` | MusicXML (per il piano 2b) |
| `GET /api/canzoni/{id}/file/{nome}` | tracce audio, con `Range` |
| `PUT /api/canzoni/{id}/mixer` | salva i volumi (`mixer.json` nella cartella) |
| `DELETE /api/canzoni/{id}` | elimina la canzone |
| `POST /api/canzoni`, `GET/DELETE /api/lavori` | carica un file e segue la coda |

La pagina (`www/`, moduli ES senza compilazione, nessuna risorsa da internet: caratteri e SoundTouch sono in `www/vendor/`): `index.html`, `js/app.js` (router a `#/`), `libreria.js`, `suona.js` (vista), `mixer.js`, `lettore.js`, `tempo.js` (funzioni pure: riga corrente, loop, velocità), `intonazione.js` e `intonazione-worklet.js`, `ukulele-svg.js`, `schermo.js`, `api.js`.

**Lettore e intonazione.** Il lettore (`lettore.js`) scarica e decodifica tutte le tracce, poi le fa partire con lo stesso `when` e lo stesso offset su `AudioBufferSourceNode`, con un volume per traccia. Il tempo della canzone si calcola da `ctx.currentTime` e dalla velocità, mai da un elemento `<audio>`; ogni salto, cambio di velocità o loop ricrea le sorgenti dallo stesso istante, così le tracce restano allineate. A velocità minore di 1 le sorgenti usano `playbackRate = v` e dopo il mixer un correttore SoundTouch porta l'intonazione a `1/v`, così il tono resta originale. Il correttore è un **AudioWorklet** quando il browser lo offre; **su HTTP in chiaro** da un indirizzo di rete (non `localhost`) molti browser non espongono `AudioWorklet`, perché richiede un contesto sicuro, e si ricade su un **ScriptProcessor** (obsoleto, lavora sul thread principale, con blocchi da 4096 campioni e più latenza). Il tempo mostrato tiene conto della latenza del correttore.

**Un solo orologio:** a ogni fotogramma `suona.js` legge `lettore.tempo` e cambia solo classi CSS quando cambiano riga o parola.

## Limiti noti

- **Schermo acceso su HTTP:** il Wake Lock vero esiste solo in HTTPS. In HTTP la pagina usa un video nero muto di 1 s in loop (`www/media/acceso.mp4`), che parte dal primo tocco su ▶︎. Dipende dal tablet e può non bastare: se lo schermo si spegne, allungare il tempo di blocco nelle impostazioni.
- **Bluetooth:** le cuffie o la cassa Bluetooth aggiungono ritardo all'audio. Il conteggio d'attacco compensa la latenza che il browser dichiara, ma non sempre il Bluetooth la dichiara.
- **Intonazione a velocità ridotta:** con ScriptProcessor (vedi sopra) la qualità è un po' più bassa e un tablet lento può avere interruzioni.
- **Niente spartito** fino al piano 2b.
- **Memoria:** tutte le tracce di una canzone si decodificano in memoria prima di suonare; una canzone di 3 minuti con 4 tracce occupa circa 270 MB (calcolo: float32 stereo a 44,1 kHz).
