# Codice e modelli di terzi

Leggio usa librerie, codice copiato e pesi di modelli scritti da altri. Qui c'è
cosa, da dove viene e con quale licenza. I pesi dei modelli **non** sono nel
repository: stanno in `pc/modelli/` (ignorata da git); URL e sha256 sono in
`docs/prove/2026-12-confronto-modelli.md`, tabella dei pesi.

## Codice copiato nel repository

| Cosa | Dove | Origine | Licenza |
|---|---|---|---|
| BTC (Bi-directional Transformer for Chord recognition), solo inferenza | `pc/leggio/vendor/btc/` | [jayg996/BTC-ISMIR19](https://github.com/jayg996/BTC-ISMIR19) (Jonggwon Park, ISMIR 2019) | MIT, Copyright (c) 2019 Jonggwon Park: testo in `pc/leggio/vendor/btc/LICENSE` |
| BTC, modello con soli accordi maggiori e minori (`btc_model.pt`), convertito in ONNX con i pesi a 16 bit: riconosce gli accordi dal microfono nell'app | `app/ascolta/accordi.onnx` | [jayg996/BTC-ISMIR19](https://github.com/jayg996/BTC-ISMIR19) (Jonggwon Park, ISMIR 2019) | MIT: testo in `app/ascolta/LICENSE-btc` |
| ONNX Runtime Web 1.31.1: esegue il modello qui sopra nella WebView. Non è nel repository: lo copia `npm run prepara` da `node_modules`, e finisce nell'APK | `app/vendor/onnxruntime/` | pacchetto npm `onnxruntime-web` ([microsoft/onnxruntime](https://github.com/microsoft/onnxruntime)) | MIT, Copyright (c) Microsoft Corporation |
| SoundTouchJS 0.3.0 (`dist/soundtouch.js`, non modificato): SoundTouch per cambiare la velocità senza cambiare l'intonazione, usato dal lettore della pagina (AudioWorklet o ScriptProcessor) | `www/vendor/soundtouch/` | pacchetto npm `soundtouchjs` 0.3.0 ([cutterbl/SoundTouchJS](https://github.com/cutterbl/SoundTouchJS), porting JS di SoundTouch di Olli Parviainen) | LGPL-2.1: testo in `www/vendor/soundtouch/LICENSE`. Il file è servito così com'è, separato dal codice di Leggio, e si può sostituire con un'altra versione |
| lamejs 1.2.7 (`dist/lamejs.js`, non modificato): scrive gli MP3 nell'app. Non è nel repository: lo copia `npm run prepara` da `node_modules`, e finisce nell'APK | `app/vendor/lamejs/` | pacchetto npm `@breezystack/lamejs` ([shijinyu/lamejs](https://github.com/shijinyu/lamejs), porting JS di LAME) | LGPL-3.0: `LICENSE` accanto al file, che è servito separato dal codice di Leggio e si può sostituire |
| OpenSheetMusicDisplay 3.0.0 (`build/opensheetmusicdisplay.min.js`, non modificato): disegna lo spartito MusicXML con il cursore nella vista Suona; caricato con un `<script>` classico (è un file UMD) | `www/vendor/opensheetmusicdisplay/` | pacchetto npm `opensheetmusicdisplay` 3.0.0 ([opensheetmusicdisplay/opensheetmusicdisplay](https://github.com/opensheetmusicdisplay/opensheetmusicdisplay), PhonicScore) | BSD-3-Clause, Copyright 2019 PhonicScore: testo in `www/vendor/opensheetmusicdisplay/LICENSE`. Il file contiene anche VexFlow 1.2.93 (MIT, `LICENSE-vexflow`), typescript-collections 1.3.3 (MIT, `LICENSE-typescript-collections`) e JSZip 3.10.2 (MIT o GPLv3, avviso in `opensheetmusicdisplay.min.js.LICENSE.txt`) |
| RMVPE (altezza della voce), solo inferenza | `pc/leggio/vendor/rmvpe/` | [yxlllc/RMVPE](https://github.com/yxlllc/RMVPE) | **Nessuna licenza dichiarata**: il repository non ha un file di licenza (controllato il 2026-12-03). Vedi «Da decidere» qui sotto |

## Caratteri della pagina (copiati nel repository)

| Cosa | Dove | Origine | Licenza |
|---|---|---|---|
| Oxanium (latin, pesi 400 e 600, woff2) | `www/vendor/fonts/` | pacchetto npm `@fontsource/oxanium` 5.3.0 (progetto sevmeyer/oxanium) | SIL OFL 1.1: testo in `www/vendor/fonts/LICENSE-oxanium.txt` |
| Rajdhani (latin, pesi 400 e 600, woff2) | `www/vendor/fonts/` | pacchetto npm `@fontsource/rajdhani` 5.3.0 (Indian Type Foundry) | SIL OFL 1.1: testo in `www/vendor/fonts/LICENSE-rajdhani.txt` |

## Pesi dei modelli (scaricati a parte, in `pc/modelli/`)

| Modello | Usato per | Origine | Licenza |
|---|---|---|---|
| madmom (reti per battiti e battute) | ritmo | inclusi nel pacchetto madmom | **CC BY-NC-SA 4.0: solo uso non commerciale** (file `madmom/models/LICENSE`) |
| BTC large_voca (`btc_model_large_voca.pt`) | accordi | jayg996/BTC-ISMIR19 | MIT (come il codice) |
| RMVPE (`rmvpe.pt`, release `230917` di yxlllc/RMVPE) | melodia | yxlllc/RMVPE | **Nessuna licenza dichiarata** |
| Mel-Band RoFormer voce (`vocals_mel_band_roformer.ckpt`, Kimberley Jensen) | separazione, qualità alta | release `model-configs` di nomadkaraoke/python-audio-separator | MIT secondo la scheda `KimberleyJSN/melbandroformer` su Hugging Face |
| htdemucs (`955717e8-8726e21a.th`, Meta) | separazione, qualità veloce | Demucs (facebookresearch/demucs), scaricato da audio-separator | MIT (licenza del progetto Demucs; l'URL del peso non è stato verificato da qui) |
| Whisper large-v3-turbo (conversione per faster-whisper) | testo | `mobiuslabsgmbh/faster-whisper-large-v3-turbo` su Hugging Face (modello OpenAI) | MIT |

## Librerie (installate con pip, non copiate)

| Libreria | Usata per | Licenza |
|---|---|---|
| madmom (codice) | ritmo | BSD (i modelli inclusi: CC BY-NC-SA 4.0, vedi sopra) |
| audio-separator | separazione | MIT |
| faster-whisper, CTranslate2 | trascrizione | MIT |
| openai-whisper (dipendenza di stable-ts) | trascrizione | MIT |
| stable-ts | allineamento del testo | MIT |
| pydub (dipendenza di audio-separator) | scrittura audio | MIT |
| imageio-ffmpeg | ffmpeg incluso | BSD-2-Clause per il pacchetto; il programma ffmpeg che contiene è compilato con `--enable-gpl --enable-version3`, quindi GPL v3. Leggio lo usa come programma esterno e non lo copia nel repository (`audio.assicura_ffmpeg` lo collega in una cartella di appoggio del PC) |
| music21 | spartito | BSD-3-Clause |
| torch, torchaudio, numpy, scipy, librosa, soundfile, pyyaml | calcolo e audio | licenze BSD/MIT/ISC dei rispettivi progetti |
| yt-dlp (con l'extra `[default]`) | canzone da link YouTube: officina scarica la traccia audio | Unlicense (pubblico dominio) |
| yt-dlp-ejs (portato da `yt-dlp[default]`) | componente JavaScript che yt-dlp usa per YouTube | Unlicense, MIT e ISC |
| deno (pacchetto pip con l'eseguibile) | runtime JavaScript per yt-dlp-ejs | MIT |

## Suoni della band e catalogo dei loop (app Android)

Tutti in pubblico dominio (CC0 1.0). Pronti in `app/ascolta/suoni/` e `catalogo/`,
rifatti da `scripts/prepara-suoni.py` e `scripts/prepara-catalogo.py`.

| Raccolta | Uso | Licenza |
|---|---|---|
| Virtuosity Drums (sfzinstruments/virtuosity_drums) | batteria e percussioni, loop suonati con quei colpi | CC0 1.0 |
| Growlybass, Meatbass (Karoryfer Lecolds) | basso elettrico, contrabbasso | CC0 1.0 |
| Black And Green Guitars (Karoryfer Lecolds) | chitarre | CC0 1.0 |
| VSCO 2 Community Edition (sgossner/VSCO-2-CE) | pianoforte verticale | CC0 1.0 |
| campioni di Sonic Pi, da freesound.org | 9 loop; esclusi i loop «amen», di origine dubbia | CC0 1.0 |

I loop caricati dal telefono restano sul telefono e non passano mai dal repository.

## Testi delle canzoni (LRCLIB)

Il testo sincronizzato si cerca su [LRCLIB](https://lrclib.net), un archivio pubblico
con API libera: si mandano solo titolo, artista e durata del brano. I testi restano
di proprietà dei loro autori ed editori: Leggio li usa solo per uso personale, li
salva solo nella cartella della canzone sul PC (`testo.lrc` / `testo.txt`, ignorati
da git) e **non li mette mai nel repository**, né nei documenti né nei test.

## Da decidere

- **RMVPE senza licenza.** Usarlo sul proprio PC non è un problema pratico, ma
  senza licenza il codice e i pesi di yxlllc/RMVPE non si possono ridistribuire:
  **il codice in `pc/leggio/vendor/rmvpe/` è già pubblicato in questo repository
  pubblico**, quindi la decisione va presa prima di unire il ramo (i pesi invece
  non sono nel repository). Alternativa verificata il 2026-12-03:
  il progetto RVC (RVC-Project/Retrieval-based-Voice-Conversion-WebUI, licenza MIT)
  ha un suo codice RMVPE (`infer/rmvpe.py`) e un suo peso `rmvpe.pt` (181 MB,
  float16, sha256 `6d62215f4306e3ca278246188607209f09af3dc77ed4232efdd069798c4ec193`,
  `huggingface.co/lj1995/VoiceConversionWebUI`, licenza MIT). È però **un modello
  diverso** (il peso in uso ha in più il blocco `unet.tf`, che il codice RVC non
  conosce): passare a lui vuol dire cambiare codice e peso e rifare la prova della
  melodia.
- **Modelli di madmom non commerciali.** Leggio è per uso personale: va bene. Se un
  giorno diventasse un prodotto a pagamento, il ritmo andrebbe rifatto con altro.
