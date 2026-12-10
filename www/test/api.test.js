import test from "node:test";
import assert from "node:assert/strict";
import * as api from "../js/api.js";

function finto(risposte) {
  const chiamate = [];
  globalThis.fetch = async (url, opz = {}) => {
    chiamate.push({ url, ...opz });
    const r = risposte.shift();
    return {
      ok: r.stato < 400, status: r.stato,
      json: async () => r.corpo,
    };
  };
  return chiamate;
}

test("elenco e dettaglio: URL e metodo", async () => {
  const c = finto([{ stato: 200, corpo: [{ id: "a" }] }, { stato: 200, corpo: { id: "a b" } }]);
  assert.deepEqual(await api.elencoCanzoni(), [{ id: "a" }]);
  await api.canzone("a b");
  assert.equal(c[0].url, "/api/canzoni");
  assert.equal(c[1].url, "/api/canzoni/a%20b");
});

test("vista con strumento e doremi", async () => {
  const c = finto([{ stato: 200, corpo: {} }, { stato: 200, corpo: {} }]);
  await api.vista("x", "sib", true);
  await api.vista("x");
  assert.equal(c[0].url, "/api/canzoni/x/vista?strumento=sib&doremi=true");
  assert.equal(c[1].url, "/api/canzoni/x/vista");
});

test("elimina canzone e lavoro: DELETE, anche con 204", async () => {
  const c = finto([{ stato: 204 }, { stato: 204 }]);
  await api.elimina("x");
  await api.eliminaLavoro("j1");
  assert.equal(c[0].method, "DELETE");
  assert.equal(c[0].url, "/api/canzoni/x");
  assert.equal(c[1].url, "/api/lavori/j1");
});

test("lavori e urlFile", async () => {
  const c = finto([{ stato: 200, corpo: [] }]);
  assert.deepEqual(await api.lavori(), []);
  assert.equal(c[0].url, "/api/lavori");
  assert.equal(api.urlFile("x", "base.mp3"), "/api/canzoni/x/file/base.mp3");
});

test("salvaMixer: PUT JSON", async () => {
  const c = finto([{ stato: 200, corpo: { base: 0.5 } }]);
  await api.salvaMixer("x", { base: 0.5 });
  assert.equal(c[0].method, "PUT");
  assert.equal(c[0].url, "/api/canzoni/x/mixer");
  assert.equal(c[0].headers["Content-Type"], "application/json");
  assert.deepEqual(JSON.parse(c[0].body), { base: 0.5 });
});

test("errore HTTP: messaggio del server", async () => {
  finto([{ stato: 404, corpo: { errore: "Canzone non trovata" } }]);
  await assert.rejects(api.canzone("x"), { message: "Canzone non trovata" });
});

test("errore 422 di FastAPI e corpo non JSON: messaggio italiano", async () => {
  finto([{ stato: 422, corpo: { detail: [{ msg: "field required" }] } }]);
  await assert.rejects(api.lavori(), { message: "Richiesta non valida" });
  globalThis.fetch = async () => ({ ok: false, status: 500, json: async () => { throw new Error("x"); } });
  await assert.rejects(api.lavori(), { message: "Errore del server (500)" });
});

// carica() prima legge il file (asincrono), poi crea la richiesta: si aspetta che parta
const inviata = async () => { for (let i = 0; i < 20 && !XhrFinto.ultimo?.corpo; i++) await new Promise((r) => setTimeout(r, 1)); return XhrFinto.ultimo; };

class XhrFinto {
  static ultimo;
  constructor() { XhrFinto.ultimo = this; this.upload = {}; }
  open(m, u) { this.metodo = m; this.url = u; }
  send(corpo) { this.corpo = corpo; }
}

test("carica: multipart con i campi del server e avanzamento", async () => {
  globalThis.XMLHttpRequest = XhrFinto;
  const file = new Blob(["abc"], { type: "audio/mpeg" });
  const visti = [];
  XhrFinto.ultimo = null;
  const p = api.carica(file, { togliSax: true, veloce: false, testo: "ciao", senzaInternet: true }, (f) => visti.push(f));
  const x = await inviata();
  assert.equal(x.metodo, "POST");
  assert.equal(x.url, "/api/canzoni");
  assert.equal(x.corpo.get("file").size, 3); // il file letto, intero
  assert.equal(x.corpo.get("togli_sax"), "true");
  assert.equal(x.corpo.get("veloce"), "false");
  assert.equal(x.corpo.get("testo"), "ciao");
  assert.equal(x.corpo.get("senza_internet"), "true");
  x.upload.onprogress({ lengthComputable: true, loaded: 1, total: 4 });
  assert.deepEqual(visti, [0.25]);
  x.status = 202; x.responseText = JSON.stringify({ id: "j1" });
  x.onload();
  assert.deepEqual(await p, { id: "j1" });
});

test("carica: errore del server e errore di rete", async () => {
  globalThis.XMLHttpRequest = XhrFinto;
  XhrFinto.ultimo = null;
  const p = api.carica(new Blob(["a"]), {});
  await inviata();
  XhrFinto.ultimo.status = 413; XhrFinto.ultimo.responseText = JSON.stringify({ errore: "File troppo grande" });
  XhrFinto.ultimo.onload();
  await assert.rejects(p, { message: "File troppo grande" });
  XhrFinto.ultimo = null;
  const q = api.carica(new Blob(["a"]), {});
  await inviata();
  XhrFinto.ultimo.onerror();
  await assert.rejects(q, { message: "Server non raggiungibile" });
});

test("caricaLink: POST JSON con le opzioni", async () => {
  const c = finto([{ stato: 202, corpo: { id: "youtube-abc123", stato: "in_coda" } }]);
  const l = await api.caricaLink("  https://youtu.be/abc  ", { togliSax: true, testo: "la luna" });
  assert.equal(l.id, "youtube-abc123");
  assert.equal(c[0].url, "/api/canzoni/link");
  assert.equal(c[0].method, "POST");
  assert.equal(c[0].headers["Content-Type"], "application/json");
  assert.deepEqual(JSON.parse(c[0].body), {
    url: "https://youtu.be/abc", togli_sax: true, veloce: false, senza_internet: false, testo: "la luna",
  });
});

test("caricaLink: errore del server in italiano", async () => {
  finto([{ stato: 400, corpo: { errore: "Il link non è di YouTube." } }]);
  await assert.rejects(api.caricaLink("x"), /non è di YouTube/);
});

test("sembraLinkYoutube: come il server", () => {
  for (const u of ["https://www.youtube.com/watch?v=abc", "youtu.be/abc?si=x", "https://music.youtube.com/watch?v=a&list=b",
    "https://m.youtube.com/watch?v=a", "https://www.youtube.com/shorts/abc"]) {
    assert.equal(api.sembraLinkYoutube(u), true, u);
  }
  for (const u of ["", "ciao", "https://example.com/watch?v=a", "https://youtube.com.evil.it/watch?v=a",
    "https://www.youtube.com/", "https://www.youtube.com/playlist?list=PL1", "https://youtu.be/", "ftp://youtube.com/watch?v=a"]) {
    assert.equal(api.sembraLinkYoutube(u), false, u);
  }
});
