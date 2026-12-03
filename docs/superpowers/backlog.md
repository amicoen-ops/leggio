# Leggio — cose rimandate

Raccolte alla chiusura del piano 1 (motore). In ordine di priorità.

## Prossimi

- **Mixer** (richiesta dell'utente): togliere il sax e abbassare i cori.
  Prova su un brano con il sax (2026-12-03):
  - solista/cori con `mel_band_roformer_karaoke_aufr33_viperx` (separato dalla voce già estratta);
  - sax/resto con `17_HP-Wind_Inst-UVR` sulla base.
  La traccia "sax" era attiva solo in circa 21 s su 195: il modello dei legni ne prende poco.
  Si aspetta il giudizio dell'utente all'ascolto. Usare sempre `overlap 2` (con `overlap 8` è circa 4 volte più lento).
- **Testo LRCLIB non sincronizzato**: oggi viene allineato senza controllo. Va aggiunta una protezione
  (scartarlo se la probabilità mediana delle parole è sotto circa 0,3 o se le parole sono quasi tutte sotto i 50 ms)
  e in quel caso ricadere su Whisper.
- **Whisper per i brani dell'utente** (non trovabili online): migliorare la trascrizione
  (riconoscimento in italiano, correzione a mano prima di salvare).
  Costo noto: il filtro logprob agisce su un'intera finestra, ma nella misura non ha scartato parole vere.

## Piano 2 (server e interfaccia)

- Cartella parziale lasciata quando l'elaborazione fallisce.
- Avanzamento dentro il passo del testo (fino a circa 340 s senza aggiornamenti).
- "Sincronizzato" ricavato da `testo.lrc` sul disco invece che dalla `Song`.
- `estendi_indietro` può dare tempi di battito negativi (documentato).

## Minori

- **Shim ffmpeg**:
  - il file temporaneo ha un nome fisso;
  - `os.replace` fallisce su un exe in uso;
  - il controllo guarda solo la dimensione;
  - la fixture `test_pipeline` non isola `assicura_ffmpeg`.
- **Accordi**: un accordo nel beat che segue la fine viene spostato sull'ultima unità.
- **Spartito 6/8**: una minima che parte dallo 0 attraversa 1,5.
- **Heart of Glass**: la tonalità esce Do# minore invece di Mi maggiore (cambia solo il nome, l'armatura è la stessa).
- **Separazione "alta"**: il guadagno d'ingresso 0,5 non è stato verificato su audio reale.
- **Allineamento**: quello in italiano è provato solo su due canzoni.
- **Licenza RMVPE**: il codice non ha licenza. L'utente ha scelto di lasciarlo così (vedi `THIRD_PARTY.md`).

## Dal mixer (revisione finale, 2026-12-03)

- Se una nuova versione di audio-separator rinomina gli stem, `_separa_pezzo` dà `RuntimeError` ("Errore imprevisto"): trasformarlo in `ErroreLeggio` con un suggerimento sulla versione.
- In qualità veloce la barra dà il 35% a "Separo la voce" e salta subito il 22% dei cori: si potrebbero ripesare i passi per qualità.
- Su Venus il modello karaoke mette la voce principale nei cori: con i cori al 30% la cantante resta udibile. Valutare all'ascolto un altro modello o un volume predefinito diverso.

## Dall'interfaccia (piano 2, revisione finale, 2026-12-03)

- Accordi: in Do un Si bemolle viene scritto «A#» invece di «Bb» (`pipeline.scrivi_nella_tonalita` / `armonia`): da correggere subito dopo il piano 2.
- Telefono in orizzontale: una riga molto lunga (più di circa 12 parole) va a capo e può coprire in parte la riga prima o dopo.
- Non provato su dispositivi veri (Android Chrome, iPad Safari): barre del browser, aree sicure, schermo acceso con il video su HTTP, latenza Bluetooth (`ctx.outputLatency` non usata).
- Lettore: mentre carica una nuova canzone tiene in memoria anche la vecchia; uscire durante lo scaricamento non annulla i download; 4 tracce di 4 minuti occupano circa 370 MB (telefoni vecchi).
- Riga strumentale subito dopo un'altra riga strumentale: la seconda ha durata zero (dividere lo spazio).
- `mixer.json` scritto senza file temporaneo; muto non salvato.
- Server: il limite di 200 MB si controlla solo dopo che Starlette ha ricevuto tutto il file; song.json rovinato dà errore 500 nel dettaglio.
- Polling: se il primo controllo dopo un caricamento fallisce, l'aggiornamento non parte.
- Test: playwright non è in un extra di pyproject; l'e2e usa attese fisse.
