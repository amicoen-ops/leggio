// Suoni e loop sul telefono (IndexedDB) e catalogo da cui scaricarli.
export const CATALOGO = "https://raw.githubusercontent.com/amicoen-ops/leggio/main/catalogo/";
const COPIA = "leggio.suoni.elenco";

let base = null;
function apri() {
  base ??= new Promise((ok, no) => {
    const r = indexedDB.open("leggio-suoni", 1);
    r.onupgradeneeded = () => r.result.createObjectStore("voci", { keyPath: "id" });
    r.onsuccess = () => ok(r.result);
    r.onerror = () => { base = null; no(new Error("La memoria del telefono non è disponibile.")); };
  });
  return base;
}
async function fai(modo, azione) {
  const db = await apri();
  return new Promise((ok, no) => {
    const t = db.transaction("voci", modo), r = azione(t.objectStore("voci"));
    t.oncomplete = () => ok(r.result);
    t.onerror = t.onabort = () => no(new Error("Il telefono non ha salvato: memoria piena o non disponibile."));
  });
}
export const tutte = () => fai("readonly", (s) => s.getAll());
export const metti = (voce) => fai("readwrite", (s) => s.put(voce));
export const togli = (id) => fai("readwrite", (s) => s.delete(id));

const FILE = /^(loop|strumenti)\/[a-z0-9-]+\.(ogg|bin)$/;
const numero = (x, da, a) => Number.isFinite(x) && x >= da && x <= a;
// Il catalogo arriva dalla rete: le voci fatte male si saltano.
export function voceValida(v) {
  return !!v && /^[a-z0-9-]{1,60}$/.test(v.id) && [v.nome, v.descrizione, v.fonte].every((t) => typeof t === "string" && t.length < 200)
    && FILE.test(v.file) && /^[0-9a-f]{64}$/.test(v.sha256) && numero(v.byte, 1, 2e7)
    && (v.tipo === "loop" ? numero(v.bpm, 30, 300) && Number.isInteger(v.battiti) && numero(v.battiti, 1, 256)
      : v.tipo === "strumento" && ["basso", "chitarra"].includes(v.parte) && FILE.test(v.anteprima) && Array.isArray(v.pezzi) && v.pezzi.length > 0
        && v.pezzi.every((p) => Array.isArray(p) && p.length === 3 && numero(p[0], 0, 127) && p.every(Number.isInteger) && p[1] >= 0 && p[2] > 0 && p[1] + p[2] <= v.byte));
}

// {voci, vecchio}: vecchio = senza rete, elenco dell'ultima volta.
export async function catalogo() {
  try {
    const r = await fetch(`${CATALOGO}elenco.json`, { cache: "no-cache" });
    if (!r.ok) throw new Error();
    const voci = (await r.json()).voci.filter(voceValida);
    try { localStorage.setItem(COPIA, JSON.stringify(voci)); } catch { /* senza copia */ }
    return { voci, vecchio: false };
  } catch {
    try { return { voci: JSON.parse(localStorage.getItem(COPIA) || "[]").filter(voceValida), vecchio: true }; } catch { return { voci: [], vecchio: true }; }
  }
}

export async function file(percorso) {
  let r;
  try { r = await fetch(CATALOGO + percorso); } catch { throw new Error("Non riesco a scaricare: controlla la connessione."); }
  if (!r.ok) throw new Error(`Non riesco a scaricare (errore ${r.status}).`);
  return r.arrayBuffer();
}

// Scarica, controlla che il file sia quello del catalogo e lo tiene sul telefono.
export async function scarica(v, dati) {
  dati ??= await file(v.file);
  const impronta = [...new Uint8Array(await crypto.subtle.digest("SHA-256", dati))].map((b) => b.toString(16).padStart(2, "0")).join("");
  if (impronta !== v.sha256) throw new Error("Il file scaricato è rovinato: riprova.");
  const { id, tipo, parte, nome, descrizione, bpm, battiti, fonte, pezzi } = v;
  await metti({ id, tipo, parte, nome, descrizione, bpm, battiti, fonte, pezzi, semitoni: 0, quando: Date.now(), dati });
}
