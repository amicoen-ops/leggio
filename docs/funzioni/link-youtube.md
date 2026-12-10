# Canzone da link YouTube

## Cosa fa

Nella libreria, sotto «Carica canzone», c'è il campo **Link YouTube**: incolli l'indirizzo di un video e tocchi **Elabora link** (o Invio). Non serve scaricare niente sul telefono: l'audio lo scarica **officina**, direttamente da YouTube, e poi la canzone segue lo stesso percorso di un file caricato (separazione della voce, testo, accordi, spartito).

- Link accettati: `youtube.com/watch?v=…`, `youtu.be/…`, `m.youtube.com`, `music.youtube.com`, `youtube.com/shorts/…` e `…/live/…`. Un link con `&list=…` (playlist) prende **solo quel video**.
- Dall'app YouTube: **Condividi › Copia link**, poi incolla in Leggio.
- Valgono le stesse opzioni del caricamento: «Togli il sax», e in «Altre opzioni» Veloce, Senza internet, testo incollato.
- In «In elaborazione» il lavoro compare subito come «Link YouTube» con il passo **«Scarico da YouTube»** e la percentuale; appena scaricato prende il titolo vero (es. «Mr. Saxobeat»).
- Titolo e artista vengono da YouTube (YouTube Music e i canali «- Topic» li danno già separati; altrimenti dal titolo del video «Artista - Titolo (Official Video)», tolte le parti tipo «(Official Video)», «[HD]», «(Lyrics)»). Servono alla libreria e alla ricerca del testo su LRCLIB.
- Un link alla volta entra nella **stessa coda** dei file caricati: un lavoro alla volta, nell'ordine di arrivo.

## Cosa non fa

- Non usa siti di conversione o servizi di terzi: il download lo fa officina con yt-dlp, una libreria open source installata nel progetto.
- Non scarica playlist intere, canali, né video più lunghi di **20 minuti** (concerti, raccolte): errore «Il video dura più di 20 minuti».
- Non scarica video privati, rimossi, con limiti d'età o non disponibili in Italia: errore «Video non disponibile».
- Non tiene il video: si scarica solo la traccia audio migliore (m4a o webm/opus), senza conversioni; poi la decodifica ffmpeg come per ogni altro file. La copia «originale» resta nella cartella della canzone come per i file caricati.
- Non c'è (ancora) nella cartella di lavoro su Google Drive: lì si caricano file audio.

Usalo per brani di cui hai il diritto di fare una copia per uso personale, come per i file che carichi.

## Prima volta (su officina)

Dalla cartella `pc`, dopo `git pull`:

```powershell
.venv\Scripts\pip install "yt-dlp[default]" deno
```

Arrivano yt-dlp, il suo componente per YouTube (yt-dlp-ejs) e **deno**, il runtime JavaScript che yt-dlp usa per YouTube: niente da installare a mano fuori dal progetto. Poi riavvia il server (`python -m leggio server`).

## Se smette di funzionare

YouTube cambia spesso. Se compare **«YouTube ha cambiato qualcosa e il download non va»**, su officina:

```powershell
cd C:\Users\LocalAdmin\leggio\pc
.venv\Scripts\pip install -U "yt-dlp[default]" deno
```

e riavvia il server. Gli altri messaggi:

| Messaggio | Cosa vuol dire |
|---|---|
| Il link non è di YouTube… | l'indirizzo non è un video YouTube (lo dice subito l'app, prima di mandarlo) |
| Il video dura più di 20 minuti… | video lungo: cerca la versione della sola canzone |
| Video non disponibile… | privato, rimosso, con limiti d'età o di paese |
| Non riesco a scaricare da YouTube: controlla la connessione di officina… | officina non raggiunge YouTube (rete) |
| Audio troppo grande (oltre 200 MB) | stesso limite dei file caricati |

Il lavoro in errore si toglie dall'elenco come gli altri.

## Parte tecnica

- `pc/leggio/scarica_link.py`
  - `link_valido(url)`: indirizzo pulito o `None` (host ammessi, `watch?v=`, `youtu.be/<id>`, `/shorts/<id>`, `/live/<id>`; aggiunge `https://` se manca).
  - `titolo_artista(info)`: `track`/`artist` se ci sono, altrimenti «Artista - Titolo» dal titolo senza le parti tra parentesi tipiche (`_RUMORE`), altrimenti il canale senza «- Topic».
  - `scarica(url, cartella, progresso, limite_byte)`: `YoutubeDL` con `format=bestaudio/best`, `noplaylist`, nessun postprocessore, `max_filesize`; prima `extract_info(download=False)` per controllare la durata (`DURATA_MASSIMA` = 20 min), poi `process_ie_result(download=True)`. Il file `yt/audio.<ext>` viene rinominato `«Artista - Titolo».<ext>`. Deno: dal PATH o dal pacchetto pip `deno` (`find_deno_bin()`), passato come `js_runtimes={"deno": {"path": …}}`. Gli errori di yt-dlp diventano `ErroreLeggio` in italiano (prima si guarda la rete, poi «non disponibile», altrimenti «aggiorna yt-dlp»).
- `pc/leggio/server/coda.py`: `Coda.aggiungi_link(url, opzioni)` crea il lavoro `youtube-xxxxxx` con titolo «Link YouTube» e passo «Scarico da YouTube»; il lavoratore, al suo turno, scarica in `.caricato/`, aggiorna il titolo e passa titolo/artista al motore, poi chiama `pipeline.elabora` come per un file. Il download è iniettabile (`Coda(…, scarica=…)`, `crea_app(…, scarica=…)`) per i test.
- `pc/leggio/pipeline.py`: `Opzioni.titolo` e `Opzioni.artista`, se dati, vincono sui tag del file.
- `pc/leggio/server/app.py`: `POST /api/canzoni/link` con JSON `{url, togli_sax, veloce, senza_internet, testo}` → 202 con il lavoro; 400 con `{"errore": …}` se il link non va.
- `www/js/api.js`: `caricaLink(url, opzioni)` e `sembraLinkYoutube(testo)` (stesse regole del server: il tasto si abilita solo con un link valido). `www/js/libreria.js`: riga `.riga-link` (campo + «Elabora link», Invio); `www/js/guida.js`: passo «Oppure da YouTube» nella guida della libreria.
- Test: `pc/tests/test_scarica_link.py` (link, titoli, yt-dlp finto, errori), `pc/tests/test_server_link.py` (coda e indirizzo con download finto), `www/test/api.test.js`. La prova con YouTube vero si fa su officina (dall'ambiente di sviluppo YouTube non è raggiungibile).
