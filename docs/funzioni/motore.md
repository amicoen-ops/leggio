# Il motore (Leggio, parte 1)

Per suonare le canzoni elaborate sul tablet: [l'interfaccia (parte 2)](interfaccia.md).

## Cosa fa

Prende un file audio (mp3, wav, m4a... qualunque cosa legga ffmpeg) e prepara una cartella con tutto ciò che serve per suonare la canzone:

- `originale.<ext>`: copia del file di partenza;
- `base.mp3` e `voce.mp3`: la canzone senza voce e la sola voce;
- `voce_solista.mp3` e `cori.mp3`: la voce divisa in solista e cori (solo in qualità normale, non con `--veloce`);
- `sax.mp3` e `base_senza_sax.mp3`: il sax e la base senza sax (solo con `--togli-sax`);
- `song.json`: tonalità, tempo, accordi, parole con i tempi, righe di testo con gli accordi sopra le parole (e righe solo strumentali), note della melodia;
- in `song.json` il campo `tracce` elenca le tracce del mixer con i volumi iniziali (base e base senza sax 1, cori 0,3, voce solista, voce e sax 0; in qualità veloce non ci sono i cori e la voce resta intera); i file da usare sono quelli elencati qui, non tutti gli mp3 della cartella (una rielaborazione nella stessa cartella può lasciare file vecchi);
- `melodia.musicxml`: lo spartito della melodia con accordi e sillabe, in tonalità reale (Concert pitch);
- `testo.lrc` (o `testo.txt`): il testo trovato online, se c'è. Resta solo sul PC.

Il testo, in ordine di preferenza:

1. quello che passi con `--testo`: le tue a capo vengono mantenute e il programma lo allinea alla voce;
2. quello già pronto su [LRCLIB](https://lrclib.net) (archivio libero di testi sincronizzati riga per riga), cercato con titolo, artista e durata letti dal file: viene allineato alla voce e controllato riga per riga con i tempi del file LRC;
3. se non c'è o non corrisponde al canto, quello ricavato dalla voce con Whisper (che può sbagliare parole).

Per la ricerca online si mandano a lrclib.net solo titolo, artista e durata del brano. Con `--senza-internet` non si manda nulla.

## Cosa non fa

- Non garantisce che accordi, melodia e testo siano giusti: sono stime di modelli. Il giudizio finale («si legge bene, gli accordi tornano») si dà ascoltando e provando.
- `song.json` e `melodia.musicxml` sono sempre in Concert pitch. La trasposizione per sax (Sib, Mib) si fa al momento di mostrare lo spartito, non qui.
- Titolo e artista vengono dai tag del file; se mancano, dal nome «Artista - Titolo»; altrimenti il titolo è il nome del file e l'artista resta vuoto.
- Non verifica parola per parola che il testo online sia quello cantato: il controllo usa i tempi delle righe e la sicurezza dell'allineatore, quindi una versione con poche parole diverse passa così com'è.
- Non ha interfaccia grafica e non scarica i pesi dei modelli (stanno in `pc/modelli/`).
- Se si inizia a cantare molto prima del primo tempo forte rilevato, il ritmo viene esteso all'indietro; non corregge battiti sbagliati.

## Installazione su Windows

Non ancora provata su Windows (i passi sono quelli provati su Linux, con i comandi Windows). Serve una volta sola.

1. Installare **Python 3.11** (python.org, spuntare «Add python.exe to PATH»), **Git** (git-scm.com: madmom si scarica da GitHub) e i **Build Tools per Visual Studio** con «Sviluppo di applicazioni desktop con C++» (madmom si compila).
2. Aprire il terminale nella cartella `pc\` del progetto:

   ```
   py -3.11 -m venv .venv
   .venv\Scripts\pip install torch torchaudio --index-url https://download.pytorch.org/whl/cpu
   .venv\Scripts\pip install Cython numpy "setuptools<81" wheel
   .venv\Scripts\pip install --no-build-isolation -e ".[dev]"
   .venv\Scripts\activate
   ```

   L'ordine conta (madmom vuole Cython, numpy e `setuptools<81` già installati). Spiegazione e versioni provate: [confronto dei modelli, «Scelte»](../prove/2026-12-confronto-modelli.md#scelte).
3. Scaricare i pesi dei modelli, **con un solo comando** dalla cartella `pc\`:

   ```
   .venv\Scripts\python.exe -m leggio modelli
   ```

   Scarica in `pc\modelli\` solo quelli che mancano (accordi, melodia, separatori di voce e cori; circa 1,7 GB), controlla lo sha256 di ognuno e non lascia mai file a metà. `--sax` aggiunge il separatore del sax (per «Togli il sax»), `--veloce` quello veloce. Whisper si scarica da solo al primo uso. In alternativa, a mano: i pesi vanno in `pc\modelli\` (la cartella non va su git). URL e sha256 per controllarli sono nella tabella dei pesi dello stesso documento:
   - `separatori\vocals_mel_band_roformer.ckpt` e `separatori\vocals_mel_band_roformer.yaml` (separazione, qualità normale);
   - `separatori\htdemucs.yaml` e `separatori\955717e8-8726e21a.th` (solo per `--veloce`);
   - `separatori\mel_band_roformer_karaoke_aufr33_viperx_sdr_10.1956.ckpt` e `separatori\mel_band_roformer_karaoke_aufr33_viperx_sdr_10.1956_config.yaml` (cori: solo in qualità normale);
   - `separatori\17_HP-Wind_Inst-UVR.pth` (sax: solo con `--togli-sax`);
   - `btc_model_large_voca.pt` (accordi);
   - `rmvpe.pt` (melodia: dallo zip `rmvpe.zip`, il file `model.pt` rinominato);
   - `whisper\large-v3-turbo\` (testo; se manca lo scarica faster-whisper da Hugging Face al primo uso).

   I file dei separatori li può scaricare audio-separator da solo, una volta, dalla cartella `pc\`:
   `python -c "from leggio.audio import assicura_ffmpeg; assicura_ffmpeg(); from audio_separator.separator import Separator; s = Separator(model_file_dir='modelli/separatori'); s.load_model('vocals_mel_band_roformer.ckpt'); s.load_model('htdemucs.yaml'); s.load_model('mel_band_roformer_karaoke_aufr33_viperx_sdr_10.1956.ckpt'); s.load_model('17_HP-Wind_Inst-UVR.pth')"`.
   Se manca un peso, `elabora` si ferma subito e dice quale file manca e in che cartella va.
4. **ffmpeg non va installato**: arriva con il pacchetto imageio-ffmpeg e il programma lo rende disponibile da solo alle librerie che lo cercano (`audio.assicura_ffmpeg`, copia in `%LOCALAPPDATA%\Leggio\ffmpeg`).

Licenze di codice, pesi e librerie di terzi: [THIRD_PARTY.md](../../THIRD_PARTY.md).

## Come provarlo

Dalla cartella `pc/`, con l'ambiente virtuale attivo:

```
python -m leggio elabora canzone.mp3 --out prove/risultati/canzone
python -m leggio elabora canzone.mp3 --out prove/risultati/canzone --veloce --lingua it --testo testo.txt --griglia 16
```

- `--veloce`: separazione più rapida e meno precisa (circa 3-4 minuti a canzone invece di 14-17 su CPU, contando la sola separazione della voce; i cori non si separano).
- `--togli-sax`: separa anche il sax (tracce `sax.mp3` e `base_senza_sax.mp3`). Tempi misurati su questo container (4 CPU, senza GPU) con Mr. Saxobeat (3:15), qualità normale e `--togli-sax`: voce 723 s, cori 753 s, sax 145 s, tempo 21 s, accordi 1 s, testo 100 s, melodia 30 s; totale 29:35 (1776 s, circa 9 volte la durata). Il tempo cresce in proporzione alla durata: voce e cori circa 3,6-3,9 volte la durata ciascuno (cori misurati anche su Venus e Heart of Glass), sax circa 0,75-0,9 volte. Per una canzone di 4 minuti, qui: voce circa 15 minuti, cori circa 15, sax circa 3, il resto circa 2-3; totale circa 36 minuti (33 senza `--togli-sax`). Un PC con 8 o più core dovrebbe essere 1,5-3 volte più veloce (stima, non misura); con una scheda video Nvidia la separazione scende molto.
- `--lingua it`: forza la lingua del testo (predefinita: riconoscimento automatico).
- `--testo file.txt`: testo da allineare, una riga per verso.
- `--senza-internet`: non cerca il testo su LRCLIB; lo ricava dalla voce.
- `--griglia 4|8|16`: unità per battuta in 4/4 dello spartito; predefinita **4** (semplice, al massimo una nota per quarto). Si cambia anche dopo, dalla modalità Modifica.

I risultati vanno in `pc/prove/risultati/` (ignorata da git): contengono i testi delle canzoni e non vanno mai committati.

Mostra l'avanzamento passo per passo e alla fine il riepilogo: durata, tonalità, BPM, numero di accordi, da dove viene il testo («LRCLIB (sincronizzato)», «LRCLIB (non sincronizzato)», «incollato», «dalla voce»), righe e note, le tracce prodotte («Tracce: base, voce solista, cori»), tempo impiegato per ogni passo. Se il testo di LRCLIB non corrisponde al canto lo dice e usa quello ricavato dalla voce. Gli errori previsti (file non leggibile o troppo corto, pesi dei modelli mancanti, nessun battito trovato: brano a cappella o a tempo libero) stampano il motivo in italiano ed escono con codice 2; ogni altro errore stampa «Errore imprevisto: ...» ed esce con codice 1 (il traceback tecnico solo con la variabile d'ambiente `LEGGIO_DEBUG=1`). Il file di `--testo` può essere UTF-8 (anche con BOM, come lo salva il Blocco note) o Windows-1252.

Test automatici (modelli sostituiti da finti, pochi secondi): `python -m pytest -q -m "not modelli"`.

## Parte tecnica

`leggio/pipeline.py`, funzione `elabora(sorgente, cartella, Opzioni, progresso)`. All'inizio `audio.assicura_ffmpeg` mette `ffmpeg` sul PATH (audio-separator, pydub e stable-ts lo cercano lì) e, dopo la decodifica, `controlla_pesi` verifica i pesi richiesti dalla qualità scelta. Passi e pesi d'avanzamento: preparo l'audio 2%, separo la voce 35%, separo i cori 22%, tolgo il sax 8%, cerco il tempo 4%, riconosco gli accordi 6%, trascrivo il testo 13%, leggo la melodia 8%, scrivo lo spartito 2%. I passi dei cori (con `--veloce`) e del sax (senza `--togli-sax`) si saltano e contano subito come completi.

1. `audio.decodifica` porta tutto a WAV 44,1 kHz stereo; `testo_online.leggi_tag` legge titolo e artista (ffmpeg, formato ffmetadata).
2. `separazione.separa` (Mel-Band RoFormer in qualità alta, htdemucs in veloce) dà base e voce; si salvano in mp3.
   Poi `separazione.separa_cori` divide la voce in `voce_solista` e `cori` (solo in alta) e `separazione.togli_sax` divide la base in `sax` e `base_senza_sax` (solo con `--togli-sax`); `song.tracce` viene da `modello.tracce_predefinite`. Melodia e testo (allineamento LRCLIB, testo incollato, Whisper) usano `voce.wav` (la voce intera): `pipeline.MELODIA_DA_SOLISTA` è falsa dopo la prova del Task 4, perché con `voce_solista.wav` le note calavano del 14-71% su 3 canzoni su 3 e su Venus il testo LRCLIB veniva scartato (dettagli in `docs/prove/2026-12-confronto-modelli.md`); con la costante vera si userebbe la solista quando i cori ci sono; il ritmo si legge da `base.wav`; gli accordi restano sul mix originale (`_mix.wav`), anche con `--togli-sax`: togliere il sax non cambia gli accordi.
3. `ritmo.analizza_ritmo` (madmom, con correzione del tempo doppio) sulla base.
4. `accordi.riconosci_accordi` (BTC large_voca) sul mix originale.
5. Testo sulla voce: `testo.allinea_con_righe` sul testo incollato; altrimenti (se `Opzioni.testo_online`) `testo_online.cerca_testo` + `testo_online.allinea_testo`; altrimenti `testo.trascrivi`. `song.json` registra la fonte in `fonte_testo` («incollato», «lrclib», «voce»; predefinito «voce» per i file vecchi).
   `cerca_testo` chiama `https://lrclib.net/api/get` (titolo, artista, durata arrotondata) e poi `/api/search` (titolo, artista); con più artisti nel tag («A,B,C» o «A feat. B») riprova col primo. Sceglie fra i risultati con durata entro ±5 s quelli sincronizzati, poi il più vicino; se non ci sono, il testo semplice. Timeout 10 s, User-Agent `Leggio/0.1 (...)`; qualunque errore di rete, HTTP o JSON dà «non trovato», mai un'eccezione. `leggi_lrc` ignora metadati, righe vuote o di soli simboli («♪»), applica `[offset:]` e ripete le righe con più tempi.
   `testo_online.allinea_testo`: la lingua, se non è data, si riconosce dai tratti cantati (`testo.lingua_cantata`: stable-ts la vuole esplicita). Si allinea tutto il testo (`testo.allinea_con_righe`); su una canzone intera stable-ts a volte perde il filo e schiaccia decine di righe in pochi secondi (Venus: dalla nona riga in poi). Per questo `controlla_righe` confronta ogni riga con il suo tempo LRC (scarto = inizio allineato - tempo LRC) e tiene come **ancore** le righe in tratti di almeno 3 righe consecutive con scarto entro 15 s e quasi costante (1,5 s fra vicine, 3 s dalla mediana del tratto): lo scarto può cambiare fra un tratto e l'altro (Heart of Glass: la versione su LRCLIB ha intro e intermezzo diversi, -9 s prima e +7 s dopo). Ogni altra riga si riallinea da sola (`testo.allinea_tratto`) nella sua finestra: tempo LRC + scarto della riga verificata più vicina nel tempo LRC, da -2 s fino al tempo della riga dopo + 2 s, senza sovrapporsi alle vicine. La si tiene se parte entro 3 s dal tempo atteso con probabilità media delle parole >= 0,45 (testo giusto: 0,6-0,9; riga sbagliata nella stessa finestra: quasi sempre sotto 0,3); altrimenti la si mette sui tempi LRC + scarto locale, con le parole distribuite fino alla riga dopo (al più 1,5 s l'una). Le righe che cadono oltre la fine dell'audio si tolgono. Se meno di metà delle righe restanti è verificata (ancora o riallineata), il testo si scarta e si usa Whisper.
    `melodia.altezza` (RMVPE) e `melodia.segmenta` danno le note.
   `testo.trascrivi` non usa il VAD di Whisper (Silero riconosce poco il canto): cerca i tratti in cui la voce separata è sopra -45 dBFS (`regioni_cantate`: buchi sotto 1 s uniti, tratti sotto 0,3 s scartati, 0,25 s di margine) e li passa a faster-whisper come `clip_timestamps`, così ogni tratto è decodificato a sé e dove nessuno canta non si trascrive nulla. Scarta poi i segmenti con frasi fatte di Whisper («Thank you.», «We'll be right back.», «Music») o con decodifica fallita (logprob media < -1), le parole con probabilità < 0,3 e quelle sopra soglia per meno di un quarto della durata. Su Venus la trascrizione passa da 59 a 195 parole (dettagli in `docs/prove/2026-12-confronto-modelli.md`, «Correzione della trascrizione»).
6. Il ritmo si estende all'indietro **una sola volta** (`ritmo.estendi_indietro`) fino al primo inizio fra prima nota e prima parola; quel ritmo unico serve a `pulisci_accordi`, `componi_righe` e `quantizza` (dentro `spartito.musicxml`), così tutto condivide le stesse battute. Se si canta subito, i battiti e i tempi forti aggiunti possono avere tempi **negativi** (prima dell'inizio del file): è voluto, la griglia resta regolare; chi legge `song.json` deve accettarli.
7. `tonalita.stima_tonalita` sugli accordi puliti e sulle note; poi i nomi degli accordi si riscrivono secondo la tonalità (`pipeline.scrivi_nella_tonalita`: BTC usa solo i diesis, in Fa si scrive Bb e non A#); si scrivono `song.json` e `melodia.musicxml`.

I WAV intermedi (`_mix.wav`, `base.wav`, `voce.wav`, `voce_solista.wav`, `cori.wav`, `sax.wav`, `base_senza_sax.wav`) si cancellano sempre alla fine, anche in caso di errore.
