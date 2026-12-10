// Chiamate al server. Gli errori diventano Error con un messaggio italiano.

function messaggio(stato, corpo) {
  if (corpo && typeof corpo.errore === "string") return corpo.errore;
  if (corpo && corpo.detail !== undefined && stato === 422) return "Richiesta non valida";
  return `Errore del server (${stato})`;
}

async function chiedi(url, opzioni) {
  let r;
  try {
    r = await fetch(url, opzioni);
  } catch {
    throw new Error("Server non raggiungibile");
  }
  if (r.status === 204) return null;
  let corpo = null;
  try { corpo = await r.json(); } catch { /* corpo non JSON */ }
  if (!r.ok) throw new Error(messaggio(r.status, corpo));
  return corpo;
}

const enc = encodeURIComponent;

export const elencoCanzoni = () => chiedi("/api/canzoni");
export const canzone = (id) => chiedi(`/api/canzoni/${enc(id)}`);
export const lavori = () => chiedi("/api/lavori");
export const elimina = (id) => chiedi(`/api/canzoni/${enc(id)}`, { method: "DELETE" });
export const eliminaLavoro = (id) => chiedi(`/api/lavori/${enc(id)}`, { method: "DELETE" });
export const urlFile = (id, nome) => `/api/canzoni/${enc(id)}/file/${enc(nome)}`;

export function vista(id, strumento, doremi) {
  const q = new URLSearchParams();
  if (strumento) q.set("strumento", strumento);
  if (doremi) q.set("doremi", "true");
  const s = q.toString();
  return chiedi(`/api/canzoni/${enc(id)}/vista${s ? "?" + s : ""}`);
}

export const battute = (id) => chiedi(`/api/canzoni/${enc(id)}/spartito/battute`);

// MusicXML già trasportato per lo strumento, come testo.
export async function spartito(id, strumento) {
  const url = `/api/canzoni/${enc(id)}/spartito?strumento=${enc(strumento || "concert")}`;
  let r;
  try {
    r = await fetch(url);
  } catch {
    throw new Error("Server non raggiungibile");
  }
  if (!r.ok) {
    let corpo = null;
    try { corpo = await r.json(); } catch { /* corpo non JSON */ }
    throw new Error(messaggio(r.status, corpo));
  }
  return r.text();
}

// Modalità Modifica: { op, strumento, ... } (vedi pc/leggio/modifica.py)
export function modifica(id, richiesta) {
  return chiedi(`/api/canzoni/${enc(id)}/modifica`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(richiesta),
  });
}

export const ripristina = (id) => chiedi(`/api/canzoni/${enc(id)}/ripristina`, { method: "POST" });

export const impostazioniSpartito = (id, strumento) =>
  chiedi(`/api/canzoni/${enc(id)}/spartito/impostazioni?strumento=${enc(strumento || "concert")}`);

export function salvaMixer(id, volumi) {
  return chiedi(`/api/canzoni/${enc(id)}/mixer`, {
    method: "PUT",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(volumi),
  });
}

export const ERRORE_LETTURA =
  "Non riesco a leggere il file. Se è su Google Drive (o un'altra app cloud), scaricalo prima nel telefono e riprova dalla cartella Download.";

// Legge tutto il file prima di inviarlo. Su Android un file scelto da Google Drive
// arriva «remoto»: letto durante l'invio, l'invio si rompe e sembrava un server
// irraggiungibile. Letto prima, o funziona o dà un errore chiaro.
export async function leggiFile(file) {
  try {
    const dati = await file.arrayBuffer();
    if (file.size > 0 && dati.byteLength === 0) throw new Error("vuoto");
    return new Blob([dati], { type: file.type || "application/octet-stream" });
  } catch {
    throw new Error(ERRORE_LETTURA);
  }
}

// XHR, perché fetch non dà l'avanzamento dell'upload.
// Canzone da link YouTube: l'audio lo scarica officina (risposta subito, il lavoro va in coda).
export function caricaLink(url, opzioni = {}) {
  return chiedi("/api/canzoni/link", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      url: String(url || "").trim(),
      togli_sax: !!opzioni.togliSax, veloce: !!opzioni.veloce,
      senza_internet: !!opzioni.senzaInternet, testo: opzioni.testo || "",
    }),
  });
}

// Riconosce un link YouTube (stesse regole del server, per un aiuto immediato).
export function sembraLinkYoutube(testo) {
  let t = String(testo || "").trim();
  if (!t) return false;
  if (!t.includes("://")) t = "https://" + t;
  let u;
  try { u = new URL(t); } catch { return false; }
  const host = u.hostname.toLowerCase();
  if (!["http:", "https:"].includes(u.protocol)) return false;
  if (host === "youtu.be") return u.pathname.replace(/\//g, "") !== "";
  if (!["youtube.com", "www.youtube.com", "m.youtube.com", "music.youtube.com"].includes(host)) return false;
  if (u.pathname === "/watch") return u.searchParams.has("v");
  return /^\/(shorts|live)\/[^/]+\/?$/.test(u.pathname);
}

export async function carica(file, opzioni = {}, suAvanzamento) {
  const contenuto = await leggiFile(file);
  return new Promise((risolvi, rifiuta) => {
    const dati = new FormData();
    dati.append("file", contenuto, file.name || "canzone");
    dati.append("togli_sax", String(!!opzioni.togliSax));
    dati.append("veloce", String(!!opzioni.veloce));
    dati.append("testo", opzioni.testo || "");
    dati.append("senza_internet", String(!!opzioni.senzaInternet));
    const x = new XMLHttpRequest();
    x.open("POST", "/api/canzoni");
    let inviato = 0; // frazione già partita: dice a che punto si rompe l'invio
    x.upload.onprogress = (e) => {
      if (e.lengthComputable) inviato = e.loaded / e.total;
      if (suAvanzamento && e.lengthComputable) suAvanzamento(e.loaded / e.total);
    };
    x.onload = () => {
      let corpo = null;
      try { corpo = JSON.parse(x.responseText); } catch { /* non JSON */ }
      if (x.status >= 200 && x.status < 300) risolvi(corpo);
      else rifiuta(new Error(messaggio(x.status, corpo)));
    };
    x.onerror = () => rifiuta(new Error(inviato > 0
      ? `Invio interrotto al ${Math.round(inviato * 100)}% (${(contenuto.size / 1048576).toFixed(1)} MB): collegamento con il PC caduto`
      : "Server non raggiungibile"));
    x.send(dati);
  });
}
