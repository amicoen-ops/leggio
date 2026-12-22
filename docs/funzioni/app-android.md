# App Android di Leggio

## Cosa fa

**Senza PC né internet**: «Ascolta e suona» riconosce gli accordi dal microfono e costruisce il giro (vedi [ascolta.md](ascolta.md)).

Per il resto, l'app **Leggio** per telefono e tablet Android apre la pagina di Leggio servita dal programma sul PC, nella stessa rete Wi-Fi. È la stessa interfaccia del browser: libreria, Suona, spartito, mixer, Modifica, Stampa e guida. In più:

- **ricorda l'indirizzo del PC**: si scrive una volta sola;
- **lo schermo resta acceso** finché l'app è aperta (utile sul leggio), senza il trucco del video della pagina web;
- la pagina non finisce sotto la barra di stato, la barra di navigazione o la tastiera;
- ha l'icona di Leggio e una guida iniziale;
- **Stampa / PDF** funziona: il tasto «Stampa / Salva PDF» apre la stampa di Android, dove si sceglie «Salva come PDF» (la WebView di Android non ha la stampa del browser: l'app le dà `LeggioAndroid.stampa(titolo)`).

## Cosa non fa

- **Non elabora le canzoni**: lo fa il programma sul PC, che deve essere acceso. Le canzoni restano sul PC: senza PC funziona solo «Ascolta e suona» (la libreria interna dell'app, per suonare fuori casa, è un passo successivo: pacchetto `.leggio`, spec §7.5).
- Funziona solo nella rete di casa, in HTTP in chiaro, come la pagina nel browser.
- Non è sul Play Store: si installa dal file APK.

## Come si usa

1. Sul PC avviare Leggio (`python -m leggio server` dalla cartella `pc/`). Il programma scrive l'indirizzo, per esempio `http://192.168.1.20:8000`, e un QR code.
2. Installare l'APK sul telefono: aprire il file `Leggio-0.1.N.apk` (da Google Drive o dalla Release su GitHub) e permettere l'installazione da questa fonte quando Android lo chiede.
3. Aprire Leggio: la prima volta parte la guida (5 fumetti; «Salta» la chiude, il tasto **Guida** la fa rivedere).
4. Scrivere l'indirizzo del PC (bastano `192.168.1.20:8000`; senza porta si usa 8000) e toccare **Collegati**. L'app controlla che il PC risponda e apre Leggio.
5. Le volte dopo l'indirizzo è già scritto: basta **Collegati**. Con il tasto «indietro» di Android si torna alla schermata dell'indirizzo.

Se compare «Non trovo Leggio a questo indirizzo»: il programma è acceso sul PC? Il telefono è sulla stessa rete Wi-Fi (non in 4G/5G)? Su Windows, la prima volta, bisogna consentire l'accesso per le **reti private** nell'avviso del firewall.

## Aggiornamenti e firma

Ogni push su `main` che tocca l'app compila un APK nuovo (workflow «Compila APK», `.github/workflows/apk.yml`) e lo pubblica in una Release **«Leggio Android 0.1.N»** (pre-release). La versione è `0.1.<numero della compilazione>`.

- **Senza il secret `KEYSTORE_PASSWORD`** l'APK è firmato con una chiave di prova diversa a ogni compilazione: funziona, ma **per aggiornarlo bisogna prima disinstallare** la versione vecchia (si perdono l'indirizzo salvato e i giri di «Ascolta e suona»).
- **Con il secret** la chiave è sempre la stessa e gli aggiornamenti si installano sopra. Per attivarlo: su GitHub, repository `amicoen-ops/leggio` › *Settings* › *Secrets and variables* › *Actions* › *New repository secret*, nome `KEYSTORE_PASSWORD`, una password lunga a scelta (da conservare). Alla compilazione successiva il workflow crea la chiave, la cifra con quella password in `keystore/leggio.keystore.enc` e la salva su `main`; da lì in poi la usa sempre. Dopo il passaggio alla chiave fissa serve un'ultima disinstallazione.

## Parte tecnica

- **Capacitor 9** (`package.json`, `capacitor.config.json`), Node 24 e Java 21. `webDir` è `app/`: `index.html` e `collega.js` (schermata dell'indirizzo e guida), con i caratteri copiati in `app/fonts/` (nessuna risorsa da internet).
- `server.androidScheme = "http"` e `cleartext = true` (`network_security_config.xml` permette l'HTTP in chiaro): la pagina del PC è in HTTP. `allowNavigation: ["*"]`: l'indirizzo del PC si apre dentro l'app e non nel browser.
- Il controllo «il PC risponde?» è un `fetch` di `/api/canzoni` con `mode: "no-cors"` e 5 s di attesa: il server non manda intestazioni CORS, ma una risposta (anche opaca) vuol dire che all'indirizzo c'è qualcuno.
- `MainActivity.java`: `FLAG_KEEP_SCREEN_ON`, spazi per barre di sistema, ritaglio dello schermo e tastiera (`WindowInsetsCompat`), e l'interfaccia JavaScript `LeggioAndroid.stampa(titolo)` che apre `PrintManager` con `createPrintDocumentAdapter` della WebView (A4).
- Collegamento da fuori casa: con **Tailscale** sul PC e sul telefono si scrive l'indirizzo Tailscale del PC (`100.x.y.z:8000` o il nome MagicDNS, es. `officina:8000`). Sul PC basta una regola del firewall che apra la porta 8000 solo alla rete Tailscale: `New-NetFirewallRule -DisplayName "Leggio (solo Tailscale)" -Direction Inbound -Protocol TCP -LocalPort 8000 -RemoteAddress 100.64.0.0/10 -Action Allow -Profile Any`.
- Icona e schermata d'avvio generate da `www/icona.svg` (sfondo `#14171c`).
- In `localStorage` dell'app: `leggio.app.indirizzo` e `leggio.app.guida`.
- Test: `www/test/app-collega.test.js` (`normalizzaIndirizzo`, `indirizzoBreve`) con `node --test "www/test/*.test.js"`.

Per compilare in locale servono Android SDK e Java 21: `npm ci`, `npm run sync`, poi in `android/` `./gradlew assembleRelease`.
