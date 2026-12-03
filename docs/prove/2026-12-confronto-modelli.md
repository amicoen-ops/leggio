# Confronto dei modelli: prove su CPU e scelte

Data: 3 dicembre 2026. Task 1 del motore di Leggio. Questo e' un esperimento: il codice sta in `pc/prove/`
(`confronto.py` esegue i candidati, `analisi.py` calcola le misure). I risultati grezzi (stem, accordi `.lab`,
MIDI, CSV dei tempi) sono in `pc/prove/risultati/` e non vanno nel repository.

## Come e' stata fatta la prova

- Sei canzoni dell'utente (italiane e inglesi: Dove e quando, Da zero a cento, Imagination, Heart of Glass, Venus, Call Me),
  in `pc/prove/canzoni/` (mai nel repository). Confronto su un estratto di 60 secondi (da 1:00 a 2:00) di ogni canzone.
- Una sola canzone intera (Heart of Glass, 4:07) per il tempo "dall'inizio alla fine" con i modelli scelti.
- Macchina: container con 4 CPU, 15 GB di RAM, senza GPU. **I tempi per il PC dell'utente sono estrapolati, non misurati.**
- Non posso ascoltare. Ho usato misure oggettive indicate caso per caso, piu' il confronto con quello che so delle canzoni
  (accordi, tempo). Sono indizi, non un verdetto: l'ascolto dell'utente resta il giudizio finale.
- La rete passa da un proxy. Non ho aggirato nessun blocco.

## Cosa non e' stato possibile provare

| Cosa | Esito |
|---|---|
| Pesi Whisper (`large-v3-turbo`, `small`) | **Rifiutato dal proxy: `huggingface.co`** (403, "no rule or network setting allows this host"). Anche il tentativo di scaricarli da altri host e' stato negato dal sistema di permessi, quindi non e' stato ritentato. |
| Testo con tempi per parola (faster-whisper) | Non misurato. Le scelte sotto si basano sulla documentazione, non su una prova. |
| Controllo dell'allineamento con stable-ts | Libreria installata (`stable-ts 2.19.1`) ma senza pesi Whisper non si puo' eseguire. Non verificato. |
| Tempo del testo sulla canzone intera | Non misurato (stima nel testo sotto). |

Tutto il resto (separazione, ritmo, accordi, altezza della voce) e' stato eseguito.

## Tempi su CPU (container 4 core)

"x" e' il rapporto tra tempo di calcolo e durata dell'audio: 0,5x vuol dire che 60 s di audio richiedono 30 s.

| Passo | Candidato | Tempo su 60 s | x | Note |
|---|---|---|---|---|
| Separazione | htdemucs | 45-57 s | 0,84 (0,74-0,96) | 6 canzoni |
| Separazione | Mel-Band RoFormer (`vocals_mel_band_roformer`, sovrapposizione 2) | 216-290 s | 4,0 (3,6-4,8) | 6 canzoni |
| Separazione | BS-RoFormer (`model_bs_roformer_ep_317`, sovrapposizione 2) | 731 s | 12,2 | 1 canzone, **scartato: troppo lento** |
| Separazione | BS-RoFormer (sovrapposizione predefinita 4) | 1306 s | 21,8 | 1 canzone, **scartato** |
| Ritmo | madmom DBN (battiti + primo movimento) | 5,5 s | 0,09 | 6 canzoni |
| Ritmo | librosa `beat_track` | circa 0,1-25 s | 0,07 | solo battiti, niente battute |
| Accordi | BTC large_voca (170 accordi) | 0,3-0,5 s | 0,01 | 12 prove (mix e base) |
| Accordi | madmom CNN+CRF | 15 s | 0,25 | 12 prove |
| Accordi | Chordino (`chord-extractor`) | 0,6-1,3 s | 0,01-0,02 | 12 prove |
| Altezza voce | RMVPE | 2,3-2,6 s (28 s la prima volta: avvio) | 0,04 | 6 canzoni |
| Altezza voce | torchcrepe `full` (decodifica Viterbi) | 71-77 s | 1,22 | 6 canzoni |
| Testo | faster-whisper large-v3-turbo int8 / small int8 | non misurato | stima 0,5-1,0x / 0,2-0,4x | stima da documentazione su 4 core, da verificare |

Caricamento dei modelli (una volta per avvio): 2-4 s per i RoFormer, meno di 1 s per htdemucs.

### Canzone intera (Heart of Glass, 247,6 s) con le scelte finali

| Passo | Modello | Secondi | x |
|---|---|---|---|
| Separazione alta | Mel-Band RoFormer, sovrapposizione 2 | 983 | 3,97 |
| Separazione veloce (alternativa) | htdemucs | 183 | 0,74 |
| Ritmo | madmom DBN | 22,8 | 0,09 |
| Accordi | BTC large_voca | 1,3-1,6 | 0,01 |
| Altezza voce | RMVPE | 12,5 | 0,05 |
| Testo | faster-whisper (non misurato) | stima 120-250 | stima 0,5-1,0 |
| **Totale con separazione alta** | | circa 1020 s (17 min) senza testo; circa 19-21 min con testo stimato | |
| **Totale con separazione veloce** | | circa 220 s (3,7 min) senza testo; circa 6-8 min con testo stimato | |

Estrapolazione al PC dell'utente (ipotesi, non misura): un portatile o desktop moderno con 8 o piu' core
dovrebbe essere 1,5-3 volte piu' veloce di questo container; con una scheda video Nvidia la separazione alta
scende di un ordine di grandezza. Il tempo reale va misurato sul PC dell'utente al Task 3.

## Giudizio per passo

### Separazione voce / base

Misure su 6 canzoni (`pc/prove/risultati/analisi_separazione*.csv`):

- Fuga di strumenti nella voce, cioe' energia della traccia "voce" nei passaggi in cui tutti i modelli concordano che nessuno canta
  (in dB rispetto al mix, piu' basso e' meglio): Mel-Band RoFormer **-88 dB** in media, htdemucs **-38 dB**.
  Il RoFormer produce quasi silenzio vero negli strumentali; htdemucs lascia passare batteria e chitarre a un livello
  ancora udibile (su Da zero a cento: -33 contro -28 dB, il caso piu' difficile per entrambi).
- Sul solo confronto tra RoFormer: BS-RoFormer (2 canzoni) non e' migliore del Mel-Band (-76 contro -88 dB su Dove e quando;
  -100 contro -103 dB su Call Me) e costa 3-5 volte di piu' in tempo. Quindi nessun motivo per tenerlo.
- La voce separata e' l'ingresso di testo e altezza: meno fuga strumentale significa meno note e parole inventate.

Scelta: **Mel-Band RoFormer** per la separazione alta, **htdemucs** per quella veloce (anteprima, controllo rapido).

### Ritmo (battiti e battute)

madmom DBN, battiti a 3 o 4 per battuta, sulla base separata. Tempo stimato contro quello che conosco:
Heart of Glass 115 bpm (reale circa 115-116), Call Me 143 bpm (reale circa 143), Venus 125 (reale circa 120-125), Dove e quando 125,
Imagination 107. Su Da zero a cento madmom da' 182 bpm, il doppio del battito che sente librosa (92): e' il solito errore
di "tempo doppio", da correggere nel Task 4 (se il tempo e' sopra 160 bpm, dimezzarlo).
librosa da' solo i battiti, non l'inizio della battuta, e non basta. madmom e' piu' veloce di quanto serva (0,09x).

Attenzione: madmom 0.16.1 con numpy 2 e Python 3.11 non funziona senza correzioni (vedi Scelte, "Ritmo").
Inoltre i modelli di madmom hanno licenza **CC BY-NC-SA (solo uso non commerciale)**: va bene per un progetto personale,
da riconsiderare se Leggio diventa un prodotto a pagamento.

### Accordi

Candidati: BTC (ISMIR 2019, modello `large_voca`), madmom CNN+CRF, Chordino. Ognuno su mix originale e su base separata.
Misure: `analisi_accordi.csv` (quota di accordi della tonalita' stimata) e `analisi_accordi_accordo.csv` (accordo uguale tra candidati).

- Accordo uguale tra BTC e BTC su base separata contro mix: 90-99%. Anche gli altri candidati cambiano poco tra mix e base,
  quindi separare prima non aiuta gli accordi e si puo' usare il mix (cosi' gli accordi non aspettano la separazione).
- Heart of Glass: tutti e tre danno A, F#, B, E, C#m, E, A, E, A... (progressione plausibile in E maggiore); BTC-madmom 92-95% di accordo.
- Venus: BTC e madmom danno la progressione Em-A (con 7a per BTC), che e' il giro noto del brano; **Chordino invece produce accordi
  fuori tonalita' (C, B, E, Am6, Gmaj7)** e concorda con gli altri solo al 35-40%.
- Call Me: BTC e madmom concordano e danno Bb, D, G, A, F, Dm (giro plausibile in Re minore); Chordino e' simile ma con sporcizia (C6, Gm7, G7).
- Quota di accordi nella tonalita' stimata: BTC 27-100% (media 54%), madmom 25-100% (50%), Chordino 22-100% (47%). Sono numeri bassi dove la
  tonalita' stimata e' sbagliata (Da zero a cento) o il brano ha accordi presi in prestito: vale come confronto fra candidati, non come voto assoluto.
- Velocita': BTC 0,01x, Chordino 0,01x, madmom 0,25x.
- Licenza: BTC e' MIT; madmom e' non commerciale; Chordino e' GPL. 

Scelta: **BTC large_voca** (il migliore o alla pari su quasi tutte le canzoni, il piu' veloce, licenza libera), con madmom CNN+CRF come
secondo parere se serve.

### Altezza della voce

RMVPE contro torchcrepe `full` sulla voce separata dal Mel-Band RoFormer (`analisi_voce.csv`).

- Accordo fra i due (stessa nota entro 50 centesimi) dove entrambi sentono voce: 79-93%. Differenza di ottava tra i due: 0-9%.
- Salti di ottava ogni 1000 passi da 10 ms: RMVPE 0-13, torchcrepe 0 (con decodifica Viterbi che lo leviga). Dove i due divergono di ottava,
  RMVPE e' piu' vicino alla nota circostante in 123 casi su 145 su Heart of Glass, 230 su 430 su Da zero a cento (pari),
  mai su Dove e quando (0 su 60): quindi **RMVPE sbaglia ottava ogni tanto e serve una pulizia** (mediana sulle note, correzione di ottava) nel Task 5.
- Velocita': RMVPE 0,04x contro 1,22x di torchcrepe: 30 volte piu' veloce. Su una canzone intera di 4 minuti: 12 s contro oltre 5 minuti.
- RMVPE e' nato per la voce cantata anche con accompagnamento; torchcrepe e' generico.

Scelta: **RMVPE** per la velocita' e per il tipo di segnale; torchcrepe resta come riserva se la pulizia delle ottave non basta.

### Testo (non provato)

Scelta provvisoria da verificare appena `huggingface.co` sara' raggiungibile: `faster-whisper` con `large-v3-turbo` in int8.
Motivi (dalla documentazione): e' molto piu' accurato di `small` sul canto e supporta l'italiano; int8 su CPU lo rende usabile.
`small` int8 e' il ripiego se il turbo e' troppo lento sul PC dell'utente. **Non e' stata misurata ne' la qualita' ne' la velocita'.**
Le prove di riferimento da fare appena i pesi sono disponibili: prime righe di Dove e quando e di Heart of Glass, tempi per parola crescenti
e dentro i passaggi cantati, tempo sulla canzone intera.

### Allineamento del testo incollato (non provato)

`stable-ts` (`stable_whisper`), funzione `model.align(audio, testo, language=...)`, che usa lo stesso modello Whisper. Installato e importabile,
ma non eseguito per mancanza dei pesi (vedi sopra).

## Modelli e dove stanno i pesi

I pesi vivono in `pc/modelli/` (ignorata da git). L'installer Windows li dovra' scaricare. Origini note:

| Peso | File in `pc/modelli/` | Come/dove si scarica |
|---|---|---|
| Mel-Band RoFormer voce | `separatori/vocals_mel_band_roformer.ckpt` + `.yaml` | scaricato da `audio-separator` (host `github.com`, release `TRvlvr/model_repo` e `nomadkaraoke/python-audio-separator`); raggiungibile |
| htdemucs | `separatori/955717e8-8726e21a.th` + `htdemucs.yaml` | idem tramite `audio-separator`; raggiungibile |
| BTC | `btc_model_large_voca.pt` (12 MB), `btc_model.pt` | repository `jayg996/BTC-ISMIR19` (cartella `test/`), host `github.com`; raggiungibile. L'origine esatta non e' stata annotata durante il lavoro, da riconfermare |
| RMVPE | `rmvpe.pt` (368 MB) | origine non annotata; la stessa rete e' pubblicata come `rmvpe.onnx` su `github.com/NewComer00/rmvpe-onnx` (release v0.2.0, raggiungibile) e come `rmvpe.pt` su `huggingface.co/lj1995/VoiceConversionWebUI` (**rifiutato dal proxy**). Da riconfermare al Task 5 |
| Whisper large-v3-turbo / small | `whisper/` (non scaricati) | `huggingface.co` (**rifiutato dal proxy**) |

Host raggiungibili: `pypi.org`, `github.com`. Rifiutato: `huggingface.co`.

I codici di BTC e RMVPE (solo inferenza) sono copiati in `pc/leggio/vendor/btc/` e `pc/leggio/vendor/rmvpe/` dai repository originali.

## Scelte

Installazione di base (dalla cartella `pc/`, Python 3.11): `python -m venv .venv && .venv/bin/pip install -e ".[dev]"`
(per eseguire anche la prova: `-e ".[dev,prova]"`). Versioni installate e provate: torch 2.15.0, torchaudio 2.11.1, numpy 2.4.6,
librosa 0.11.0. `madmom` va installato dopo `Cython` e `numpy` (si compila): `pip install Cython numpy && pip install madmom==0.16.1 --no-build-isolation`.

| Passo | Pacchetto + versione | Modello | Installazione | Chiamata |
|---|---|---|---|---|
| Separazione alta | `audio-separator[cpu]==0.49.1` | `vocals_mel_band_roformer.ckpt` | `pip install "audio-separator[cpu]==0.49.1"` | `s = Separator(output_dir=d, output_format="WAV", model_file_dir="pc/modelli/separatori", mdxc_params={"segment_size": 256, "override_model_segment_size": False, "batch_size": 1, "overlap": 2, "pitch_shift": 0}); s.load_model("vocals_mel_band_roformer.ckpt"); s.separate(wav)` (da' `*_(vocals)_*.wav` e `*_(other)_*.wav`; cercare "(vocals)" in minuscolo) |
| Separazione veloce | `audio-separator[cpu]==0.49.1` | `htdemucs.yaml` (htdemucs, `955717e8`) | idem | `s = Separator(output_dir=d, output_format="WAV", model_file_dir="pc/modelli/separatori"); s.load_model("htdemucs.yaml"); s.separate(wav)` (stem: vocals, drums, bass, other; base = somma dei non vocals) |
| Ritmo / beat | `madmom==0.16.1` | `RNNDownBeatProcessor` + `DBNDownBeatTrackingProcessor` (modelli inclusi nel pacchetto) | vedi sopra, con le correzioni per Python 3.11 e numpy 2 (alias `collections.*`, `np.float/int/bool/object`) | `act = RNNDownBeatProcessor()(wav); b = DBNDownBeatTrackingProcessor(beats_per_bar=[3,4], fps=100)` e poi la funzione `_dbn_numpy2(b, act)` di `pc/prove/confronto.py` (il metodo originale rompe con numpy 2); risultato: matrice `(tempo in s, numero del battito nella battuta)` |
| Accordi | codice BTC in `pc/leggio/vendor/btc/` (da `jayg996/BTC-ISMIR19`, MIT), PyTorch | `btc_model_large_voca.pt` (170 accordi, `num_chords=170`, `large_voca=True`) | nessuna (solo torch) | funzione `accordi_btc` di `pc/prove/confronto.py`: `audio_file_to_features` -> normalizza con `mean`/`std` del checkpoint -> blocchi di `timestep` -> `m.self_attn_layers` + `m.output_layer`; fa i `.lab` `inizio fine simbolo`. Usare il mix originale (basta e non aspetta la separazione) |
| Altezza voce | codice RMVPE in `pc/leggio/vendor/rmvpe/` (da `yxlllc/RMVPE`) | `rmvpe.pt` | nessuna (solo torch) | `RMVPE(str(modelli/"rmvpe.pt"), hop_length=160).infer_from_audio(y16k, sample_rate=16000, device="cpu", thred=0.03)` su audio mono a 16 kHz della voce separata; restituisce f0 in Hz ogni 10 ms (0 = non cantato). Poi pulizia di ottava e segmentazione in note (Task 5) |
| Testo (provvisorio, non verificato) | `faster-whisper==1.2.1` | `large-v3-turbo`, int8 (ripiego `small`) | `pip install faster-whisper==1.2.1` | `WhisperModel("large-v3-turbo", device="cpu", compute_type="int8", cpu_threads=4, download_root="pc/modelli/whisper").transcribe(voce, word_timestamps=True, vad_filter=True, beam_size=5)` |
| Allineamento testo incollato (provvisorio, non verificato) | `stable-ts==2.19.1` | stesso Whisper | `pip install stable-ts==2.19.1` | `model.align(voce, testo_incollato, language="it")` con `model = stable_whisper.load_faster_whisper("large-v3-turbo", device="cpu", compute_type="int8")` |

Note per i task successivi:
- Gli accordi si calcolano sul mix; ritmo e altezza voce su base e voce separate dal Mel-Band RoFormer (qualita' alta) o da htdemucs (veloce).
- Il Task 4 deve correggere il tempo doppio (caso Da zero a cento) e usare le battute con numerazione dall'inizio.
- Il Task 5 deve includere la pulizia delle ottave dell'altezza voce.
- Il Task 6 e' il primo a poter provare Whisper: serve prima che `huggingface.co` sia raggiungibile (o che l'utente porti i pesi in `pc/modelli/whisper/`).
- `pyproject.toml`: `testpaths = ["tests"]` e' relativo alla cartella `pc/` dove sta il file; da `pc/` equivale a `pc/tests`. Marker `modelli` definito.
