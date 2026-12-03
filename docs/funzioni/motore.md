# Il motore (Leggio, parte 1)

## Cosa fa

Prende un file audio (mp3, wav, m4a... qualunque cosa legga ffmpeg) e prepara una cartella con tutto ciò che serve per suonare la canzone:

- `originale.<ext>`: copia del file di partenza;
- `base.mp3` e `voce.mp3`: la canzone senza voce e la sola voce;
- `song.json`: tonalità, tempo, accordi, parole con i tempi, righe di testo con gli accordi sopra le parole (e righe solo strumentali), note della melodia;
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

## Come provarlo

Dalla cartella `pc/`, con l'ambiente virtuale attivo:

```
python -m leggio elabora canzone.mp3 --out prove/risultati/canzone
python -m leggio elabora canzone.mp3 --out prove/risultati/canzone --veloce --lingua it --testo testo.txt --griglia 16
```

- `--veloce`: separazione più rapida e meno precisa (circa 3-4 minuti a canzone invece di 14-17 su CPU).
- `--lingua it`: forza la lingua del testo (predefinita: riconoscimento automatico).
- `--testo file.txt`: testo da allineare, una riga per verso.
- `--senza-internet`: non cerca il testo su LRCLIB; lo ricava dalla voce.
- `--griglia 16`: sedicesimi invece di ottavi (unità per battuta in 4/4; predefinita 8).

I risultati vanno in `pc/prove/risultati/` (ignorata da git): contengono i testi delle canzoni e non vanno mai committati.

Mostra l'avanzamento passo per passo e alla fine il riepilogo: durata, tonalità, BPM, numero di accordi, da dove viene il testo («LRCLIB (sincronizzato)», «LRCLIB (non sincronizzato)», «incollato», «dalla voce»), righe e note, tempo impiegato per ogni passo. Se il testo di LRCLIB non corrisponde al canto lo dice e usa quello ricavato dalla voce. Se il file non è leggibile stampa il motivo ed esce con codice 2.

Test automatici (modelli sostituiti da finti, pochi secondi): `python -m pytest -q -m "not modelli"`.

## Parte tecnica

`leggio/pipeline.py`, funzione `elabora(sorgente, cartella, Opzioni, progresso)`. Passi e pesi d'avanzamento: preparo l'audio 2%, separo la voce 50%, cerco il tempo 5%, riconosco gli accordi 8%, trascrivo il testo 20%, leggo la melodia 12%, scrivo lo spartito 3%.

1. `audio.decodifica` porta tutto a WAV 44,1 kHz stereo; `testo_online.leggi_tag` legge titolo e artista (ffmpeg, formato ffmetadata).
2. `separazione.separa` (Mel-Band RoFormer in qualità alta, htdemucs in veloce) dà base e voce; si salvano in mp3.
3. `ritmo.analizza_ritmo` (madmom, con correzione del tempo doppio) sulla base.
4. `accordi.riconosci_accordi` (BTC large_voca) sul mix originale.
5. Testo sulla voce: `testo.allinea_con_righe` sul testo incollato; altrimenti (se `Opzioni.testo_online`) `testo_online.cerca_testo` + `testo_online.allinea_testo`; altrimenti `testo.trascrivi`. `song.json` registra la fonte in `fonte_testo` («incollato», «lrclib», «voce»; predefinito «voce» per i file vecchi).
   `cerca_testo` chiama `https://lrclib.net/api/get` (titolo, artista, durata arrotondata) e poi `/api/search` (titolo, artista); con più artisti nel tag («A,B,C» o «A feat. B») riprova col primo. Sceglie fra i risultati con durata entro ±5 s quelli sincronizzati, poi il più vicino; se non ci sono, il testo semplice. Timeout 10 s, User-Agent `Leggio/0.1 (...)`; qualunque errore di rete, HTTP o JSON dà «non trovato», mai un'eccezione. `leggi_lrc` ignora metadati, righe vuote o di soli simboli («♪»), applica `[offset:]` e ripete le righe con più tempi.
   `testo_online.allinea_testo`: la lingua, se non è data, si riconosce dai tratti cantati (`testo.lingua_cantata`: stable-ts la vuole esplicita). Si allinea tutto il testo (`testo.allinea_con_righe`); su una canzone intera stable-ts a volte perde il filo e schiaccia decine di righe in pochi secondi (Venus: dalla nona riga in poi). Per questo `controlla_righe` confronta ogni riga con il suo tempo LRC (scarto = inizio allineato - tempo LRC) e tiene come **ancore** le righe in tratti di almeno 3 righe consecutive con scarto entro 15 s e quasi costante (1,5 s fra vicine, 3 s dalla mediana del tratto): lo scarto può cambiare fra un tratto e l'altro (Heart of Glass: la versione su LRCLIB ha intro e intermezzo diversi, -9 s prima e +7 s dopo). Ogni altra riga si riallinea da sola (`testo.allinea_tratto`) nella sua finestra: tempo LRC + scarto della riga verificata più vicina nel tempo LRC, da -2 s fino al tempo della riga dopo + 2 s, senza sovrapporsi alle vicine. La si tiene se parte entro 3 s dal tempo atteso con probabilità media delle parole >= 0,45 (testo giusto: 0,6-0,9; riga sbagliata nella stessa finestra: quasi sempre sotto 0,3); altrimenti la si mette sui tempi LRC + scarto locale, con le parole distribuite fino alla riga dopo (al più 1,5 s l'una). Le righe che cadono oltre la fine dell'audio si tolgono. Se meno di metà delle righe restanti è verificata (ancora o riallineata), il testo si scarta e si usa Whisper.
    `melodia.altezza` (RMVPE) e `melodia.segmenta` danno le note.
   `testo.trascrivi` non usa il VAD di Whisper (Silero riconosce poco il canto): cerca i tratti in cui la voce separata è sopra -45 dBFS (`regioni_cantate`: buchi sotto 1 s uniti, tratti sotto 0,3 s scartati, 0,25 s di margine) e li passa a faster-whisper come `clip_timestamps`, così ogni tratto è decodificato a sé e dove nessuno canta non si trascrive nulla. Scarta poi i segmenti con frasi fatte di Whisper («Thank you.», «We'll be right back.», «Music») o con decodifica fallita (logprob media < -1), le parole con probabilità < 0,3 e quelle sopra soglia per meno di un quarto della durata. Su Venus la trascrizione passa da 59 a 195 parole (dettagli in `docs/prove/2026-12-confronto-modelli.md`, «Correzione della trascrizione»).
6. Il ritmo si estende all'indietro **una sola volta** (`ritmo.estendi_indietro`) fino al primo inizio fra prima nota e prima parola; quel ritmo unico serve a `pulisci_accordi`, `componi_righe` e `quantizza` (dentro `spartito.musicxml`), così tutto condivide le stesse battute. Se si canta subito, i battiti e i tempi forti aggiunti possono avere tempi **negativi** (prima dell'inizio del file): è voluto, la griglia resta regolare; chi legge `song.json` deve accettarli.
7. `tonalita.stima_tonalita` sugli accordi puliti e sulle note; si scrivono `song.json` e `melodia.musicxml`.

I WAV intermedi (`_mix.wav`, `base.wav`, `voce.wav`) si cancellano sempre alla fine, anche in caso di errore.
