# Il motore (Leggio, parte 1)

## Cosa fa

Prende un file audio (mp3, wav, m4a... qualunque cosa legga ffmpeg) e prepara una cartella con tutto ciò che serve per suonare la canzone:

- `originale.<ext>`: copia del file di partenza;
- `base.mp3` e `voce.mp3`: la canzone senza voce e la sola voce;
- `song.json`: tonalità, tempo, accordi, parole con i tempi, righe di testo con gli accordi sopra le parole (e righe solo strumentali), note della melodia;
- `melodia.musicxml`: lo spartito della melodia con accordi e sillabe, in tonalità reale (Concert pitch).

Il testo si ricava dalla voce (Whisper). Se hai già il testo, passalo con `--testo`: le tue a capo vengono mantenute e il programma lo allinea alla voce invece di indovinarlo.

## Cosa non fa

- Non garantisce che accordi, melodia e testo siano giusti: sono stime di modelli. Il giudizio finale («si legge bene, gli accordi tornano») si dà ascoltando e provando.
- `song.json` e `melodia.musicxml` sono sempre in Concert pitch. La trasposizione per sax (Sib, Mib) si fa al momento di mostrare lo spartito, non qui.
- Titolo e artista non vengono letti dal file: il titolo è il nome del file, l'artista resta vuoto.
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
- `--griglia 16`: sedicesimi invece di ottavi (unità per battuta in 4/4; predefinita 8).

I risultati vanno in `pc/prove/risultati/` (ignorata da git): contengono i testi delle canzoni e non vanno mai committati.

Mostra l'avanzamento passo per passo e alla fine il riepilogo: durata, tonalità, BPM, numero di accordi, righe e note, tempo impiegato per ogni passo. Se il file non è leggibile stampa il motivo ed esce con codice 2.

Test automatici (modelli sostituiti da finti, pochi secondi): `python -m pytest -q -m "not modelli"`.

## Parte tecnica

`leggio/pipeline.py`, funzione `elabora(sorgente, cartella, Opzioni, progresso)`. Passi e pesi d'avanzamento: preparo l'audio 2%, separo la voce 50%, cerco il tempo 5%, riconosco gli accordi 8%, trascrivo il testo 20%, leggo la melodia 12%, scrivo lo spartito 3%.

1. `audio.decodifica` porta tutto a WAV 44,1 kHz stereo.
2. `separazione.separa` (Mel-Band RoFormer in qualità alta, htdemucs in veloce) dà base e voce; si salvano in mp3.
3. `ritmo.analizza_ritmo` (madmom, con correzione del tempo doppio) sulla base.
4. `accordi.riconosci_accordi` (BTC large_voca) sul mix originale.
5. `testo.trascrivi` o `testo.allinea_con_righe` sulla voce; `melodia.altezza` (RMVPE) e `melodia.segmenta` danno le note.
   `testo.trascrivi` non usa il VAD di Whisper (Silero riconosce poco il canto): cerca i tratti in cui la voce separata è sopra -45 dBFS (`regioni_cantate`: buchi sotto 1 s uniti, tratti sotto 0,3 s scartati, 0,25 s di margine) e li passa a faster-whisper come `clip_timestamps`, così ogni tratto è decodificato a sé e dove nessuno canta non si trascrive nulla. Scarta poi i segmenti con frasi fatte di Whisper («Thank you.», «We'll be right back.», «Music») o con decodifica fallita (logprob media < -1), le parole con probabilità < 0,3 e quelle sopra soglia per meno di un quarto della durata. Su Venus la trascrizione passa da 59 a 195 parole (dettagli in `docs/prove/2026-12-confronto-modelli.md`, «Correzione della trascrizione»).
6. Il ritmo si estende all'indietro **una sola volta** (`ritmo.estendi_indietro`) fino al primo inizio fra prima nota e prima parola; quel ritmo unico serve a `pulisci_accordi`, `componi_righe` e `quantizza` (dentro `spartito.musicxml`), così tutto condivide le stesse battute.
7. `tonalita.stima_tonalita` sugli accordi puliti e sulle note; si scrivono `song.json` e `melodia.musicxml`.

I WAV intermedi (`_mix.wav`, `base.wav`, `voce.wav`) si cancellano sempre alla fine, anche in caso di errore.
