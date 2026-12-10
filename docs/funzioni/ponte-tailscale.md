# Ponte Tailscale di Leggio

## Cosa fa

Mette **Leggio, e solo Leggio**, nella tua rete Tailscale, senza installare Tailscale sul PC. Così dal telefono (con l'app Tailscale accesa) apri Leggio da qualsiasi posto, anche in 4G, e il PC resta isolato: nella rete Tailscale non entra il PC, entra solo il ponte, che inoltra a Leggio sul PC stesso (127.0.0.1).

- **Niente installazione, niente amministratore, niente driver di rete**: il ponte usa `tsnet` (la libreria ufficiale di Tailscale per un singolo programma), che lavora in «userspace».
- **HTTPS vero** se nella tua rete Tailscale sono attivi MagicDNS e i certificati HTTPS: `https://<nome>.<tua-rete>.ts.net`. In HTTPS la pagina è un «contesto sicuro»: tornano il correttore d'intonazione quando si rallenta e il blocco standard dello schermo.
- Sempre anche in chiaro, dentro la rete Tailscale: `http://<nome>:8000`.
- Funziona su Windows e su Linux (un solo file eseguibile per sistema, circa 30 MB).

## Cosa non fa

- Non installa Tailscale e non cambia le impostazioni di rete del PC.
- Non dà accesso a niente altro del PC: inoltra solo a `127.0.0.1:<porta di Leggio>`.
- Non funziona senza internet (serve per entrare nella rete Tailscale).

## Come si usa (officina, Windows)

1. Scarica `leggio-ponte-windows-amd64.exe` dall'ultima Release «Leggio ponte» del repository (controlla lo sha256 in `SHA256SUMS.txt`) e mettilo in `C:\Users\LocalAdmin\leggio\ponte\`.
2. Nella console di Tailscale (login.tailscale.com › DNS): attiva **MagicDNS** e **HTTPS Certificates** (una volta, per tutta la rete).
3. Avvia Leggio **solo sul PC**:
   ```powershell
   cd C:\Users\LocalAdmin\leggio\pc
   .venv\Scripts\python.exe -m leggio server --solo-locale
   ```
   Con `--solo-locale` Leggio ascolta solo su 127.0.0.1: dalla rete dell'ufficio/officina non si raggiunge, e Windows non chiede il firewall.
4. In un'altra finestra avvia il ponte:
   ```powershell
   C:\Users\LocalAdmin\leggio\ponte\leggio-ponte-windows-amd64.exe -nome leggio-officina
   ```
   La **prima volta** scrive un link `https://login.tailscale.com/...`: aprilo, entra con il tuo account e approva il dispositivo `leggio-officina`. Poi scrive gli indirizzi:
   - `https://leggio-officina.<tua-rete>.ts.net` (consigliato);
   - `http://leggio-officina:8000`.
5. Sul telefono: app Tailscale accesa, poi in Leggio scrivi `https://leggio-officina.<tua-rete>.ts.net` (o `leggio-officina:8000`) e tocca **Collegati**.

Le volte dopo basta avviare Leggio (punto 3) e il ponte (punto 4): il ponte ricorda l'identità.

Su Linux è lo stesso con `leggio-ponte-linux-amd64` (rendilo eseguibile: `chmod +x`).

### Opzioni

| Opzione | Predefinito | Cosa fa |
| --- | --- | --- |
| `-nome` | `leggio` | nome del dispositivo nella rete Tailscale |
| `-porta` | `8000` | porta di Leggio sul PC |
| `-porta-rete` | `8000` | porta in chiaro nella rete Tailscale (`0` = nessuna, solo HTTPS) |
| `-stato` | cartella utente `Leggio/tailscale` | dove resta l'identità del dispositivo |
| `-senza-https` | no | non offre HTTPS |

### Sicurezza

- L'identità del dispositivo è nella cartella `-stato` (su Windows `%APPDATA%\Leggio\tailscale`): **trattala come una chiave**. Se la perdi (o perdi la chiavetta): console Tailscale › Machines › `leggio-officina` › Remove.
- Per limitare chi lo raggiunge, nelle Access controls di Tailscale: solo il tuo telefono verso `leggio-officina`, porte 443 e 8000.
- Il ponte si compila da GitHub Actions dal sorgente ufficiale `tailscale.com` (versione scritta nel nome della Release, `go.mod`/`go.sum` allegati): non da file scaricati a mano.
- Officina resta più isolata che con Tailscale installato: nella rete entra solo il ponte, non tutto il PC.

## Parte tecnica

- Codice: `ponte/main.go` (Go). `tsnet.Server{Hostname, Dir}` → `Up` (stampa il link di login la prima volta) → `Listen(":8000")` in chiaro e `ListenTLS(":443")` con il certificato del nome MagicDNS → `httputil.ReverseProxy` verso `127.0.0.1:<porta>` (`FlushInterval` 100 ms per l'audio). Se Leggio non risponde: 502 con messaggio in italiano.
- Versione di Tailscale fissata: **tailscale.com v1.106.4** (`ponte/go.mod`, `ponte/go.sum`, dalla prima compilazione del 2026-12-10). Per aggiornarla: `go get tailscale.com@<versione>` e `go mod tidy` nella cartella `ponte`, poi push.
- Compilazione: `.github/workflows/ponte.yml` (Go stabile, `CGO_ENABLED=0`, `-trimpath -ldflags "-s -w"`), Windows e Linux amd64, Release «Leggio ponte 0.1.N (Tailscale vX)» con `SHA256SUMS.txt`, `go.mod`, `go.sum`. Alla prima compilazione si prende l'ultima versione di `tailscale.com`; poi `go.mod`/`go.sum` si copiano nel repository per fissarla.
- Server: `python -m leggio server --solo-locale` ascolta su `127.0.0.1` (niente QR del tablet).
- Nella chiavetta (vedi `docs/superpowers/specs/2026-12-10-leggio-chiavetta.md`) il ponte parte dall'avviatore con `-nome leggio-chiavetta -stato .leggio/dati/tailscale`.
