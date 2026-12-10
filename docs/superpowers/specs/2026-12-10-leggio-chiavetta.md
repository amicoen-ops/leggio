# Leggio su chiavetta (versione portatile) — progetto

Data: 2026-12-10. Stato: progetto, da costruire.

## Obiettivo

Portare Leggio su una chiavetta USB e usarlo su un altro PC (casa, papà) **senza installare niente** e senza diritti di amministratore: si inserisce la chiavetta, doppio clic sull'avviatore, si apre Leggio nel browser. Una sola chiavetta per **Windows 10/11 (64 bit)** e **Linux Fedora (x86_64)**.

Decisioni dell'utente (2026-12-10):
- **le due modalità insieme**: se sulla chiavetta ci sono i modelli, Leggio elabora anche canzoni nuove; altrimenti solo suona (libreria, Suona, spartito, mixer, Modifica, Stampa/PDF);
- **sistemi**: Windows e Linux Fedora.

## Com'è fatta la chiavetta

Aprendo la chiavetta si vedono **solo due icone**, e il nome di ciascuna dice quale lanciare (richiesta dell'utente, 2026-12-10):

```
LEGGIO (exFAT)
  ▶ Leggio - WINDOWS (doppio clic).cmd
  ▶ Leggio - LINUX Fedora (doppio clic, poi Esegui).sh
  .leggio/                    tutto il resto, cartella nascosta (vedi sotto)
    LEGGIMI.txt               come si usa, in italiano (aperto anche dall'avviatore al primo avvio)
    windows/python/           Python portatile per Windows (python-build-standalone 3.11) + librerie
    linux/python/             Python portatile per Linux x86_64 + librerie
    app/                      codice di Leggio (pc/leggio e www), uguale per i due sistemi
    modelli/                  pesi dei modelli (facoltativi: senza, solo modalità «suona»)
    canzoni/                  la libreria: viaggia con la chiavetta
    dati/                     impostazioni, ffmpeg estratto, cache (al posto di %LOCALAPPDATA%)
```

- **Cartella nascosta su tutti e due i sistemi**: il nome comincia con il punto (Linux la nasconde) e ha l'attributo «nascosto» di Windows (exFAT lo conserva). Così nella radice restano solo le due icone.
- **Windows**: doppio clic sul `.cmd`. L'icona del `.cmd` è quella standard di Windows; la chiavetta ha l'icona di Leggio (`autorun.inf` con `icon=`, solo grafica: Windows non esegue niente da solo).
- **Linux Fedora**: lo script `.sh` è eseguibile sulla chiavetta exFAT montata da Fedora. Con KDE (Dolphin, come sul muletto con Kinoite) doppio clic → «Esegui»; con GNOME (File) tasto destro → «Esegui come programma». Da terminale: `sh "/run/media/$USER/LEGGIO/▶ Leggio - LINUX Fedora (doppio clic, poi Esegui).sh"`. Il LEGGIMI lo spiega; il nome dell'icona lo ricorda.
- La prima volta ogni avviatore mostra due righe nella sua finestra: «Leggio parte, si apre il browser. Per chiudere Leggio chiudi questa finestra.»

- **File system exFAT**: lo leggono e scrivono sia Windows sia Fedora; FAT32 no (file oltre 4 GB, nomi), NTFS su Linux è meno sicuro.
- **Spazio (stima da verificare)**: librerie complete circa 2,5 GB per sistema, modelli circa 3,3 GB (separatori 1,2, melodia 0,4, Whisper 1,6, accordi 0,01), codice e Python 0,1 GB. Tutto: circa 8,5 GB più le canzoni → **chiavetta da 32 GB, USB 3**. Solo «suona» per i due sistemi: circa 1 GB.
- **Niente tracce sul PC ospite**: libreria, impostazioni e file temporanei nella chiavetta (`LEGGIO_DATI`, `TMP` puntati a `Leggio/dati`). Il browser ricorda solo le scelte della pagina (strumento, guida vista) come per qualsiasi sito.

## Avviatori

- Trovano la propria cartella, impostano `LEGGIO_DATI`, `LEGGIO_LIBRERIA`, `LEGGIO_MODELLI`, `PLAYWRIGHT_BROWSERS_PATH` (Chromium per i PDF automatici, se presente) e avviano `python -m leggio server --solo-locale` con il Python del sistema giusto.
- **Solo sul PC per impostazione predefinita** (`127.0.0.1`): sul PC ospite non si apre nessuna porta e Windows non chiede il firewall. Con l'opzione «anche dal tablet» (`Avvia Leggio (tablet).cmd`) ascolta in rete come oggi.
- Porta libera da 8000 in su; aprono il browser predefinito (`start` / `xdg-open`) su `http://localhost:<porta>`.
- La finestra resta aperta: chiuderla ferma Leggio. Messaggi in italiano.

## Modalità «suona» e «completa»

- All'avvio il server controlla le librerie (torch, audio-separator, faster-whisper, madmom) e i pesi (`pipeline.pesi_mancanti`). Se manca qualcosa, la pagina **nasconde «Carica canzone»** e mostra «Su questo PC Leggio può solo suonare: le canzoni nuove si elaborano su officina o con la cartella Drive». API: `GET /api/capacita` → `{"elabora": bool, "motivo": "..."}`.
- Le librerie pesanti si caricano già solo quando si elabora (verificato: `server/app.py` → `pipeline` importa i moduli, che importano torch e i modelli dentro le funzioni). Da confermare con una prova di avvio senza torch.

## Come si prepara la chiavetta

**Cartella di raccolta su Google Drive (creata il 2026-12-10, scelta dell'utente):** «Leggio - Chiavetta» nella radice di «Il mio Drive» di amicoen@gmail.com (privata). Contiene tutto il necessario, diviso come la chiavetta:

| Cartella | Cosa | Stato |
|---|---|---|
| `1 - modelli` | il contenuto di `pc\modelli` di officina (`separatori\`, `whisper\`, `rmvpe.pt`, `btc_model_large_voca.pt`), circa 3,3 GB | da caricare da officina (drive.google.com, trascinare) |
| `2 - programma Windows` | `leggio-windows.zip` | vuota fino alla fase 2 (workflow «Chiavetta») |
| `3 - programma Linux Fedora` | `leggio-linux.tar.gz` | vuota fino alla fase 2 |
| `4 - canzoni (facoltativo)` | cartelle di canzoni già elaborate da `Documenti\Leggio\canzoni` | facoltativa |

Più `LEGGIMI - cosa mettere qui.txt` con le stesse istruzioni. I modelli stanno su Drive e non in una Release perché il repository è pubblico e RMVPE non ha una licenza chiara. Il comando `leggio chiavetta` (fase 3) prenderà i modelli da qui o da `pc\modelli`.

1. **GitHub Actions** (workflow «Chiavetta», manuale e a ogni rilascio) costruisce due archivi **senza modelli** e senza canzoni, e li pubblica in una Release:
   - `leggio-windows.zip`: Python portatile Windows + librerie (madmom compilato sul runner Windows) + codice;
   - `leggio-linux.tar.gz`: lo stesso per Linux x86_64 (runner Ubuntu; glibc più vecchia di Fedora, quindi compatibile).
   Ogni archivio si prova sul runner: si estrae, si avvia il server, `GET /api/canzoni` e `GET /api/capacita` devono rispondere.
   I modelli **non** vanno in una Release pubblica: il repository è pubblico e il peso RMVPE non ha una licenza chiara (vedi `docs/prove/2026-12-confronto-modelli.md`).
2. **Su officina** un comando prepara la chiavetta:
   ```
   .venv\Scripts\python.exe -m leggio chiavetta E:\ [--senza-modelli] [--con-canzoni] [--solo-windows | --solo-linux]
   ```
   Scarica gli archivi dall'ultima Release (con sha256), li estrae, copia `pc\modelli` (se non `--senza-modelli`) e le canzoni scelte, scrive avviatori e LEGGIMI. Controlla lo spazio libero prima di cominciare e che la chiavetta sia exFAT.
3. **Aggiornare** la chiavetta: lo stesso comando sostituisce `app/` e le librerie, lascia `canzoni/`, `modelli/` e `dati/`.

## Rischi da verificare

- **exFAT su Fedora**: il Python portatile va eseguito da una chiavetta montata da udisks; se il montaggio fosse `noexec` serve copiare `linux/python` in una cartella temporanea del PC ospite (l'avviatore lo fa da solo, con un messaggio). Da provare sul muletto (Fedora Kinoite 45).
- **Visual C++ runtime** su Windows: python-build-standalone porta il suo; torch e onnxruntime potrebbero chiedere `msvcp140.dll`. Se manca sul PC ospite, si mettono le DLL ridistribuibili accanto al Python (consentito dalla licenza Microsoft).
- **Prestazioni**: da chiavetta USB 2 il caricamento dei modelli (1–2 GB) è lento; per suonare non cambia niente.
- **Antivirus** sul PC ospite: un `.cmd` che avvia Python da una chiavetta può essere segnalato. Si documenta.

## Fasi

1. Percorsi configurabili (`LEGGIO_DATI`, `LEGGIO_LIBRERIA`, `LEGGIO_MODELLI`), `--solo-locale`, `/api/capacita` e pagina senza «Carica canzone» in modalità suona. Test.
2. Workflow «Chiavetta» con i due archivi e la prova di avvio sul runner.
3. Comando `leggio chiavetta` su officina, avviatori, LEGGIMI.
4. Prova vera: PC di casa (Windows) e muletto (Fedora). Documentazione in `docs/funzioni/chiavetta.md`.

## Tailscale integrato (valutazione, 2026-12-10)

Richiesta dell'utente: valutare Tailscale dentro Leggio (il codice di Tailscale è open source, licenza BSD-3: si può includere e ridistribuire).

**Proposta: un piccolo «ponte» di Leggio costruito con `tsnet`** (la libreria Go di Tailscale per mettere un singolo programma nella rete Tailscale), compilato da GitHub Actions dal sorgente ufficiale `github.com/tailscale/tailscale` a una versione fissata (non da un file scaricato a mano: così la provenienza è verificabile).

- **Niente installazione, niente amministratore, niente driver di rete**: `tsnet` lavora «in userspace». Sul PC ospite (casa, papà) non si installa Tailscale e non cambia nulla nella rete del PC: è solo il ponte di Leggio a entrare nella tua rete Tailscale, come dispositivo `leggio-chiavetta` (su officina `leggio-officina`).
- **Espone solo Leggio**: il ponte inoltra alla porta locale di Leggio (127.0.0.1) e a nient'altro. Il PC resta isolato; con le ACL di Tailscale solo il tuo telefono raggiunge quel dispositivo.
- **HTTPS vero**: `tsnet` ottiene il certificato per il nome MagicDNS (`https://leggio-chiavetta.<tailnet>.ts.net`). La pagina diventa «contesto sicuro»: tornano il correttore d'intonazione a velocità ridotta e il blocco dello schermo standard (oggi in HTTP non ci sono).
- **Funziona ovunque**: telefono in 4G, PC ospite dietro qualsiasi router, senza aprire porte.
- **Anche su officina** al posto del Tailscale di sistema: officina resta più isolata, perché nella rete Tailscale entra solo Leggio e non tutto il PC.
- **Prima volta**: il ponte mostra un link (e un QR) per aggiungere il dispositivo al tuo account Tailscale; l'identità resta nella chiavetta (`.leggio/dati/tailscale/`), le volte dopo parte da solo. Se perdi la chiavetta: console Tailscale › Machines › rimuovi `leggio-chiavetta`.
- **Costo**: circa 30 MB per sistema (Windows e Linux), compilati in Actions; l'avviatore lo fa partire solo se c'è (opzione «anche da fuori casa»).

Rischi: l'antivirus del PC ospite può segnalare un eseguibile non firmato (si documenta); la cartella con l'identità Tailscale sulla chiavetta va trattata come una chiave (è revocabile dalla console); serve la rete verso i server di coordinamento di Tailscale (uscita HTTPS 443, di solito libera).

Fase in più (dopo la 2): `ponte/` in Go con `tsnet` (ListenTLS sulla 443 del nome MagicDNS → proxy verso 127.0.0.1:<porta di Leggio>), compilato per windows/amd64 e linux/amd64 nel workflow «Chiavetta», con la prova di avvio.
