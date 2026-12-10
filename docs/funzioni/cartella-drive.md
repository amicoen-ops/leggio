# Cartella di lavoro su Google Drive

## Cosa fa

Si caricano i file audio in una cartella di Google Drive e officina, da sola, prepara per ognuno una cartella con quello che serve per suonare con sax o tromba:

```
Leggio/
  originali/                    <- qui carichi i file da convertire (mp3, wav, m4a, flac, ogg…)
  output/
    <nome del file>/
      <nome> - base (Bb).mp3    base senza voce e senza cori
      <nome> - Sib.pdf          spartito per sax tenore e soprano, tromba
      <nome> - Mib.pdf          spartito per sax contralto e baritono
      LEGGIMI.txt               tonalità originale, spostamento, tonalità scritte
```

- **Tonalità comoda**: se la tonalità originale è scomoda per gli strumenti in Si♭ e Mi♭, tutta la canzone si sposta di qualche semitono (al massimo ±3), **base compresa**, così base e spartiti coincidono. Si sceglie lo spostamento che dà meno alterazioni in chiave sommando Si♭ e Mi♭ (a parità il più piccolo, poi verso il basso). In pratica le canzoni finiscono in Si♭ o Mi♭ Concert (maggiori) o Sol/Do minore: al massimo un'alterazione in chiave per strumento. Esempi: Si minore → Do minore (+1: Re minore per il Si♭, La minore per il Mi♭); Do → Si♭ (−2: Do per il Si♭, Sol per il Mi♭). Il nome della base dice la tonalità Concert, il LEGGIMI tutte le tonalità.
- **Base**: senza voce e senza cori, spostata con Rubber Band (alta qualità, velocità invariata).
- **Spartiti**: melodia semplice (al massimo una nota per quarto), accordi sopra e parole sotto; gli stessi PDF del menu ⋯ › Stampa / PDF, fatti da un browser senza finestra.
- La canzone entra anche nella **libreria di Leggio** (nella tonalità originale): si suona anche dall'app.
- Ogni file si lavora una volta. Se lo **sostituisci** in «originali» (data di modifica diversa) si rilavora e i file d'uscita si aggiornano. Se qualcosa va storto, nella sua cartella d'uscita compare **ERRORE.txt** con il motivo; le altre canzoni vanno avanti.
- Ogni 2 minuti officina guarda se ci sono file nuovi. Elaborare una canzone sul solo processore richiede tempo (anche più di mezz'ora per 4 minuti di canzone): i file si lavorano uno alla volta.

## Cosa non fa

- Non tocca né cancella i file in «originali».
- Non lavora file che non sono audio (immagini, documenti, sottocartelle).
- Non cambia la tonalità oltre ±3 semitoni (la base suonerebbe innaturale).

## Prima volta (su officina)

### 1. Librerie

Dalla cartella `pc`:

```powershell
.venv\Scripts\pip install --no-build-isolation -e ".[dev]"
.venv\Scripts\python.exe -m playwright install chromium
.venv\Scripts\python.exe -m leggio modelli
```

### 2. Accesso a Google Drive (una volta, circa 10 minuti)

Leggio usa le API ufficiali di Google Drive con un accesso che dai tu, solo al tuo account.

> **Stato al 10/12/2026 — punti 1-5 già fatti** (account amicoen@gmail.com):
>
> | Cosa | Valore |
> |---|---|
> | Progetto Google Cloud | «Leggio officina», ID `dotted-hope-517308-k3` |
> | Google Drive API | attivata |
> | App OAuth | «Leggio officina», tipo Esterno, **In produzione**; utente di prova amicoen@gmail.com |
> | Home page / privacy | https://amicoen-ops.github.io/leggio/ e `…/privacy.html` (ramo `gh-pages` di questo repo, GitHub Pages); dominio autorizzato `amicoen-ops.github.io` |
> | Client OAuth | «officina», tipo App desktop; JSON scaricato |
> | Cartelle su Drive | `Leggio/originali` e `Leggio/output` già create nella radice di «Il mio Drive» |
>
> Restano solo i punti 6 e 7, da fare su officina. Le pagine del ramo `gh-pages` servono solo perché Google pubblica l'app solo con home page e informativa privacy: senza, l'app resta «in test» e l'accesso scade ogni 7 giorni. Il client secret non è nel repository: `credentials.json` e `token.json` stanno in `%LOCALAPPDATA%\Leggio\drive\`, fuori dal progetto, e sono anche in `.gitignore` per sicurezza.

1. Vai su **console.cloud.google.com** (con l'account del Drive) › selettore dei progetti › **Nuovo progetto** › nome `Leggio` › Crea.
2. **API e servizi › Libreria** › cerca «Google Drive API» › **Abilita**.
3. **API e servizi › Schermata consenso OAuth** (o «Piattaforma Google Auth»): tipo **Esterno**, nome app `Leggio`, la tua email come supporto e contatto. In **Destinatari/Utenti di prova** aggiungi la tua email.
4. **Importante, se no l'accesso scade dopo 7 giorni**: nella stessa pagina, stato di pubblicazione › **Pubblica app** («In produzione»). Non serve la verifica di Google per l'uso personale: al consenso Google mostrerà «App non verificata» › *Avanzate* › *Vai a Leggio*.
5. **API e servizi › Credenziali › Crea credenziali › ID client OAuth** › tipo **App desktop** › nome `Leggio officina` › Crea › **Scarica JSON**.
6. Rinomina il file in `credentials.json` e mettilo in `%LOCALAPPDATA%\Leggio\drive\` (incolla il percorso nella barra di Esplora file; crea la cartella `drive` se non c'è).
7. Dalla cartella `pc`:

   ```powershell
   .venv\Scripts\python.exe -m leggio drive --accedi
   ```

   Si apre il browser: scegli l'account, dai il permesso a Leggio. Il programma crea su Drive `Leggio/originali` e `Leggio/output` se non ci sono.

L'accesso resta in `%LOCALAPPDATA%\Leggio\drive\token.json`: è come una password del tuo Drive, non va copiato né messo su GitHub (la cartella è fuori dal progetto). Per togliere l'accesso: myaccount.google.com › Sicurezza › Connessioni con app di terze parti › Leggio › Rimuovi; poi cancella `token.json`.

**Permesso chiesto**: `drive` (tutto il Drive). Serve perché un permesso più stretto non vede i file che carichi tu a mano in «originali». Leggio legge solo `Leggio/originali` e scrive solo in `Leggio/output`.

### 3. Avvio

```powershell
.venv\Scripts\python.exe -m leggio drive
```

Resta acceso e controlla ogni 2 minuti (`--intervallo 60` per cambiare; `--una-volta` per un solo giro). Può stare acceso insieme al server dell'app (`python -m leggio server`) in un'altra finestra.

Per farlo partire da solo all'accensione di officina: Utilità di pianificazione › Crea attività › Attivazione «All'accesso» › Azione: programma `C:\Users\LocalAdmin\leggio\pc\.venv\Scripts\python.exe`, argomenti `-m leggio drive`, «Inizio in» `C:\Users\LocalAdmin\leggio\pc`.

## Parte tecnica

- `pc/leggio/drive.py`: `ClienteDrive` sopra l'API v3 (cartelle, elenco, download a pezzi da 8 MB in un file temporaneo, upload «resumable» che aggiorna il file se il nome c'è già). Credenziali in `%LOCALAPPDATA%\Leggio\drive\` (`credentials.json`, `token.json`, permessi 600 dove si può); token rinnovato da solo.
- `pc/leggio/fabbrica.py`: `Fabbrica.giro()` elenca `originali`, lavora i file audio con id e data di modifica diversi da quelli in `%LOCALAPPDATA%\Leggio\fabbrica.json`; per ognuno `prepara_uscita()`: `pipeline.elabora` nella libreria (griglia 4), `semplifica.trasposizione_comoda`, `trasporta_song`, `trasporta_audio`, PDF, LEGGIMI. Gli errori di una canzone diventano `ERRORE.txt` e non fermano il giro; gli errori di rete fanno saltare il giro, che si ripete dopo.
- `pc/leggio/semplifica.py`: `alterazioni`, `costo` (alterazioni di Si♭ + Mi♭), `trasposizione_comoda` (−3…+3), `trasporta_song` (note, accordi, righe, tonalità; griglia 4; ottave automatiche), `trasporta_audio` (`pedalboard.time_stretch` con `pitch_shift_in_semitones`, mp3 V0).
- `pc/leggio/pdf.py`: server di Leggio solo su 127.0.0.1 (porta libera, thread), Chromium di Playwright senza finestra, pagina `#/stampa/{id}?tipo=spartito&strumento=sib`; si aspetta `data-pronta="spartito:sib"` sulla pagina, poi `page.pdf(A4)`. `LEGGIO_CHROMIUM` per usare un altro Chromium.
- La pagina di stampa accetta `?tipo=` e `?strumento=` nell'indirizzo (senza cambiare le scelte ricordate).
- Test: `pc/tests/test_fabbrica.py` (Drive finto in memoria, elaborazione finta, PDF veri con `-m e2e`).
