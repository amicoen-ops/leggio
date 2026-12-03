# Leggio — mixer delle tracce (design)

Data: 2026-12-03. Si aggiunge al progetto generale `2026-12-03-leggio-design.md`.

## 1. Intento e perché

L'utente suona il sax sopra la base. Due cose gli danno fastidio:

- **il sax originale**: nei brani dove c'è già un sax, suona la stessa parte che vuole suonare lui;
- **i cori**: coprono la melodia. Non vuole toglierli del tutto, vuole **abbassarli**.

Vuole quindi un **mixer**: un cursore di volume per ogni traccia della canzone, da regolare mentre suona sul tablet.

## 2. Obiettivi

- Per ogni canzone elaborata, tracce separate e sincronizzate. **Voce solista** e **cori** ci sono sempre.
  **Sax** e **base senza sax** ci sono solo se l'utente lo chiede per quella canzone.
- Con tutti i cursori al 100% si deve sentire la canzone originale: le tracce sommate ricostruiscono il mix.
- La melodia (spartito) e l'aggancio del testo usano la **voce solista**, non più voce + cori.
  I cori confondono la lettura dell'altezza. Va verificato che il risultato migliori.
- Funziona anche senza PC: le tracce si scaricano sul dispositivo con la canzone.

## 3. Non obiettivi (per ora)

- Separare batteria, basso, piano e chitarra. L'utente non l'ha chiesto, e i modelli a 6 tracce
  mettono il sax in "altro" insieme a synth e fiati, quindi non lo isolano.
- Effetti (equalizzatore, riverbero) e panoramica destra/sinistra.
- Riconoscere da solo se in una canzone c'è un sax.

## 4. Anti-obiettivi

- Tracce che vanno fuori tempo fra loro, anche di poco, durante la riproduzione, il cambio di velocità o il loop A–B.
- Togliere qualcosa che l'utente vuole sentire senza che lui possa rimetterlo.
- Rallentare le canzoni senza sax con un passaggio inutile.

## 5. Vincoli

- PC di casa, solo processore (CPU). Si usano gli stessi strumenti del motore (`audio-separator`, impostazioni `overlap 2`).
  Con `overlap 8` predefinito è circa 4 volte più lento.
- Repository pubblico: nessun audio o testo di canzoni nel repository.
- `song.json` resta compatibile: le canzoni elaborate prima si aprono ancora, con le sole tracce che hanno.

## 6. Approcci considerati

| | Cosa | Pro | Contro |
|---|---|---|---|
| **A — mirato (scelto)** | Voce → solista + cori (modello karaoke RoFormer). Base → sax + resto (modello legni) | Fa esattamente le due cose chieste; i cori migliorano anche la melodia | Il modello dei legni è vecchio (VR) |
| B — 6 tracce | A più batteria, basso, piano, chitarra, altro | Mixer completo | Il sax resta in "altro"; tempo +15–20 min; non era la richiesta |
| C — tutto a richiesta | Come A, ma anche i cori solo se richiesti | Più veloce | La melodia non migliorerebbe di default |

**Scelto A.** I cori si separano sempre; il sax solo a richiesta, per canzone.
Prova su Mr. Saxobeat (2026-12-03): all'ascolto dell'utente il sax è sparito dalla base e cori e solista sono separati bene.

## 7. Come è fatto

### 7.1 Motore (PC)

Dopo la separazione voce/base attuale si aggiungono due passi.

1. **"Separo i cori"** (sempre). Modello `mel_band_roformer_karaoke_aufr33_viperx_sdr_10.1956.ckpt`
   applicato a `voce.wav`. Produce `voce_solista.wav` e `cori.wav`.
2. **"Tolgo il sax"** (solo con l'opzione `togli_sax`). Modello `17_HP-Wind_Inst-UVR.pth`
   applicato a `base.wav`. Produce `sax.wav` e `base_senza_sax.wav`.

L'opzione `togli_sax` si aggiunge a `Opzioni`, al comando (`--togli-sax`) e più avanti al modulo di caricamento sul tablet.

**Melodia e testo.** RMVPE e l'aggancio del testo (stable-ts, Whisper di riserva) lavorano su `voce_solista.wav`.
Se il risultato peggiora (verifica su almeno 2 canzoni: numero di note, salti d'ottava, parole agganciate), si torna a `voce.wav`.

**Accordi e tempo.** Restano sulla base completa (`base.wav`): togliere il sax non deve cambiare gli accordi.

**File nella cartella della canzone.** Oltre agli attuali:

- `voce_solista.mp3` e `cori.mp3`, sempre;
- `sax.mp3` e `base_senza_sax.mp3`, solo con `togli_sax`.

`base.mp3` e `voce.mp3` restano, per compatibilità e come ripiego.

**`song.json`.** Si aggiunge l'elenco `tracce`, che dice al mixer cosa suonare. È un insieme di tracce che sommate ricostruiscono il mix:

- senza sax: base, voce solista, cori;
- con sax: base senza sax, sax, voce solista, cori.

Ogni traccia ha `id`, nome in italiano, file e volume predefinito.
Valori proposti (scelta di Claude, modificabili dall'utente):

| Traccia | Volume predefinito | Perché |
|---|---|---|
| base / base senza sax | 100% | |
| sax | 0% | l'utente l'ha chiesto apposta per suonare lui |
| cori | 30% | abbassati, non tolti |
| voce solista | 0% | è la "voce guida" già prevista nel progetto generale |

Le canzoni vecchie senza `tracce` mostrano base e voce come oggi.

**Avanzamento e tempo.** I pesi dei passi si ricalcolano.
Stima sul PC dell'utente per una canzone di 4 minuti:

| Passo | Tempo in più |
|---|---|
| cori | 10–14 min |
| sax | 4–5 min |

Il tempo totale con "alta" e sax arriva a circa 30–35 minuti.

**Controllo.** Si confronta la somma delle tracce con l'originale (residuo in dB) e la si annota nelle prove.

### 7.2 Mixer sul tablet (con il piano 2, interfaccia)

- Un cursore per traccia, con il nome grande. Sostituisce e generalizza il cursore "voce guida".
- Tasto **muto** per traccia. Il volume si ricorda per canzone.
- Riproduzione sincronizzata nel browser (Web Audio). Velocità, loop A–B e salti ±5 s valgono per tutte le tracce insieme.
- La libreria offline scarica le tracce dell'elenco `tracce`. I file di ripiego si scaricano solo se `tracce` manca.

## 8. Lasciato al costruttore

- I nomi esatti dei campi in `song.json` e i volumi predefiniti finali.
- Come cambiare velocità mantenendo l'intonazione su più tracce insieme: per esempio
  sommare le tracce con i loro volumi e allungare una volta sola. Questo riguarda il piano 2.
- Dove mettere i pesi dei due modelli nuovi (`pc/modelli/separatori`) e il controllo all'avvio che ci siano.

## 9. Criteri di successo

- Su una canzone con sax, sax spento e cori al 30%: l'utente suona sopra senza sentire il sax originale
  e sente ancora i cori in sottofondo.
- Tutti i cursori al 100%: non si nota differenza rispetto all'originale.
- La melodia letta dalla voce solista non è peggiore di quella attuale su almeno 2 canzoni.

## 10. Decisioni di Claude dopo la verifica del costruttore

- **Cosa costruisce questo lavoro.** Solo il motore (§7.1). L'elenco `tracce` in `song.json` diventa
  il contratto per il piano 2, che costruirà il mixer sul tablet (§7.2) e la libreria offline.
- **Aggiungere tracce a una canzone già elaborata.** Per ora si rielabora tutta la canzone con l'opzione
  giusta. Non si tengono i WAV intermedi. Un comando "aggiungi tracce" si farà se serve.
- **Qualità "veloce".** Salta la separazione dei cori: restano `base` e `voce`, e la melodia usa `voce.wav`.
  Il sax si può togliere anche in "veloce", se richiesto. Quindi `tracce` può contenere 2, 3 o 4 tracce.
- **Melodia dalla voce solista.** La decisione si prende una volta sola, misurando su almeno 2 canzoni di prova.
  Non diventa un'opzione permanente. Conta come peggiorare: meno note riconosciute di oltre il 10%,
  oppure più salti d'ottava. L'ascolto finale lo fa l'utente.
- **Somma uguale all'originale.** Il modello produce la traccia principale (voce solista, sax).
  La traccia complementare si calcola per sottrazione: `cori = voce − voce solista`,
  `base senza sax = base − sax`. Così la somma ricostruisce sempre il mix; gli eventuali artefatti
  restano nella traccia complementare. Il residuo si misura e si annota.
