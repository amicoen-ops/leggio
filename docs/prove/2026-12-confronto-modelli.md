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
| Pesi Whisper (`large-v3-turbo`, `small`) | **Non scaricabili.** Prima del giro di correzioni `huggingface.co` era rifiutato (403). Nel secondo giro `huggingface.co` risponde 200 (pagine e API), ma i **file dei pesi** passano da altri host che il proxy rifiuta: `us.aws.cdn.hf.co` (rete di distribuzione, via `curl`) e `cas-server.xethub.hf.co` (download Xet di `huggingface_hub`); anche con `HF_HUB_DISABLE_XET=1` il proxy risponde "403 Forbidden (agent proxy: no rule or network setting allows this host)". Non e' stato aggirato nulla. |
| Testo con tempi per parola (faster-whisper) | **Non misurato** (qualita', tempi, allucinazioni). Le scelte restano provvisorie e basate sulla documentazione. |
| Controllo dell'allineamento con stable-ts | Libreria installata e importabile (verificato in venv pulito), ma senza pesi Whisper non si puo' eseguire. **Non verificato.** |
| Tempo del testo sulla canzone intera | Non misurato. Stima 0,5-1,0x (turbo int8) su 4 core, da documentazione. |

Per chiudere queste righe serve che il proxy autorizzi `us.aws.cdn.hf.co` e `cas-server.xethub.hf.co` (oppure che i file
`model.bin`, `config.json`, `tokenizer.json`, `vocabulary.*` di `mobiuslabsgmbh/faster-whisper-large-v3-turbo` e
`Systran/faster-whisper-small` siano messi a mano in `pc/modelli/whisper/`). Lo script e' pronto:
`pc/.venv/bin/python prove/confronto.py prove/canzoni --fasi testo`.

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
| **Totale con separazione alta** | | circa 1020 s (17 min) senza testo; circa 19-21 min con il testo (**stima**: il testo non e' stato misurato per i pesi non scaricabili) | |
| **Totale con separazione veloce** | | circa 220 s (3,7 min) senza testo; circa 6-8 min con testo stimato | |

Estrapolazione al PC dell'utente (ipotesi, non misura): un portatile o desktop moderno con 8 o piu' core
dovrebbe essere 1,5-3 volte piu' veloce di questo container; con una scheda video Nvidia la separazione alta
scende di un ordine di grandezza. Il tempo reale va misurato sul PC dell'utente al Task 3.

## Giudizio per passo

### Separazione voce / base

Misure su 6 canzoni (`pc/prove/risultati/analisi_separazione*.csv`, script `pc/prove/analisi.py sep`). Tutte sono **proxy**, non ascolto:

- **Fuga di strumenti nella voce**: livello della traccia voce, in dB rispetto al mix, nei passaggi in cui tutti i modelli danno voce
  debole (< -25 dB). I livelli sono limitati a -60 dB (sotto e' silenzio digitale; nella prima versione il pavimento era -180 dB e la media
  "-88 dB" misurava soprattutto quello). Media su 6 canzoni: Mel-Band RoFormer **-47 dB** (mediana -51), htdemucs **-38 dB** (mediana -38).
  Il RoFormer produce silenzio vero (a -60 dB) nel 32-76% di quei fotogrammi su 4 canzoni su 6; htdemucs mai. Sulle altre due
  (Dove e quando, Heart of Glass) i due sono alla pari (-49 contro -49 dB; -54 contro -56 dB). Il caso peggiore per entrambi
  e' Da zero a cento (-33 contro -28 dB).
- **Perdita di voce** (recupero): nei passaggi cantati, energia della voce in banda 200-4000 Hz rispetto al migliore dei modelli
  provati sulla stessa canzone (0 dB = non perde niente). Mel-Band RoFormer -0,5 dB, htdemucs -0,3 dB: **differenza sotto 1 dB**,
  cioe' nessuno dei due perde voce in modo evidente in questo proxy; htdemucs e' leggermente meglio, il RoFormer perde di piu' su Heart of Glass (-0,9) e Venus (-0,8).
- **Voce rimasta nella base**: nei passaggi cantati, quota di energia (200-4000 Hz) che finisce nella base invece che nella voce:
  RoFormer -6,1 dB, htdemucs -6,6 dB. Differenza di mezzo dB; il numero dipende anche dagli strumenti, quindi vale solo come confronto
  fra modelli sulla stessa canzone. Non dice quale dei due lascia meno voce nella base.
- Il RoFormer produce la base come differenza esatta (mix meno voce: SNR di ricostruzione 75 dB sulle prime tre canzoni); htdemucs somma stem separati (circa 30 dB).
- BS-RoFormer (provato su 1-2 canzoni) non e' piu' pulito del Mel-Band (-50 contro -49 dB) e costa 3-5 volte di piu' in tempo.

**Cosa e' stato misurato e cosa no**: si e' misurata la fuga di strumenti nella voce (bene) e, in modo grossolano, la perdita di voce
e la voce rimasta nella base (indizio, sotto 1 dB di differenza). **Non** si sono misurati artefatti, qualita' percepita, sibilanti e cori
(non si puo' ascoltare, e non c'e' un riferimento "voce pulita" delle canzoni). La scelta si basa quindi su: base piu' pulita nelle pause
strumentali (meglio per testo e altezza), perdita di voce non distinguibile, e su cio' che la letteratura riporta (RoFormer migliore di htdemucs sulla voce).
Va confermata ascoltando i file in `pc/prove/risultati/<canzone>/sep_*_voce.wav`.

**Obiettivo dei 10 minuti**: il Mel-Band RoFormer **non lo raggiunge**: 983 s (16,4 minuti) per una canzone di 4 minuti su questo container.
Per la specifica ("se non si raggiunge, si sacrifica prima il tempo, non la qualita'") il RoFormer resta comunque il modello **predefinito**
("alta", modo standard); htdemucs e' l'opzione "veloce" (3 minuti per la stessa canzone). Sul PC dell'utente il tempo potrebbe scendere
(si veda la stima piu' sotto) ma non e' garantito.

Scelta: **Mel-Band RoFormer** per la separazione alta (predefinita), **htdemucs** per quella veloce.

### Ritmo (battiti e battute)

madmom DBN, battiti a 3 o 4 per battuta, sulla base separata. Tempo stimato contro quello che conosco:
Heart of Glass 115 bpm (reale circa 115-116), Call Me 143 bpm (reale circa 143), Venus 125 (reale circa 120-125), Dove e quando 125,
Imagination 107. Su Da zero a cento madmom da' 182 bpm, il doppio del battito che sente librosa (92): e' il solito errore
di "tempo doppio", da correggere nel Task 4 (se il tempo e' sopra 160 bpm, dimezzarlo).
librosa da' solo i battiti, non l'inizio della battuta, e non basta. madmom e' piu' veloce di quanto serva (0,09x).

Versione di madmom: la 0.16.1 di PyPI non funziona con Python 3.11 + numpy 2 senza correzioni (alias rimossi e un errore in
`DBNDownBeatTrackingProcessor`). Il ramo principale su GitHub (`0.17.dev0`, commit `27f032e8`) funziona **senza correzioni**: provato in un
venv pulito, stesso risultato (115,4 bpm su Heart of Glass). Si sceglie quello; le correzioni per la 0.16.1 restano in `pc/leggio/compat.py` come ripiego.
Rischio Windows: madmom non ha ruote (wheel) gia' compilate su PyPI e si compila con Cython; su Windows servono gli
"Build Tools per Visual Studio" (compilatore MSVC). Non e' stato possibile provare su Windows. Ripieghi: compilare la ruota una volta
in CI/su una macchina con MSVC e distribuirla con l'installer; oppure, se non si riesce, librosa `beat_track` (nessuna battuta) e battute assunte da 4.
I modelli di madmom hanno licenza **CC BY-NC-SA (solo uso non commerciale)**: va bene per un progetto personale, da riconsiderare se Leggio diventa a pagamento.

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

Scelta provvisoria da verificare appena i file dei pesi saranno scaricabili (vedi sopra): `faster-whisper` con `large-v3-turbo` in int8.
Motivi (dalla documentazione): e' molto piu' accurato di `small` sul canto e supporta l'italiano; int8 su CPU lo rende usabile.
`small` int8 e' il ripiego se il turbo e' troppo lento sul PC dell'utente. **Non e' stata misurata ne' la qualita' ne' la velocita'.**
Le prove di riferimento da fare appena i pesi sono disponibili: prime righe di Dove e quando e di Heart of Glass, tempi per parola crescenti
e dentro i passaggi cantati, tempo sulla canzone intera.

### Allineamento del testo incollato (non provato)

`stable-ts` (`stable_whisper`), funzione `model.align(audio, testo, language=...)`, che usa lo stesso modello Whisper. Installato e importabile,
ma non eseguito per mancanza dei pesi (vedi sopra).

## Modelli e dove stanno i pesi

I pesi vivono in `pc/modelli/` (ignorata da git). L'installer Windows li dovra' scaricare e controllare con lo sha256. Verificati in questo giro
(scaricati di nuovo e confrontati con i file in uso, tranne dove scritto):

| Peso | File in `pc/modelli/` | URL | sha256 | Licenza |
|---|---|---|---|---|
| Mel-Band RoFormer voce (Kimberley Jensen), 913 MB | `separatori/vocals_mel_band_roformer.ckpt` | `https://github.com/nomadkaraoke/python-audio-separator/releases/download/model-configs/vocals_mel_band_roformer.ckpt` (HEAD 200, 913106900 byte; la copia "ufficiale" `TRvlvr/model_repo` da' 404). Lo scarica `audio-separator` da solo | `87201f4d31afb5bc79993230fc49446918425574db48c01c405e44f365c7559e` (coincide con `model-checksums.json` di audio-separator) | MIT (scheda `KimberleyJSN/melbandroformer` su Hugging Face) |
| Configurazione del precedente | `separatori/vocals_mel_band_roformer.yaml` | stessa cartella di release (`.../model-configs/vocals_mel_band_roformer.yaml`) | `b958b29c8f7195f0d86bee6759a33980db675c4ecaf2fcaa80fa125828e6cd38` | idem |
| htdemucs | `separatori/955717e8-8726e21a.th` + `htdemucs.yaml` | scaricato da `audio-separator` (Demucs/Meta, host `dl.fbaipublicfiles.com` o i mirror `github.com` di audio-separator; non ricontrollato) | `.th`: `8726e21a993978c7ba086d3872e7608d7d5bfca646ca4aca459ffda844faa8b4`; yaml: `239c445d0b14454d541ad8bd9bb271c9e536d267e8a4625208744cbb2e7bb66c` | MIT (Demucs) |
| BTC large_voca (12 MB) | `btc_model_large_voca.pt` | `https://raw.githubusercontent.com/jayg996/BTC-ISMIR19/master/test/btc_model_large_voca.pt` (riscaricato: identico) | `1673d23f8f9a55ae7f9e8b80a51da616debb22675b8d8b67ea6ce0ef37b0ab51` | MIT (repo `jayg996/BTC-ISMIR19`) |
| BTC base (non scelto) | `btc_model.pt` | `https://raw.githubusercontent.com/jayg996/BTC-ISMIR19/master/test/btc_model.pt` (identico) | `71c2c5db17e8c43b8a9a9da5db36ef2d667158c07a214eba16344c154c00bf54` | MIT |
| RMVPE (368 MB) | `rmvpe.pt` | `https://github.com/yxlllc/RMVPE/releases/download/230917/rmvpe.zip` (340 MB, sha256 dello zip `54ae40d9c066d998b94574f6ef0deea19ed1565bd655b3f0d9b1ad612fb5309c`); dentro c'e' `model.pt`, da rinominare `rmvpe.pt`. Verificato: estratto, e' identico al file in uso | `19dc1809cf4cdb0a18db93441816bc327e14e5644b72eeaae5220560c6736fe2` | **Il repository `yxlllc/RMVPE` non ha nessun file di licenza** (clonato e controllato). Una copia (diversa, 181 MB, sha256 `6d62215f4306e3ca278246188607209f09af3dc77ed4232efdd069798c4ec193`) e' su `huggingface.co/lj1995/VoiceConversionWebUI/resolve/main/rmvpe.pt` con licenza MIT dichiarata dal progetto RVC, ma il file di pesi non si scarica (host dei file rifiutato); il formato di quella copia non e' stato controllato. **Rischio di licenza da segnalare**: per uso personale va bene, per ridistribuire nell'installer serve decidere. |
| Whisper large-v3-turbo / small | `whisper/` (non scaricati) | Hugging Face `mobiuslabsgmbh/faster-whisper-large-v3-turbo`, `Systran/faster-whisper-small` (scheda: MIT per small); file dei pesi **rifiutati dal proxy** (`us.aws.cdn.hf.co`, `cas-server.xethub.hf.co`) | non noto | MIT (small); turbo: scheda non leggibile |

Host raggiungibili: `pypi.org`, `github.com`, `raw.githubusercontent.com`, pagine e API di `huggingface.co`. Rifiutati: `us.aws.cdn.hf.co`, `cas-server.xethub.hf.co`.

Codice copiato (solo inferenza): `pc/leggio/vendor/btc/` (da `jayg996/BTC-ISMIR19`, MIT; tolti i file di valutazione, il log e le parti `__main__`;
corretti gli alias numpy rimossi) e `pc/leggio/vendor/rmvpe/` (da `yxlllc/RMVPE`, senza licenza dichiarata, vedi sopra).

## Scelte

### Installazione (testata in un venv NUOVO, Linux, Python 3.11)

```
python3.11 -m venv .venv            # Windows: py -3.11 -m venv .venv
.venv/bin/pip install Cython numpy "setuptools<81" wheel       # Windows: .venv\Scripts\pip install ...
.venv/bin/pip install --no-build-isolation -e ".[dev]"         # dalla cartella pc/; per la prova: ".[dev,prova]"
```

(Con `uv`: `uv venv --python 3.11 .venv` e `uv pip install --python .venv/bin/python ...` come sopra.) L'ordine conta: madmom si compila e ha bisogno
prima di Cython, numpy e `setuptools<81` (la 82 non ha piu' `pkg_resources`, che madmom importa). Su Windows madmom richiede i Build Tools di Visual Studio
(non provato). Con la configurazione Linux predefinita torch scarica anche i pacchetti CUDA (grandi); per solo CPU:
`pip install torch torchaudio --index-url https://download.pytorch.org/whl/cpu` prima del resto. Versioni provate: torch 2.15.0, torchaudio 2.11.1, numpy 2.4.6, librosa 0.11.0,
madmom 0.17.dev0 (commit `27f032e8947204902c675e5e341a3faf5dc86dae`). Verifica fatta: `python -I -c "import leggio, leggio.compat; from leggio.vendor.btc.riconosci import riconosci_accordi; from leggio.vendor.rmvpe import RMVPE; import faster_whisper, stable_whisper, audio_separator"` nel venv nuovo.

| Passo | Pacchetto + versione | Modello | Chiamata (una riga) |
|---|---|---|---|
| Separazione alta (predefinita) | `audio-separator[cpu]==0.49.1` | `vocals_mel_band_roformer.ckpt` | `s = Separator(output_dir=d, output_format="WAV", model_file_dir="pc/modelli/separatori", mdxc_params={"segment_size": 256, "override_model_segment_size": False, "batch_size": 1, "overlap": 2, "pitch_shift": 0}); s.load_model("vocals_mel_band_roformer.ckpt"); s.separate(wav)` (da' `*_(vocals)_*.wav` e `*_(other)_*.wav`; cercare "(vocals)" in minuscolo) |
| Separazione veloce | `audio-separator[cpu]==0.49.1` | `htdemucs.yaml` | `s = Separator(output_dir=d, output_format="WAV", model_file_dir="pc/modelli/separatori"); s.load_model("htdemucs.yaml"); s.separate(wav)` (stem: vocals, drums, bass, other; base = somma dei non vocals) |
| Ritmo / beat | `madmom @ git+https://github.com/CPJKU/madmom.git@27f032e8947204902c675e5e341a3faf5dc86dae` (0.17.dev0) | `RNNDownBeatProcessor` + `DBNDownBeatTrackingProcessor` (inclusi) | `from leggio.compat import battiti_madmom; b = battiti_madmom(wav)` -> matrice `(tempo in s, numero del battito nella battuta)`; funziona anche con madmom 0.16.1 (correzioni in `pc/leggio/compat.py`). Da correggere in Task 4: tempo doppio (>160 bpm: dimezzare) |
| Accordi | codice BTC in `pc/leggio/vendor/btc/` (MIT, solo torch/numpy/librosa/pyyaml) | `btc_model_large_voca.pt` (170 accordi) | `from leggio.vendor.btc.riconosci import riconosci_accordi; acc = riconosci_accordi(wav_mix, "pc/modelli/btc_model_large_voca.pt")` -> `[(inizio_s, fine_s, "C:min7")]` (passare `modello=carica_modello(pesi)` per non ricaricare). Provato in venv pulito: stesso risultato dei `.lab` della prova |
| Altezza voce | codice RMVPE in `pc/leggio/vendor/rmvpe/` | `rmvpe.pt` | `from leggio.vendor.rmvpe import RMVPE; f0 = RMVPE("pc/modelli/rmvpe.pt", hop_length=160).infer_from_audio(y16k, sample_rate=16000, device="cpu", thred=0.03)` con `y16k` mono 16 kHz della voce separata; f0 in Hz ogni 10 ms (0 = non cantato). Poi pulizia di ottava e note (Task 5) |
| Testo (**provvisorio, non verificato**) | `faster-whisper==1.2.1` | `large-v3-turbo`, int8 (ripiego `small`) | `WhisperModel("large-v3-turbo", device="cpu", compute_type="int8", cpu_threads=4, download_root="pc/modelli/whisper").transcribe(voce, word_timestamps=True, vad_filter=True, beam_size=5)` |
| Allineamento testo incollato (**provvisorio, non verificato**) | `stable-ts==2.19.1` | stesso Whisper | `stable_whisper.load_faster_whisper("large-v3-turbo", device="cpu", compute_type="int8").align(voce, testo_incollato, language="it")` |

Note per i task successivi:
- Accordi sul mix originale (nei confronti dava lo stesso risultato della base separata, 90-99% di accordo); ritmo e altezza voce sulla base e sulla voce separate.
- Task 4: tempo doppio (caso Da zero a cento) e numerazione delle battute.
- Task 5: pulizia delle ottave dell'altezza voce.
- Task 6: per primo deve provare Whisper; servono i pesi (vedi "Cosa non e' stato possibile provare").
- Il file `pc/prove/confronto.py` e' codice di prova, non di prodotto: i task non devono importarlo.
- `pyproject.toml`: `testpaths = ["tests"]` e' relativo a `pc/`; marker `modelli` definito.
