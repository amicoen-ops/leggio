# Leggio — progetto (design)

*Data: 2026-12-03 · Stato: approvato dall'utente*

## 1. Intento e perché

L'utente suona **sax** (e **ukulele**) e vuole **suonare la melodia sopra la base** delle canzoni che ama.
Partendo da un file audio qualsiasi (mp3, wav, flac, m4a, ogg…), Leggio prepara automaticamente un "pacchetto per suonare":

1. **Base strumentale** senza voce (separazione di qualità professionale) + **traccia voce isolata**.
2. **Testo** della canzone, trascritto automaticamente.
3. **Testo che scorre in sincrono** con la musica, con gli **accordi sopra la parola** in cui cambiano (stile canzoniere).
4. **Melodia della voce come spartito** in chiave di violino, trasportata per lo strumento scelto.

Un **selettore strumento** trasporta tutto insieme (spartito + accordi):

| Scelta | Spartito | Accordi |
|---|---|---|
| Concert (Do) | altezza reale | reali |
| Sax tenore / soprano, clarinetto, tromba (Si♭) | +1 tono (2ª maggiore su) | trasportati +2 semitoni |
| Sax alto / baritono (Mi♭) | +6ª maggiore (9 semitoni su, ottava scelta per stare nell'estensione) | trasportati +9 semitoni |
| Ukulele | nessuno spartito (o spartito Concert) | reali + **diagrammi delle posizioni** |

Uso tipico: l'utente carica una canzone dal tablet, aspetta l'elaborazione sul PC, poi mette il **tablet sul leggio** e suona.

## 2. Obiettivi

- Elaborazione completa **in locale** sul PC di casa (Windows, solo CPU, nessuna GPU NVIDIA).
- Interfaccia via **browser** su tablet/telefono nella rete Wi‑Fi di casa, ottimizzata per **tablet sul leggio**: caratteri grandi, pochi tocchi, schermo che non si spegne.
- **Libreria** delle canzoni elaborate, persistente sul PC.
- **Correzione manuale** rapida: cambiare un accordo con un tocco, correggere una riga di testo, spostare un accordo su un'altra parola.
- **Libreria locale sul tablet**: dal PC si **scaricano** sul tablet le canzoni pronte, come file, per usarle **fuori casa senza il PC** (prove, serate). Vedi §7.5.
- Strumenti di studio: **rallenta senza cambiare intonazione**, **loop** di una sezione, **voce guida** a volume regolabile (0% = solo base).

## 3. Non obiettivi (v1)

- Nessun cloud, nessun account, nessun uso multiutente o condivisione pubblica (uso personale delle proprie canzoni).
- Nessuna trascrizione degli altri strumenti (basso, batteria, assoli): solo melodia vocale + accordi.
- Nessun cambio di tonalità della base audio (pitch shift) — possibile in futuro.
- Nessuna pubblicazione sugli store (Play Store/App Store) in v1: APK dalle Release, web app da GitHub Pages.
- Nessun editor di spartito completo: la correzione delle note è limitata (vedi §6.6).

## 4. Anti-obiettivi (cose che lo renderebbero un fallimento anche se "funziona")

- **Spartito illeggibile**: pieno di biscrome, legature, note spezzate. Meglio una melodia **semplificata e suonabile** che una fedele ma illeggibile.
- **Testo/accordi fuori tempo**: se lo scorrimento è in ritardo o salta, l'app è inutile mentre si suona.
- Dover **toccare spesso il tablet** mentre si suona (le mani sono sullo strumento).
- Il tablet che **si spegne** a metà canzone.
- Installazione sul PC che richiede competenze tecniche (riga di comando, Python a mano).
- Accordi trasportati che non corrispondono allo spartito trasportato.

## 5. Vincoli

- PC Windows 10/11 "normale", CPU senza GPU dedicata. Riferimento [scelta di Claude]: CPU classe i5/Ryzen 5, 8 GB RAM. Obiettivo **~10 minuti** per una canzone di 4 minuti in qualità standard: è un obiettivo, non un limite rigido; se non si raggiunge, si sacrifica **prima il tempo**, non la qualità.
- **Uso personale** di un solo utente (confermato): il software non viene distribuito né venduto. Indicazione dell'utente: **usare le librerie/modelli migliori disponibili**, anche con licenza non commerciale o di ricerca; nessuna firma dell'installatore.
- Tablet/telefono: browser moderno (Safari iPad / Chrome Android). Nessuna installazione nativa.
- Rete: solo LAN di casa (HTTP semplice sulla porta locale, nessun certificato). Nessuna esposizione su Internet. Conseguenza nota: la pagina servita dal PC in HTTP non può usare service worker né Wake Lock; per questo l'uso senza PC passa dall'app Android o dalla web app su GitHub Pages (HTTPS) con import dei file (§7.5), e nella pagina del PC lo schermo resta acceso con un ripiego (es. video muto in loop, tipo NoSleep).
- Lingua dei testi: soprattutto **italiano e inglese**; rilevamento automatico.
- Interfaccia in **italiano**.
- Dispositivi: **Android** (app), **iPad/iPhone** e **PC** (interfaccia web).

## 6. Approcci considerati

- **A) Web app servita dal PC, aperta dal tablet via Wi‑Fi** — **scelta dall'utente.** Un solo programma sul PC fa l'elaborazione e serve l'interfaccia web; tablet e telefono usano solo il browser. Si aggiunge la libreria sul dispositivo per l'uso fuori casa; su Android l'interfaccia è impacchettata come app (Capacitor), come in HORIZON.
- B) Programma PC che esporta "pacchetti canzone" + app lettore separata sul tablet: sempre offline, ma trasferimenti manuali e due app da mantenere; correggere gli accordi diventa scomodo.
- C) Elaborazione in cloud: scartata (l'utente vuole il PC di casa; costi ricorrenti; canzoni su server altrui).

## 7. Come è fatto (decisioni prese)

Le voci marcate **[scelta di Claude]** sono proposte tecniche non decise dall'utente: il costruttore può cambiarle con buone ragioni, rispettando obiettivi e anti-obiettivi.

### 7.1 Architettura
- **Backend Python** sul PC (FastAPI) [scelta di Claude]: API + coda di lavori (una canzone alla volta, le altre in attesa) + file statici dell'interfaccia.
- **Frontend web** (PWA) servito dallo stesso backend, pensato per il tablet in orizzontale e in verticale.
- **Archivio**: una cartella per canzone in `Documenti\Leggio\canzoni\<id>\` con audio originale, stem, `song.json` (metadati, testo con tempi, accordi, battute, tonalità), `melodia.musicxml`. [scelta di Claude]
- All'avvio il programma mostra (finestra/terminale e pagina) l'**indirizzo e un QR code** da inquadrare col tablet.

### 7.2 Pipeline di elaborazione (sul PC)
Ogni passo aggiorna l'avanzamento visibile sul tablet ("Separo la voce… 40%").

1. **Decodifica** del file (ffmpeg) → WAV 44.1 kHz stereo.
2. **Separazione voce/base**: predefinito il **miglior modello voce disponibile** (oggi famiglia Mel-Band/BS-RoFormer, es. tramite `audio-separator`), anche se più lento su CPU; opzione **"Veloce"** con Demucs `htdemucs`. [scelta di Claude, coerente con "librerie migliori" e "prima si sacrifica il tempo"] Uscite: `base.mp3`, `voce.mp3`.
3. **Battute e tempo**: rilevamento dei beat e dei downbeat (inizio misura) e del metro (4/4, 3/4, 6/8). Servono per allineare accordi e spartito.
4. **Accordi**: riconoscimento sulla **base** (senza voce), vocabolario di partenza maggiore/minore/7/maj7/m7/sus/dim, allineato ai beat. Le etichette sono in notazione anglosassone (`C`, `Am`, `G7`); opzione di visualizzazione in **Do-Re-Mi** (`Do`, `Lam`, `Sol7`). [scelta di Claude]
5. **Tonalità** della canzone (per armatura di chiave e nomi degli accordi coerenti, es. `B♭` e non `A#`).
6. **Testo**: trascrizione sulla **voce isolata** con Whisper (faster-whisper su CPU int8, modello `large-v3-turbo` predefinito, `small` come opzione "veloce" [scelta di Claude]) con **tempi per parola**. Opzione: l'utente **incolla il testo ufficiale** e l'app lo **allinea** all'audio (più preciso della sola trascrizione). Se non c'è testo incollato, prima si cerca il **testo sincronizzato su LRCLIB** (si mandano solo titolo, artista e durata), lo si allinea alla voce e lo si controlla riga per riga coi tempi LRC; Whisper resta la riserva se non c'è o non corrisponde (disattivabile: «senza internet»).
7. **Accordi sopra le parole**: ogni cambio d'accordo viene agganciato alla parola cantata più vicina; negli intermezzi strumentali gli accordi appaiono su una riga a sé (es. `| C | G | Am | F |`).
8. **Melodia**: rilevamento dell'altezza della voce isolata → segmentazione in note → **quantizzazione** sulla griglia dei beat (minimo 1/8 come predefinito, 1/16 opzionale) → pulizia (rimozione note brevissime, fusione di vibrati e portamenti, pause minime) → spartito MusicXML in Concert con armatura, metro, sillabe del testo sotto le note e accordi sopra.
9. Il **trasporto** per Si♭/Mi♭ avviene al momento della visualizzazione (stessa sorgente Concert), così spartito e accordi restano sempre coerenti.

### 7.3 Interfaccia (tablet)
- **Libreria**: elenco canzoni (titolo, artista, durata, stato elaborazione), ricerca, pulsante **Carica canzone** (file dal tablet/telefono o dal PC), indicatore "salvata offline".
- **Vista Suona** (schermo principale):
  - Barra in alto: **selettore strumento** (Concert / Si♭ / Mi♭ / Ukulele), modalità **Testo+accordi** ⇄ **Spartito** ⇄ **Entrambi** (spartito sopra, testo sotto).
  - **Testo+accordi**: righe grandi, riga corrente evidenziata e centrata, accordi in grassetto colorato sopra la parola, parola corrente sottolineata; con Ukulele, diagrammi dell'accordo corrente e del successivo.
  - **Spartito**: rendering nel browser (es. OpenSheetMusicDisplay [scelta di Claude]) con **cursore che segue la musica** e scorrimento automatico per sistema/riga.
  - Comandi in basso, grandi: ▶︎/⏸, −5 s / +5 s, **velocità** (50–100%, intonazione invariata), **voce guida** (cursore 0–100%), **loop A–B** (tocca inizio e fine).
  - **Conteggio d'attacco** (1-2-3-4 col metronomo) opzionale prima di partire.
  - Schermo sempre acceso durante la riproduzione (ripiego compatibile con HTTP, vedi §5).
- **Modalità Modifica**: tocca un accordo → scegli da una griglia (radice + tipo); trascina un accordo su un'altra parola; modifica il testo di una riga; ricalcola lo spartito con quantizzazione diversa (1/8 ⇄ 1/16) o con trasposizione d'ottava.
- **Scarica sul dispositivo**: pulsante su ogni canzone (e «scarica tutte»): su Android finisce nella libreria dell'app, su iPad come file `.leggio` da importare (§7.5).

### 7.5 Piattaforme e libreria sul dispositivo (uso senza PC)
Modello ripreso da **HORIZON** (repo `amicoen-ops/HORIZON`), che l'utente conosce: una sola interfaccia web, impacchettata con **Capacitor** per Android, pubblicata su **GitHub Pages** per iPad/iPhone/browser, compilata da **GitHub Actions**.

| Dispositivo | Come si usa | Elaborazione | Uso senza PC |
|---|---|---|---|
| **PC** (Windows) | browser su `http://localhost:8000` (pagina servita dal programma Leggio) | sì, è il PC | — |
| **Android** (tablet/telefono) | **app Leggio** (APK dalle Release di GitHub) | carica e scarica dal PC via Wi‑Fi (HTTP in chiaro permesso nell'app) | **libreria interna dell'app**: le canzoni scaricate restano nel dispositivo; schermo acceso nativo |
| **iPad / iPhone** | a casa: Safari sull'indirizzo del PC; fuori: **web app Leggio da GitHub Pages** aggiunta alla schermata Home | dal PC, come Android | la web app tiene la libreria nel dispositivo; le canzoni si **importano** come file `.leggio` scaricati dal PC (Safari → File → «Importa» in Leggio) |

- **Pacchetto canzone `.leggio`**: un file zip con base e voce (MP3/AAC ~160 kbps), `song.json` (testo con tempi, accordi, battute, tonalità), `melodia.musicxml`. Lo stesso formato per Android e iOS.
- In più, dal PC, per ogni canzone: **PDF** dello spartito con testo e accordi (Concert/Si♭/Mi♭), **PDF canzoniere** testo+accordi con diagrammi ukulele, **MP3 della base**.
- Nella libreria sul dispositivo le modifiche (accordi, testo) **non** sono previste in v1: si correggono sul PC e si riscarica.
- Vincolo tecnico noto: una pagina HTTPS (GitHub Pages) non può parlare con il PC in HTTP; per questo su iPad il passaggio PC → libreria avviene tramite file e non in diretta.

### 7.6 Aspetto grafico
Stile ripreso da HORIZON: **tema scuro** (sfondo `#14171c`/`#1c2027`, testo `#e8edf3`, accento giallo `#ffd21e`, ciano `#33e1ff`, verde `#19c37d`), caratteri **Oxanium / Rajdhani**, tasti grandi, testi dell'interfaccia in italiano con frasi semplici. Gli accordi sopra il testo in giallo accento, la riga corrente evidenziata.

### 7.7 Repository e compilazione
- Repository GitHub **nuovo e separato** da HORIZON `amicoen-ops/leggio`, **pubblico** con licenza «tutti i diritti riservati» come HORIZON. Contiene: programma per il PC (Python), interfaccia web, progetto Android (Capacitor), documentazione in italiano (`docs/funzioni/…` come in HORIZON).
- GitHub Actions: a ogni push su `main` compila l'**APK** firmato (nelle Release), pubblica la **web app** su GitHub Pages e prepara l'**installatore Windows** del programma PC (nelle Release).
- Nota: GitHub Pages su repository **privato** richiede un piano a pagamento; HORIZON è pubblico con licenza «tutti i diritti riservati».

### 7.4 Installazione sul PC
- Un **installatore/eseguibile per Windows** (o uno script a doppio clic) che prepara tutto (Python integrato, ffmpeg, modelli scaricati al primo avvio) e crea un'icona **"Avvia Leggio"**. Nessuna riga di comando per l'utente.
- Al primo avvio: richiesta di Windows Firewall per la rete privata spiegata in chiaro, poi QR code.

## 8. Lasciato al costruttore

- Scelta precisa delle librerie per beat, accordi, pitch e allineamento del testo — **le migliori per qualità**, licenze non commerciali ammesse — previa **prova comparativa su 5–10 canzoni reali** (italiane e inglesi, pop/rock/cantautorato) misurando: tempi su CPU, correttezza accordi a orecchio, leggibilità dello spartito.
- Euristiche di pulizia della melodia e scelta dell'ottava per Mi♭ (restare in estensione sax: alto scritto ~Si♭3–Fa6).
- Formato della coda lavori, gestione errori, pulizia dei file temporanei.
- Formato interno del `.leggio`, archiviazione nel dispositivo (IndexedDB / file system Capacitor), limiti di spazio su iPad.
- Struttura del codice, test, packaging dell'installatore.

## 9. Criteri di successo

- Con una canzone pop italiana tipica: base senza voce udibile solo come leggero residuo; testo trascritto con pochi errori; accordi principali corretti nella maggior parte delle battute; spartito leggibile a prima vista per un sassofonista amatoriale.
- Dal caricamento al "posso suonare" in ≤ ~10 minuti su PC normale.
- Si suona una canzone intera senza toccare il tablet.
