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

Nel secondo giro di correzioni il proxy ha autorizzato i file dei pesi di Hugging Face: `large-v3-turbo` e `small` sono stati scaricati e
misurati (sezioni "Testo" e "Allineamento"). Restano non verificati solo questi punti:

| Cosa | Esito |
|---|---|
| URL del peso htdemucs | **Non verificato.** `https://dl.fbaipublicfiles.com/demucs/hybrid_transformer/955717e8-8726e21a.th` (indirizzo che usa `audio-separator`/Demucs) in questo container risponde 403 dal proxy ("no rule or network setting allows this host"). Il file in uso e' gia' scaricato e ha lo sha256 indicato sotto, ma l'URL non e' stato riprovato da qui. Su un PC senza proxy va controllato una volta. |
| Windows | Nulla e' stato provato su Windows (madmom da compilare, installazione, tempi). |
| Ascolto | Non posso ascoltare: qualita' del testo e dei tempi sono giudicate con il testo che conosco e con misure sull'energia della voce. |

Tutto il resto (separazione, ritmo, accordi, altezza della voce, testo, allineamento) e' stato eseguito.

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
| Testo | faster-whisper large-v3-turbo int8 | 10,8-40,6 s | 0,18-0,68 (mediana 0,25) | 6 canzoni, su voce RoFormer, VAD attivo; il tempo cresce dove si canta di piu' (Da zero a cento: 0,68) |
| Testo | faster-whisper small int8 | 4,0-13,6 s | 0,07-0,23 | 6 canzoni, stesse condizioni |
| Allineamento | stable-ts `align` (turbo / small int8) | 2,0-3,2 s / 0,7-0,9 s su 13-16 s di voce | 0,15-0,2 / 0,05-0,07 | 2 estratti, testo noto |

Caricamento dei modelli (una volta per avvio): 2-4 s per i RoFormer, meno di 1 s per htdemucs.

### Canzone intera (Heart of Glass, 247,6 s) con le scelte finali

| Passo | Modello | Secondi | x |
|---|---|---|---|
| Separazione alta | Mel-Band RoFormer, sovrapposizione 2 | 983 | 3,97 |
| Separazione veloce (alternativa) | htdemucs | 183 | 0,74 |
| Ritmo | madmom DBN | 22,8 | 0,09 |
| Accordi | BTC large_voca | 1,3-1,6 | 0,01 |
| Altezza voce | RMVPE | 12,5 | 0,05 |
| Testo | faster-whisper large-v3-turbo int8 (VAD attivo, sulla voce RoFormer) | 29,2 | 0,12 |
| Testo (alternativa) | faster-whisper small int8 | 60,0 | 0,24 |
| **Totale con separazione alta** | | 983 + 22,8 + 1,5 + 12,5 + 29,2 = **circa 1049 s (17,5 min)** con il testo turbo (16,6 min senza testo). Il caricamento dei modelli (circa 3 s per Whisper, 2-4 s per il RoFormer) e' incluso solo in parte | |
| **Totale con separazione veloce** | | 183 + 22,8 + 1,5 + 12,5 + 29,2 = **circa 249 s (4,2 min)** (il tempo del testo e' misurato sulla voce RoFormer; sulla voce htdemucs, piu' sporca, potrebbe essere un po' piu' alto) | |

Estrapolazione al PC dell'utente (ipotesi, non misura): un portatile o desktop moderno con 8 o piu' core
dovrebbe essere 1,5-3 volte piu' veloce di questo container; con una scheda video Nvidia la separazione alta
scende di un ordine di grandezza. Il tempo reale va misurato sul PC dell'utente al Task 3. Il testo pesa poco (3% del totale): il tempo e' quasi tutto separazione.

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

### Testo (misurato)

Modelli: `large-v3-turbo` (repo `mobiuslabsgmbh/faster-whisper-large-v3-turbo`, 1,6 GB, tenuto in int8 al caricamento) e `small`
(repo `Systran/faster-whisper-small`, 484 MB), entrambi con `faster-whisper 1.2.1`, CPU, 4 thread, int8. Impostazioni del piano:
`word_timestamps=True, vad_filter=True, condition_on_previous_text=False`, lingua automatica. Input: la voce separata dal Mel-Band RoFormer.
Dati grezzi in `pc/prove/risultati/testo/*.json`.

| Canzone (60 s) | Lingua riconosciuta (turbo / small) | Tempo turbo / small (x) | Parole turbo / small |
|---|---|---|---|
| Dove e quando | it 1,00 / it 0,97 | 0,30 / 0,15 | 72 / 62 |
| Da zero a cento | it 0,64 / it 0,76 | 0,68 / 0,23 | 105 / 110 |
| Imagination | en 0,98 / en 0,95 | 0,29 / 0,14 | 80 / 80 |
| Heart of Glass | en 0,98 / en 0,94 | 0,21 / 0,09 | 51 / 50 |
| Venus | en 0,96 / en 0,89 | 0,18 / 0,07 | 32 / 33 |
| Call Me | en 0,86 / en 0,53 | 0,19 / 0,07 | 19 / 22 |
| Heart of Glass intera (247,8 s) | en 1,00 / en 0,93 | **0,12 / 0,24** | 129 / 129 |

La lingua e' sempre giusta (anche con la prima probabilita' bassa: Da zero a cento ha parti in spagnolo, e Call Me ha frasi in francese).
Il testo intero e' piu' veloce (0,12x) dei 60 s perche' il VAD salta le parti senza voce (la voce di Heart of Glass e' presente in poche zone).

**Qualita' del testo** (giudizio con le parole che conosco; non ho ascoltato):
- **Italiano.** Il `large-v3-turbo` e' chiaramente migliore. Da zero a cento: turbo leggibile, quasi tutto corretto anche nelle frasi in spagnolo; `small` inventa
  parole (errori in circa una riga su tre, anche nelle frasi in spagnolo). Dove e quando: turbo e small sono entrambi buoni (strofa e ritornello quasi parola per parola);
  in un punto il turbo scrive giusta una parola che small sbaglia (≈1 parola su 4 di quella frase).
- **Inglese.** I due sono vicini. Imagination (60 s) quasi identico e giusto da tutti e due (strofa e ritornello).
  Heart of Glass: entrambi sbagliano qualche parola (in una frase del ritornello 2 parole su 6 sostituite da parole dal suono simile; small ne azzecca una in un caso) ma le frasi
  sono per lo piu' giuste. Venus: turbo meglio (primo verso giusto; small ne sbaglia circa 3 parole su 7).
  Call Me: voce rada, entrambi producono poche righe plausibili (turbo trova anche le due brevi frasi in francese, che sono nella canzone).
- **Righe.** Il turbo produce segmenti molto lunghi (Dove e quando: 4 segmenti da circa 10-20 s; Heart of Glass intero: un primo segmento di circa 80 s con strofa e ritornello
  uniti, in cui il turbo ha anche compresso una ripetizione). Quindi le **righe del testo vanno ricavate dai tempi delle parole** (pause, lunghezza), non dai segmenti di Whisper.
  `small` divide meglio in righe.
- **Ripetizioni mancanti.** Nella canzone intera i ritornelli ripetuti sono in parte persi o fusi dal turbo (129 parole in 4 minuti di canzone con tanta voce): il testo
  automatico non e' completo, e l'utente deve poter correggere o incollare il testo (cio' che prevede il progetto).

**Allucinazioni sulle parti senza voce** (base RoFormer, cioe' solo strumenti; 60 s per canzone, tutte le 6 per il turbo, 6 per small):
- Con `vad_filter=True`: **zero segmenti e zero parole**, per tutti e due i modelli, su tutte le basi provate (nessuna allucinazione).
- Con `vad_filter=False` (prova di controllo): il turbo inventa "Thank you." e "We'll be right back." (2-4 segmenti per base, 4-8 parole);
  `small` produce caratteri senza senso (cingalese, simboli, ideogrammi) su 3 basi su 6 (Dove e quando, Da zero a cento, Call Me) e nulla sulle altre.
  Quindi **il VAD non e' opzionale**: va tenuto sempre attivo.
  *(Superato il 2026-12-03: il VAD perde gran parte del canto; ora si usano i tratti cantati della voce separata, vedi "Correzione della trascrizione" in fondo. La prova sulle basi e' stata rifatta: zero parole.)*

**Tempi per parola** (sulle tracce di voce; `analisi` fatta con `librosa.onset_detect` sulla voce; sono controlli di coerenza, non misure di precisione):
- Monotonia: tempi di inizio non decrescenti e fine >= inizio in **tutti** i 14 casi. Durata mediana di una parola 0,36-0,66 s; parole piu' lunghe di 2 s: 1-3% (solo Imagination e Dove e quando); parole sotto 50 ms: 0-5%.
- Parole il cui centro cade in un passaggio quasi silenzioso (45 dB sotto il picco della voce): 0-9% (Venus 9% per tutti e due: la voce e' debole li'; Heart of Glass intero turbo 5%).
- Distanza dell'inizio della parola dal primo attacco (onset) della voce piu' vicino: mediana 55-150 ms; quota entro 100 ms dall'attacco: 30-73%. Il confronto con un riferimento "a caso"
  (inizi casuali) dice poco quando la voce ha molti attacchi (Da zero a cento: 73% contro 72% a caso); e' piu' utile dove il canto e' rado (Dove e quando 72% contro 51%, Venus 41% contro 18%, Heart of Glass 47% contro 26%).
  Conclusione cauta: **i tempi per parola sono sensati e ordinati, ma l'esattezza al centesimo non e' provata**; per quella serve l'ascolto.
- turbo contro small sullo stesso estratto: stesso ordine di grandezza; nessuno dei due e' sistematicamente piu' preciso.

Scelta: **faster-whisper `large-v3-turbo` int8** (migliore sull'italiano, che e' una delle due lingue del progetto, e solo 0,12-0,68x su 4 core);
`small` int8 e' il ripiego veloce (0,07-0,24x) se il PC dell'utente e' lento, con qualita' italiana nettamente inferiore. VAD sempre attivo; righe da ricostruire dai tempi delle parole.

### Allineamento del testo incollato (misurato su 2 estratti)

`stable-ts` 2.19.1 (`stable_whisper`) funziona su CPU con il modello di faster-whisper: `stable_whisper.load_faster_whisper(percorso_modello, device="cpu", compute_type="int8").align(voce, testo, language="en")`
(non serve il percorso `openai-whisper`). Provato su due tagli della voce separata (Heart of Glass 32-48,5 s, Imagination 0-13,5 s) con il testo che conosco
(tenuto in `pc/prove/risultati/allineamento/`, non nel repository). Tempi: 2,0-3,2 s (turbo) e 0,7-0,9 s (small) per 13-16 s di voce.

| Caso | Parole | Monotonia | Durata mediana | Inizio entro 100 ms da un attacco | Differenza dai tempi di faster-whisper (parole uguali) |
|---|---|---|---|---|---|
| Heart of Glass, turbo | 24 | si' | 0,32 s | 50% | mediana 20 ms, 90% sotto 80 ms, massimo 660 ms (21 parole) |
| Heart of Glass, small | 24 | si' | 0,34 s | 58% | mediana 20 ms, 90% sotto 242 ms, massimo 320 ms (20 parole) |
| Imagination, turbo | 20 | si' | 0,35 s | 35% | mediana 10 ms, ma 90% sotto 1270 ms (14 parole) |
| Imagination, small | 20 | si' | 0,34 s | 50% | mediana 20 ms, ma 90% sotto 988 ms (13 parole) |

Risultati: l'allineamento produce un tempo per **tutte** le parole del testo dato (anche quelle che la trascrizione non aveva, come un verso intero di Imagination), e dove
trascrizione e testo coincidono i tempi si sovrappongono quasi perfettamente (mediana 10-20 ms). Limiti: (1) dove c'e' una pausa fra due frasi, `stable-ts` allunga la parola prima o dopo la pausa
(esempio: la prima parola di quel verso dura 2,0 s, da 9,0 a 11,0, perche' la pausa e' assorbita), cosi' i tempi grezzi dopo una pausa non sono affidabili senza una pulizia (Task 6: dividere/accorciare le parole piu' lunghe di circa 1,5 s o usare il VAD sul risultato);
(2) se il testo incollato **non corrisponde** a quello che si sente (mia prima prova su Imagination, con "Imagination" in piu' all'inizio) il testo viene comunque forzato nell'audio e i tempi di quelle parole sono sbagliati senza alcun avviso;
il programma dovra' mostrare all'utente le parti dove la fiducia e' bassa. La misura "entro 100 ms da un attacco" (35-58%) e' simile a quella della trascrizione ed e' solo un indizio.

Scelta: **stable-ts con il modello large-v3-turbo di faster-whisper** per il testo incollato; small come ripiego.

## Modelli e dove stanno i pesi

I pesi vivono in `pc/modelli/` (ignorata da git). L'installer Windows li dovra' scaricare e controllare con lo sha256. Verificati in questo giro
(scaricati di nuovo e confrontati con i file in uso, tranne dove scritto):

| Peso | File in `pc/modelli/` | URL | sha256 | Licenza |
|---|---|---|---|---|
| Mel-Band RoFormer voce (Kimberley Jensen), 913 MB | `separatori/vocals_mel_band_roformer.ckpt` | `https://github.com/nomadkaraoke/python-audio-separator/releases/download/model-configs/vocals_mel_band_roformer.ckpt` (HEAD 200, 913106900 byte; la copia "ufficiale" `TRvlvr/model_repo` da' 404). Lo scarica `audio-separator` da solo | `87201f4d31afb5bc79993230fc49446918425574db48c01c405e44f365c7559e` (coincide con `model-checksums.json` di audio-separator) | MIT (scheda `KimberleyJSN/melbandroformer` su Hugging Face) |
| Configurazione del precedente | `separatori/vocals_mel_band_roformer.yaml` | stessa cartella di release (`.../model-configs/vocals_mel_band_roformer.yaml`) | `b958b29c8f7195f0d86bee6759a33980db675c4ecaf2fcaa80fa125828e6cd38` | idem |
| htdemucs | `separatori/955717e8-8726e21a.th` + `htdemucs.yaml` | scaricato da `audio-separator` (Demucs/Meta). URL del peso: `https://dl.fbaipublicfiles.com/demucs/hybrid_transformer/955717e8-8726e21a.th`, **non verificato**: da questo container risponde 403 dal proxy (host non permesso); il file in uso e' gia' presente con lo sha indicato | `.th`: `8726e21a993978c7ba086d3872e7608d7d5bfca646ca4aca459ffda844faa8b4`; yaml: `239c445d0b14454d541ad8bd9bb271c9e536d267e8a4625208744cbb2e7bb66c` | MIT (Demucs) |
| BTC large_voca (12 MB) | `btc_model_large_voca.pt` | `https://raw.githubusercontent.com/jayg996/BTC-ISMIR19/master/test/btc_model_large_voca.pt` (riscaricato: identico) | `1673d23f8f9a55ae7f9e8b80a51da616debb22675b8d8b67ea6ce0ef37b0ab51` | MIT (repo `jayg996/BTC-ISMIR19`) |
| BTC base (non scelto) | `btc_model.pt` | `https://raw.githubusercontent.com/jayg996/BTC-ISMIR19/master/test/btc_model.pt` (identico) | `71c2c5db17e8c43b8a9a9da5db36ef2d667158c07a214eba16344c154c00bf54` | MIT |
| RMVPE (368 MB) | `rmvpe.pt` | `https://github.com/yxlllc/RMVPE/releases/download/230917/rmvpe.zip` (340 MB, sha256 dello zip `54ae40d9c066d998b94574f6ef0deea19ed1565bd655b3f0d9b1ad612fb5309c`); dentro c'e' `model.pt`, da rinominare `rmvpe.pt`. Verificato: estratto, e' identico al file in uso | `19dc1809cf4cdb0a18db93441816bc327e14e5644b72eeaae5220560c6736fe2` | **Il repository `yxlllc/RMVPE` non ha nessun file di licenza** (clonato e controllato). Una copia (diversa, 181 MB, sha256 `6d62215f4306e3ca278246188607209f09af3dc77ed4232efdd069798c4ec193`) e' su `huggingface.co/lj1995/VoiceConversionWebUI/resolve/main/rmvpe.pt` con licenza MIT dichiarata dal progetto RVC, scaricata e controllata il 2026-12-03: e' un modello diverso (manca il blocco `unet.tf` del peso in uso), quindi serve anche il codice RVC (vedi `THIRD_PARTY.md`). **Rischio di licenza da segnalare**: per uso personale va bene, per ridistribuire nell'installer serve decidere. |
| Whisper large-v3-turbo (1 617 884 929 byte) | `whisper/large-v3-turbo/` (`model.bin`, `config.json`, `tokenizer.json`, `vocabulary.json`, `preprocessor_config.json`) | `https://huggingface.co/mobiuslabsgmbh/faster-whisper-large-v3-turbo`, revisione `0a363e9161cbc7ed1431c9597a8ceaf0c4f78fcf`; scaricato con `huggingface_hub.snapshot_download(repo, local_dir=...)` | `model.bin`: `e76620f83d5f5b69efd3d87e3dc180c1bd21df9fbebacfd4335e5e1efcc018da` | MIT (scheda del repository) |
| Whisper small (483 546 902 byte) | `whisper/small/` (`model.bin`, `config.json`, `tokenizer.json`, `vocabulary.txt`) | `https://huggingface.co/Systran/faster-whisper-small`, revisione `536b0662742c02347bc0e980a01041f333bce120` | `model.bin`: `3e305921506d8872816023e4c273e75d2419fb89b24da97b4fe7bce14170d671` | MIT (scheda del repository) |

Host raggiungibili: `pypi.org`, `github.com`, `raw.githubusercontent.com`, `huggingface.co` (pagine, API e ora anche i file dei pesi). Rifiutato in questo container: `dl.fbaipublicfiles.com` (peso htdemucs, vedi sopra).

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
(non provato). madmom si installa **da git** (riferimento `git+https://github.com/CPJKU/madmom.git@...` in `pyproject.toml`): sul PC dell'utente servono quindi **`git` installato e `github.com` raggiungibile** (senza rete verso GitHub l'installazione fallisce). Con la configurazione Linux predefinita torch scarica anche i pacchetti CUDA (grandi); per solo CPU:
`pip install torch torchaudio --index-url https://download.pytorch.org/whl/cpu` prima del resto. Versioni provate: torch 2.15.0, torchaudio 2.11.1, numpy 2.4.6, librosa 0.11.0,
madmom 0.17.dev0 (commit `27f032e8947204902c675e5e341a3faf5dc86dae`). Verifica fatta: `python -I -c "import leggio, leggio.compat; from leggio.vendor.btc.riconosci import riconosci_accordi; from leggio.vendor.rmvpe import RMVPE; import faster_whisper, stable_whisper, audio_separator"` nel venv nuovo.

| Passo | Pacchetto + versione | Modello | Chiamata (una riga) |
|---|---|---|---|
| Separazione alta (predefinita) | `audio-separator[cpu]==0.49.1` | `vocals_mel_band_roformer.ckpt` | `s = Separator(output_dir=d, output_format="WAV", model_file_dir="pc/modelli/separatori", mdxc_params={"segment_size": 256, "override_model_segment_size": False, "batch_size": 1, "overlap": 2, "pitch_shift": 0}); s.load_model("vocals_mel_band_roformer.ckpt"); s.separate(wav)` (da' `*_(vocals)_*.wav` e `*_(other)_*.wav`; cercare "(vocals)" in minuscolo) |
| Separazione veloce | `audio-separator[cpu]==0.49.1` | `htdemucs.yaml` | `s = Separator(output_dir=d, output_format="WAV", model_file_dir="pc/modelli/separatori"); s.load_model("htdemucs.yaml"); s.separate(wav)` (stem: vocals, drums, bass, other; base = somma dei non vocals) |
| Ritmo / beat | `madmom @ git+https://github.com/CPJKU/madmom.git@27f032e8947204902c675e5e341a3faf5dc86dae` (0.17.dev0) | `RNNDownBeatProcessor` + `DBNDownBeatTrackingProcessor` (inclusi) | `from leggio.compat import battiti_madmom; b = battiti_madmom(wav)` -> matrice `(tempo in s, numero del battito nella battuta)`; funziona anche con madmom 0.16.1 (correzioni in `pc/leggio/compat.py`). Da correggere in Task 4: tempo doppio (>160 bpm: dimezzare) |
| Accordi | codice BTC in `pc/leggio/vendor/btc/` (MIT, solo torch/numpy/librosa/pyyaml) | `btc_model_large_voca.pt` (170 accordi) | `from leggio.vendor.btc.riconosci import riconosci_accordi; acc = riconosci_accordi(wav_mix, "pc/modelli/btc_model_large_voca.pt")` -> `[(inizio_s, fine_s, "C:min7")]` (passare `modello=carica_modello(pesi)` per non ricaricare). Provato in venv pulito: stesso risultato dei `.lab` della prova |
| Altezza voce | codice RMVPE in `pc/leggio/vendor/rmvpe/` | `rmvpe.pt` | `from leggio.vendor.rmvpe import RMVPE; f0 = RMVPE("pc/modelli/rmvpe.pt", hop_length=160).infer_from_audio(y16k, sample_rate=16000, device="cpu", thred=0.03)` con `y16k` mono 16 kHz della voce separata; f0 in Hz ogni 10 ms (0 = non cantato). Poi pulizia di ottava e note (Task 5) |
| Testo (**misurato**) | `faster-whisper==1.2.1` | `large-v3-turbo` int8, cartella `pc/modelli/whisper/large-v3-turbo` (repo `mobiuslabsgmbh/faster-whisper-large-v3-turbo`, rev. `0a363e91`); ripiego `Systran/faster-whisper-small` | `segs, info = WhisperModel("pc/modelli/whisper/large-v3-turbo", device="cpu", compute_type="int8", cpu_threads=4).transcribe(voce, word_timestamps=True, vad_filter=True, condition_on_previous_text=False)` (poi `list(segs)`; il VAD **non** va tolto; lingua automatica) |
| Allineamento testo incollato (**misurato**) | `stable-ts==2.19.1` | stesso modello Whisper | `r = stable_whisper.load_faster_whisper("pc/modelli/whisper/large-v3-turbo", device="cpu", compute_type="int8").align(voce, testo_incollato, language="it")` -> `[(w.word, w.start, w.end) for s in r.segments for w in s.words]` (parole piu' lunghe di circa 1,5 s da accorciare: vedi sopra) |

Note per i task successivi:
- Accordi sul mix originale (nei confronti dava lo stesso risultato della base separata, 90-99% di accordo); ritmo e altezza voce sulla base e sulla voce separate.
- Task 4: tempo doppio (caso Da zero a cento) e numerazione delle battute.
- Task 5: pulizia delle ottave dell'altezza voce.
- Task 6: scaricare i pesi Whisper con `huggingface_hub.snapshot_download("mobiuslabsgmbh/faster-whisper-large-v3-turbo", revision="0a363e9161cbc7ed1431c9597a8ceaf0c4f78fcf", local_dir="pc/modelli/whisper/large-v3-turbo")`; ricavare le righe dai tempi delle parole (non dai segmenti Whisper); VAD sempre attivo; pulire le parole allungate dall'allineamento.
- Il file `pc/prove/confronto.py` e' codice di prova, non di prodotto: i task non devono importarlo.
- `pyproject.toml`: `testpaths = ["tests"]` e' relativo a `pc/`; marker `modelli` definito.

## Prova completa del motore (Task 9, `python -m leggio elabora`)

Container a 4 core, solo CPU. Risultati in `pc/prove/risultati/finale/` (non versionati).

| | Venus | Heart of Glass |
|---|---|---|
| Qualità | alta (RoFormer, predefinita) | **veloce** (htdemucs, per il tempo) |
| Durata brano | 3:35 | 4:07 |
| Tempo totale | 14:46 (886 s) | 5:06 (306 s) |
| Separo la voce | 828 s | 222 s |
| Cerco il tempo / accordi / testo / melodia / spartito | 23 / 1 / 18 / 15 / 1 s | 28 / 2 / 36 / 17 / 0 s |
| Tonalità (Concert) | Em | C#m |
| BPM, metro | 125, 4 | 115, 4 |
| Accordi (dopo pulizia) | 163 | 63 |
| Parole / righe (cantate + strumentali) | 54 / 19 + 27 | 117 / 21 + 24 |
| Note melodia | 245 | 351 |
| MusicXML (music21) | si apre; 112 battute, 4/4, 159 simboli d'accordo, nessuna anacrusi | si apre; 115 battute, 4/4, 61 simboli, nessuna anacrusi |

Tonalità di Heart of Glass, con brano intero e note di melodia (correlazione sui profili): C#m 0,887; E 0,768; A 0,533; G#m 0,420. Con solo accordi e con solo note esce C#m in entrambi i casi. La relativa (E) è sotto la soglia del 10% (0,798), quindi non interviene la regola della radice dominante: oggi la stima dice C#m, non E. Non è stato toccato il margine. Venus: Em 0,757; A 0,599; E 0,575.

Osservazioni (non è un giudizio musicale, quello è dell'utente):
- Venus ha solo 54 parole riconosciute per un brano di 3:35 e una prima nota a 4,4 s contro la prima parola a 26,7 s: la voce separata/il VAD sembrano perdere parte del cantato, da ascoltare.
  *(Corretto il 2026-12-03: era il VAD, vedi "Correzione della trascrizione" qui sotto.)*
- Venus: molte righe strumentali (27 contro 19 cantate), accordi più frequenti (A, Em7, Em, A7).
- Heart of Glass (veloce): accordi dominati da E, A, C#m, il che torna con la sua armonia; nei dati resta un accordo "N" (nessun accordo), che le righe non mostrano.
- L'ascolto finale («spartito leggibile / accordi giusti») resta all'utente.

## Correzione della trascrizione (2026-12-03)

Sintomo: Venus, 3:35, solo 54 parole nella prova completa; prima parola a 26,7 s, prima nota a 4,4 s.

Cause misurate (voce RoFormer di Venus):
- **Silero VAD sul canto**: la probabilita' massima di parlato nei tratti cantati va da 0,16 a 0,75 (spesso sotto 0,5, la soglia); nella strofa ripetuta di Heart of Glass (176-192 s) e' 0,00-0,08. Con il VAD: 69 parole grezze, senza: 197.
- **Finestre di 30 s miste**: anche senza VAD, la finestra 0-30 s (strofa da 19,2 s; prima silenzio e due brevi rientri di strumenti a 3,5-6,7 e 11,1-13,8 s) da' solo «We'll be right back.»; lo stesso audio tagliato a 18-30 s da' i primi tre versi della strofa, giusti. Con il VAD, i pezzi incollati fanno riconoscere la lingua come islandese.
- **Soglia -45 dBFS sulla mediana**: le 22 parole scartate per livello (Venus e Heart of Glass) erano tutte vere; Whisper sul canto fa partire la parola nel silenzio prima dell'attacco (26-50% della parola sopra soglia).

Correzione (`testo.trascrivi`): tratti cantati dal livello della voce separata (`regioni_cantate`: sopra -45 dBFS, buchi < 1 s uniti, tratti < 0,3 s scartati, margine 0,25 s) passati come `clip_timestamps` con il VAD spento; scartati i segmenti con frasi fatte (`frase_inventata`) o con logprob media < -1 (decodifica fallita: Whisper ripiega su temperatura 1,0 e scrive frasi a caso, come «I don't know.» sui rientri di strumenti); una parola e' udibile se almeno un quarto della sua durata e' sopra -45 dBFS. `allinea_con_righe` non cambia (stable-ts non usa il VAD).

| Voce separata (canzone intera) | Parole prima | Parole dopo | Prima parola prima / dopo | Prima nota | Tempo prima / dopo |
|---|---|---|---|---|---|
| Venus (RoFormer, 215,6 s) | 59 | 195 | 26,8 / 19,9 s | 4,4 s (rientro di strumenti) | 25 / 112 s |
| Heart of Glass (htdemucs, 247,8 s) | 114 | 215 | 12,9 / 8,3 s | 8,5 s | 41 / 154 s |
| Dove e quando (htdemucs, 190,4 s) | 243 | 263 | 7,6 / 7,9 s | 8,0 s | 46 / 53 s |

Nessuna parola, prima e dopo, nei tratti di 4 s o piu' senza note della melodia. Basi RoFormer usate come «voce» (6 estratti da 60 s e Heart of Glass intera): Whisper scrive solo «Thank you.», «We'll be right back.» e «Music», tutte scartate: **zero parole**.
Costo: con molti tratti brevi il testo e' 2-4 volte piu' lento (ogni tratto occupa una finestra di 30 s). Unendo i buchi fino a 2,5 s Venus scende a 67-78 s ma perde le ripetizioni finali (173 parole); 1,5 e 2 s danno 165 parole: si resta a 1 s.
Restano: parole sbagliate dove Whisper capisce male (Venus: le due parole del ritornello diventano due parole inventate; Heart of Glass: una frase con circa metà delle parole sbagliate), vocalizzi trascritti come «mhm» o «oh» (Heart of Glass 143-160 s), testo diverso da un'esecuzione all'altra nei segmenti decodificati a temperatura alta.


## Testi sincronizzati da LRCLIB (Task 10, 2026-12-03)

Prova vera su 6 canzoni: tag del file → `testo_online.cerca_testo` (lrclib.net) → `testo_online.allinea_testo` sulla voce separata (Venus RoFormer; le altre htdemucs, qualità «veloce»). Nessun testo è copiato qui né nel repository (i file `testo.lrc` restano nella cartella della canzone, sul PC).

Prima versione (come da piano: allineamento intero + scarto mediano globale + soglie 3 s / 5 s) e cosa non andava:
- **Venus**: stable-ts sulla canzone intera perde il filo dopo l'ottava riga e schiaccia le 40 righe successive in pochi secondi (scarti da -1 a -84 s rispetto ai tempi LRC, che invece sono giusti: le prime 8 righe coincidono entro 0,7 s). Risultato: scartato e ricaduta su Whisper.
- **Heart of Glass**: allineamento buono, ma la versione su LRCLIB (250 s) ha intro e intermezzo diversi: scarto -9 s costante fino all'intermezzo, poi +5/+11 s. Lo scarto mediano globale (-8,7 s) superava i 5 s: scartato anche lui, a torto.

Correzioni (descritte in `docs/funzioni/motore.md`): ancore = tratti di almeno 3 righe con scarto quasi costante (entro 15 s); le altre righe si riallineano una a una nella loro finestra (tempo LRC + scarto locale ± 2 s) e si tengono solo con probabilità media delle parole >= 0,45, altrimenti tempi LRC; testo scartato se meno di metà delle righe è verificata. La lingua, che stable-ts vuole esplicita, si riconosce dai tratti cantati. Misura che ha fissato la soglia di probabilità (Venus, riga per riga nella finestra LRC): riga giusta trovata 0,6-0,9, riga giusta non trovata (inizio sul bordo della finestra) 0,0-0,25, riga di un altro punto della canzone nella stessa finestra 0,0-0,41.

| Canzone | Trovato | Sincr. | Durata file / LRCLIB | Righe | Allineamento intero: righe entro 3 s dallo scarto mediano | Ancore / riallineate / tempi LRC / tolte | Scarto finale mediano (righe verificate) | Scarto finale max (valore assoluto) | Esito | Allineamento |
|---|---|---|---|---|---|---|---|---|---|---|
| Venus | sì (get) | sì | 215,6 / 218 s | 51 | 6/51 | 8 / 29 / 11 / 3 | +0,42 s | 1,63 s | LRCLIB | 338 s |
| Heart of Glass | sì (get) | sì | 247,8 / 250 s | 36 | 22/36 | 29 / 3 / 4 / 0 | -8,89 s (versione diversa: -9 s, dopo l'intermezzo +7 s) | 10,98 s (idem) | LRCLIB | 166 s |
| Call Me | sì (get) | sì | 211,5 / 212 s | 43 | 29/43 | 28 / 3 / 12 / 0 | +0,32 s | 1,09 s | LRCLIB | 159 s |
| Da zero a cento | sì (get) | sì | 206,2 / 206 s | 58 | 57/58 | 56 / 0 / 2 / 0 | -0,07 s | 0,99 s | LRCLIB | 138 s |
| Dove e quando | sì (get col primo artista, 3 richieste) | sì | 190,4 / 190 s | 44 | 44/44 | 43 / 0 / 1 / 0 | 0,00 s | 1,00 s | LRCLIB | 105 s |
| Imagination | sì (get) | sì | 185,9 / 186 s | 30 | 25/30 | 25 / 0 / 0 / 5 | +0,10 s | 0,83 s | LRCLIB | 59 s |

- Ricadute su Whisper: nessuna. Lingua riconosciuta giusta in tutti i casi (en 0,94-0,98; it 0,92-1,00).
- «Tolte»: righe del file LRC oltre la fine dell'audio (Venus e Imagination: righe finali datate dopo la fine del brano).
- Le righe «tempi LRC» di Call Me (12) sono tutte dopo l'intermezzo, dove la voce separata con htdemucs è debole: messe sui tempi LRC + 0,3 s.
- Testo sbagliato (LRC di Heart of Glass sulla voce di Venus): 0 righe verificate su 36, scartato → Whisper. Corretto.
- Tempi misurati con la separazione di altre canzoni in corso sugli stessi 4 core: sono pessimisti. Il riallineamento riga per riga costa circa 2 s a riga; Venus (43 righe da cercare) è il caso peggiore.
- Comando completo (`python -m leggio elabora da_zero_a_cento.mp3 --veloce`): 4:51, «Testo: LRCLIB (sincronizzato)», 373 parole, titolo e artista dai tag.

## Mixer: cori, sax e melodia dalla voce solista (Task 4 del mixer, 2026-12-03)

Container 4 CPU, 15 GB di RAM, senza GPU. Script di prova nello scratchpad (non nel repository); nessun audio o testo nel repository.

### Melodia e testo: `voce` contro `voce_solista`

Voce RoFormer "alta" gia' separata (`voce.mp3` dei risultati finali per Venus e Heart of Glass, decodificata in WAV), poi
`separazione.separa_cori`; per Mr. Saxobeat `voce.mp3` e `voce_solista.mp3` della prova completa qui sotto. Su ciascuna voce:
`melodia.altezza` + `melodia.segmenta` (note), salti d'ottava (note consecutive a piu' di 12 semitoni, con al piu' 1 s fra le due;
fra parentesi senza limite di distanza), testo LRCLIB sincronizzato allineato con `testo_online.allinea_testo` (parole delle righe
verificate, cioe' "ancora" o "riallineata"; 0 se il controllo scarta il testo). Livello delle tracce rispetto alla voce intera.

| Canzone | Note voce | Note solista | Calo | Salti ottava voce | Salti ottava solista | Parole agganciate voce | Parole agganciate solista | Righe verificate voce / solista | Solista / cori (dB) |
|---|---|---|---|---|---|---|---|---|---|
| Venus | 245 | 70 | **-71%** | 0 (1) | 0 (2) | 181 / 236 | **0** (testo scartato) | 36 / 9 su 48 | -12,1 / -0,5 |
| Heart of Glass | 349 | 292 | **-16%** | 0 (2) | 0 (0) | 224 / 243 | 160 / 243 | 33 / 21 su 36 | -1,7 / -5,7 |
| Mr. Saxobeat | 658 | 563 | **-14%** | 0 (0) | 0 (0) | 295 / 340 | 295 / 340 | 32 / 31 su 37 | - |

**Decisione (regola della spec §10): `MELODIA_DA_SOLISTA = False`.** Con la solista le note calano di oltre il 10% su 3 canzoni su 3
(i salti d'ottava non cambiano). Anche il testo peggiora o resta uguale: su Venus il modello karaoke mette quasi tutta la voce
principale nei cori (solista a -12 dB) e il testo LRCLIB viene scartato; su Heart of Glass le parole agganciate passano da 224 a 160.
Parte delle note in meno potrebbe essere cori tolti a ragione, ma su Venus mancano proprio le frasi della cantante. I cori si separano
comunque (servono al mixer); melodia e testo si leggono da `voce.wav`. L'ascolto dell'utente resta il giudizio finale.

### Prova completa: `python -m leggio elabora mr_saxobeat.mp3 --out ... --togli-sax` (3:15)

| Passo | Secondi | x (tempo / durata) |
|---|---|---|
| Preparo l'audio | 1 | 0,01 |
| Separo la voce (Mel-Band RoFormer) | 723 | 3,7 |
| Separo i cori (Mel-Band RoFormer karaoke) | 753 | 3,9 |
| Tolgo il sax (17_HP-Wind_Inst-UVR) | 145 | 0,74 |
| Cerco il tempo | 21 | 0,11 |
| Riconosco gli accordi | 1 | 0,01 |
| Trascrivo il testo (LRCLIB sincronizzato, allineato) | 100 | 0,51 |
| Leggo la melodia | 30 | 0,15 |
| Scrivo lo spartito | 1 | 0,01 |
| **Totale** | **1776 (29:35)** | **9,1** |

Questa prova e' stata fatta con `MELODIA_DA_SOLISTA` ancora vera (testo e melodia dalla solista: 61 righe, 565 note, BPM 128, Bm,
74 accordi). Altre misure dei cori: Venus 777 s (3,6x), Heart of Glass 971 s (3,9x); sax sulla base di Mr. Saxobeat separata a parte:
174 s (0,89x). Il tempo cresce in proporzione alla durata: per 4 minuti circa 36 minuti qui (33 senza sax).

### Residuo delle somme

Residuo = livello di (traccia principale + complementare - ingresso) rispetto all'ingresso.

| Somma | WAV (uscita di `separazione`) | MP3 della cartella (192 kbps) |
|---|---|---|
| voce solista + cori contro voce | -90,2 dB (Venus), -83,4 dB (Heart of Glass) | -24,8 dB (Mr. Saxobeat) |
| sax + base senza sax contro base | -97,6 dB (Mr. Saxobeat) | -31,8 dB (Mr. Saxobeat) |

Sui WAV la somma ricostruisce l'ingresso (sotto -60 dB: resta solo l'arrotondamento a 16 bit). Sugli MP3 il residuo e' il rumore di
codifica, non un errore di somma: una sola codifica e decodifica MP3 della voce di Mr. Saxobeat da' gia' -23,0 dB, senza ritardo
fra le tracce (correlazione: 0 campioni). E' un errore di forma d'onda, in gran parte non udibile per come lavora l'MP3; va
verificato all'ascolto con tutti i cursori al 100% (spec §9).
