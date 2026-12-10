"""Collegamento a Google Drive (API ufficiale) per la cartella di lavoro Leggio.

Credenziali e accesso restano sul PC, mai nel repository:
- %LOCALAPPDATA%\\Leggio\\drive\\credentials.json: il «client OAuth per app desktop»
  creato una volta nella Google Cloud Console (vedi docs/funzioni/cartella-drive.md);
- %LOCALAPPDATA%\\Leggio\\drive\\token.json: l'accesso dato dall'utente la prima volta
  (`python -m leggio drive --accedi` apre il browser per il consenso).

Permesso chiesto: `drive` (leggere i file caricati a mano in «originali» e scrivere
in «output»; un permesso più stretto non vede i file messi dall'utente).
"""
from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

PERMESSI = ["https://www.googleapis.com/auth/drive"]
CARTELLA = "application/vnd.google-apps.folder"
MIME_AUDIO = (".mp3", ".wav", ".m4a", ".flac", ".ogg", ".aac", ".wma")


class ErroreDrive(RuntimeError):
    """Problema con Google Drive (messaggio in italiano)."""


def cartella_credenziali() -> Path:
    base = os.environ.get("LOCALAPPDATA") or str(Path.home() / ".local" / "share")
    return Path(base) / "Leggio" / "drive"


@dataclass
class FileDrive:
    id: str
    nome: str
    mime: str
    modificato: str
    dimensione: int = 0

    @property
    def audio(self) -> bool:
        return self.mime.startswith("audio/") or self.nome.lower().endswith(MIME_AUDIO)


def _credenziali(interattivo: bool):
    from google.auth.transport.requests import Request
    from google.oauth2.credentials import Credentials

    cartella = cartella_credenziali()
    token = cartella / "token.json"
    client = cartella / "credentials.json"
    cred = None
    if token.is_file():
        cred = Credentials.from_authorized_user_file(str(token), PERMESSI)
    if cred and cred.valid:
        return cred
    if cred and cred.expired and cred.refresh_token:
        try:
            cred.refresh(Request())
        except Exception as e:
            if not interattivo:
                raise ErroreDrive("L'accesso a Google Drive è scaduto o revocato: "
                                  "rifai «python -m leggio drive --accedi».") from e
            cred = None
    if not (cred and cred.valid):
        if not interattivo:
            raise ErroreDrive("Leggio non ha ancora l'accesso a Google Drive: "
                              "lancia una volta «python -m leggio drive --accedi».")
        if not client.is_file():
            raise ErroreDrive(f"Manca il file del client OAuth: mettilo in {client} "
                              "(vedi docs/funzioni/cartella-drive.md).")
        from google_auth_oauthlib.flow import InstalledAppFlow
        flusso = InstalledAppFlow.from_client_secrets_file(str(client), PERMESSI)
        cred = flusso.run_local_server(port=0, open_browser=True,
                                       authorization_prompt_message="Apro il browser per dare a Leggio "
                                       "l'accesso a Google Drive: {url}",
                                       success_message="Fatto: puoi chiudere questa pagina e tornare a Leggio.")
    cartella.mkdir(parents=True, exist_ok=True)
    token.write_text(cred.to_json(), encoding="utf-8")
    try:
        os.chmod(token, 0o600)
    except OSError:
        pass
    return cred


class ClienteDrive:
    """Le poche operazioni che servono, sopra l'API v3 di Drive."""

    def __init__(self, interattivo: bool = False, servizio=None):
        if servizio is None:
            from googleapiclient.discovery import build
            servizio = build("drive", "v3", credentials=_credenziali(interattivo),
                             cache_discovery=False)
        self.s = servizio

    @staticmethod
    def _q(testo: str) -> str:
        return testo.replace("\\", "\\\\").replace("'", "\\'")

    def _elenco(self, q: str) -> list[FileDrive]:
        out, pagina = [], None
        while True:
            r = self.s.files().list(q=q, spaces="drive", pageToken=pagina, pageSize=200,
                                    fields="nextPageToken, files(id, name, mimeType, modifiedTime, size)"
                                    ).execute()
            out += [FileDrive(f["id"], f["name"], f["mimeType"], f.get("modifiedTime", ""),
                              int(f.get("size") or 0)) for f in r.get("files", [])]
            pagina = r.get("nextPageToken")
            if not pagina:
                return out

    def cartella(self, nome: str, genitore: str = "root", crea: bool = True) -> str:
        """Id della cartella `nome` dentro `genitore` (la crea se manca e `crea`)."""
        trovate = self._elenco(f"name = '{self._q(nome)}' and mimeType = '{CARTELLA}' "
                               f"and '{genitore}' in parents and trashed = false")
        if trovate:
            return trovate[0].id
        if not crea:
            raise ErroreDrive(f"Cartella «{nome}» non trovata su Google Drive")
        return self.s.files().create(body={"name": nome, "mimeType": CARTELLA, "parents": [genitore]},
                                     fields="id").execute()["id"]

    def file(self, cartella: str) -> list[FileDrive]:
        return [f for f in self._elenco(f"'{cartella}' in parents and trashed = false")
                if f.mime != CARTELLA]

    def scarica(self, file_id: str, destinazione: Path) -> Path:
        from googleapiclient.http import MediaIoBaseDownload

        destinazione = Path(destinazione)
        tmp = destinazione.with_name(f".{destinazione.name}.scarico")
        with open(tmp, "wb") as f:
            giu = MediaIoBaseDownload(f, self.s.files().get_media(fileId=file_id), chunksize=8 << 20)
            fatto = False
            while not fatto:
                _, fatto = giu.next_chunk()
        os.replace(tmp, destinazione)
        return destinazione

    def carica(self, percorso: Path, cartella: str, mime: str, nome: str | None = None) -> str:
        """Carica il file nella cartella; se c'è già un file con lo stesso nome lo aggiorna."""
        from googleapiclient.http import MediaFileUpload

        nome = nome or Path(percorso).name
        media = MediaFileUpload(str(percorso), mimetype=mime, resumable=True)
        esistenti = [f for f in self.file(cartella) if f.nome == nome]
        if esistenti:
            return self.s.files().update(fileId=esistenti[0].id, media_body=media,
                                         fields="id").execute()["id"]
        return self.s.files().create(body={"name": nome, "parents": [cartella]},
                                     media_body=media, fields="id").execute()["id"]
