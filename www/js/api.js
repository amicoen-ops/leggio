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

// XHR, perché fetch non dà l'avanzamento dell'upload.
export function carica(file, opzioni = {}, suAvanzamento) {
  return new Promise((risolvi, rifiuta) => {
    const dati = new FormData();
    dati.append("file", file, file.name || "canzone");
    dati.append("togli_sax", String(!!opzioni.togliSax));
    dati.append("veloce", String(!!opzioni.veloce));
    dati.append("testo", opzioni.testo || "");
    dati.append("senza_internet", String(!!opzioni.senzaInternet));
    const x = new XMLHttpRequest();
    x.open("POST", "/api/canzoni");
    x.upload.onprogress = (e) => {
      if (suAvanzamento && e.lengthComputable) suAvanzamento(e.loaded / e.total);
    };
    x.onload = () => {
      let corpo = null;
      try { corpo = JSON.parse(x.responseText); } catch { /* non JSON */ }
      if (x.status >= 200 && x.status < 300) risolvi(corpo);
      else rifiuta(new Error(messaggio(x.status, corpo)));
    };
    x.onerror = () => rifiuta(new Error("Server non raggiungibile"));
    x.send(dati);
  });
}
