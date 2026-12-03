import test from "node:test";
import assert from "node:assert/strict";
import { Lettore, tracceDaCanzone, creaCorrettore } from "../js/lettore.js";
import { Correttore } from "../js/intonazione.js";
import { urlFile } from "../js/api.js";

// --- AudioContext finto: registra sorgenti, start(when, offset), stop, collegamenti.

function nodo(tipo) {
  return {
    tipo, uscite: [],
    connect(d) { this.uscite.push(d); return d; },
    disconnect(d) { this.uscite = d === undefined ? [] : this.uscite.filter((x) => x !== d); },
  };
}

function contestoFinto({ durata = 60, scriptProcessor = false } = {}) {
  const ctx = {
    currentTime: 0, sampleRate: 44100, sorgenti: [], decodificati: [],
    destination: nodo("destinazione"),
    createGain() { const g = nodo("gain"); g.gain = { value: 1 }; return g; },
    createBufferSource() {
      const s = nodo("sorgente");
      s.buffer = null;
      s.playbackRate = { value: 1 };
      s.start = (when = 0, offset = 0) => { s.avvio = { when, offset }; };
      s.stop = (when = 0) => { s.fine = when; };
      ctx.sorgenti.push(s);
      return s;
    },
    async decodeAudioData(dati) {
      const b = { duration: durata, numberOfChannels: 2, sampleRate: 44100, url: dati.url };
      ctx.decodificati.push(b);
      return b;
    },
  };
  ctx.oscillatori = [];
  ctx.chiuso = false;
  ctx.createOscillator = () => {
    const o = nodo("oscillatore");
    o.frequency = { value: 440 };
    o.start = (when = 0) => { o.avvio = when; };
    o.stop = (when = 0) => { o.fine = when; };
    ctx.oscillatori.push(o);
    return o;
  };
  ctx.close = async () => { ctx.chiuso = true; };
  if (scriptProcessor) {
    ctx.createScriptProcessor = (n, i, o) => { const p = nodo("processore"); p.dimensione = n; return p; };
  }
  return ctx;
}

function fetchFinto() {
  const chiamate = [];
  globalThis.fetch = async (url) => {
    chiamate.push(url);
    return { ok: true, status: 200, arrayBuffer: async () => ({ url }) };
  };
  return chiamate;
}

// Timer finti legati al tempo del contesto: scorri(t) porta il contesto a t e fa scattare i timer.
function timerFinti(ctx) {
  let attesi = [];
  let n = 0;
  return {
    setTimeout(f, ms) { n += 1; attesi.push({ id: n, quando: ctx.currentTime + ms / 1000, f }); return n; },
    clearTimeout(id) { attesi = attesi.filter((x) => x.id !== id); },
    scorri(t) {
      for (;;) {
        attesi.sort((x, y) => x.quando - y.quando);
        const prossimo = attesi[0];
        if (!prossimo || prossimo.quando > t) break;
        attesi.shift();
        ctx.currentTime = Math.max(ctx.currentTime, prossimo.quando);
        prossimo.f();
      }
      ctx.currentTime = t;
    },
    get quanti() { return attesi.length; },
  };
}

const TRE = [
  { id: "base", url: "/a/base.mp3", volume: 1 },
  { id: "voce", url: "/a/voce.mp3", volume: 0.3 },
  { id: "cori", url: "/a/cori.mp3", volume: 0 },
];

async function pronto(opz = {}) {
  const ctx = contestoFinto(opz);
  const timer = timerFinti(ctx);
  fetchFinto();
  const l = new Lettore(ctx, timer);
  await l.carica(opz.tracce || TRE);
  return { ctx, timer, l };
}

// Sorgenti ancora vive (non fermate prima di t).
const vive = (ctx, t) => ctx.sorgenti.filter((s) => s.avvio && (s.fine === undefined || s.fine > t));

function partonoInsieme(gruppo, n, when, offset) {
  assert.equal(gruppo.length, n);
  for (const s of gruppo) {
    assert.ok(Math.abs(s.avvio.when - when) < 1e-9, `when ${s.avvio.when} != ${when}`);
    assert.ok(Math.abs(s.avvio.offset - offset) < 1e-9, `offset ${s.avvio.offset} != ${offset}`);
  }
  assert.equal(new Set(gruppo.map((s) => s.buffer)).size, n, "ogni sorgente ha il suo buffer");
}

const circa = (a, b, eps = 1e-6) => assert.ok(Math.abs(a - b) < eps, `${a} != ${b}`);

test("test_sorgenti_partono_insieme", async () => {
  const { ctx, timer, l } = await pronto();
  assert.equal(l.durata, 60);
  assert.equal(l.inRiproduzione, false);
  l.play();
  assert.equal(l.inRiproduzione, true);
  partonoInsieme(ctx.sorgenti, 3, 0, 0);
  // ogni sorgente passa dal suo gain
  for (const s of ctx.sorgenti) assert.equal(s.uscite[0].tipo, "gain");

  timer.scorri(5);
  circa(l.tempo, 5);
  l.vaiA(12);
  const dopo = ctx.sorgenti.slice(3);
  partonoInsieme(dopo, 3, 5, 12);
  for (const s of ctx.sorgenti.slice(0, 3)) assert.equal(s.fine, 5);
  circa(l.tempo, 12);

  timer.scorri(6);
  l.salta(-5);
  partonoInsieme(ctx.sorgenti.slice(6), 3, 6, 8);
  l.salta(-50);
  partonoInsieme(ctx.sorgenti.slice(9), 3, 6, 0);
  circa(l.tempo, 0);

  l.pausa();
  assert.equal(l.inRiproduzione, false);
  assert.equal(vive(ctx, 6).length, 0);
  timer.scorri(9);
  circa(l.tempo, 0);
  l.vaiA(30); // da fermo: nessuna sorgente nuova
  assert.equal(ctx.sorgenti.length, 12);
  circa(l.tempo, 30);
  l.play();
  partonoInsieme(ctx.sorgenti.slice(12), 3, 9, 30);
});

test("test_tempo_con_velocita", async () => {
  const { ctx, timer, l } = await pronto();
  l.velocita(0.7);
  l.play();
  for (const s of ctx.sorgenti) assert.equal(s.playbackRate.value, 0.7);
  timer.scorri(10);
  circa(l.tempo, 7);
  l.pausa();
  timer.scorri(20);
  circa(l.tempo, 7);
  l.play();
  partonoInsieme(ctx.sorgenti.slice(3), 3, 20, 7);
  timer.scorri(22);
  circa(l.tempo, 8.4);
  // cambio di velocità mentre suona: si riparte da qui, tutte insieme
  l.velocita(1.0);
  partonoInsieme(ctx.sorgenti.slice(6), 3, 22, 8.4);
  for (const s of ctx.sorgenti.slice(6)) assert.equal(s.playbackRate.value, 1);
  timer.scorri(24);
  circa(l.tempo, 10.4);
  // fuori dai limiti e a passi di 5%
  l.velocita(0.2);
  assert.equal(l.velocitaAttuale, 0.5);
  l.velocita(0.73);
  assert.equal(l.velocitaAttuale, 0.75);
});

test("test_salto_in_loop_a_velocita_ridotta", async () => {
  const { ctx, timer, l } = await pronto();
  l.velocita(0.7);
  l.loop(10, 20);
  l.vaiA(15);
  l.play();
  const tB = 5 / 0.7; // tempo reale per arrivare da 15 a 20
  partonoInsieme(ctx.sorgenti.slice(0, 3), 3, 0, 15);
  // la ripartenza da A è già programmata all'istante esatto di B
  const seconde = ctx.sorgenti.slice(3, 6);
  partonoInsieme(seconde, 3, tB, 10);
  for (const s of ctx.sorgenti.slice(0, 3)) circa(s.fine, tB);

  timer.scorri(tB + 1);
  circa(l.tempo, 10.7);
  // due giri dopo
  const giro = 10 / 0.7;
  timer.scorri(tB + 2 * giro + 1);
  circa(l.tempo, 10.7);
  const ultime = vive(ctx, ctx.currentTime).filter((s) => s.avvio.when <= ctx.currentTime);
  partonoInsieme(ultime, 3, tB + 2 * giro, 10);

  // salto dentro il loop a velocità ridotta: tutte ripartono insieme, il loop resta
  const t0 = ctx.currentTime;
  const prima = ctx.sorgenti.length;
  l.salta(5);
  circa(l.tempo, 15.7);
  partonoInsieme(ctx.sorgenti.slice(prima, prima + 3), 3, t0, 15.7);
  for (const s of ctx.sorgenti.slice(prima + 3, prima + 6)) circa(s.avvio.when, t0 + 4.3 / 0.7);
  timer.scorri(t0 + 4.3 / 0.7 + 0.7);
  circa(l.tempo, 10.49);

  // togliLoop: si prosegue oltre B
  l.togliLoop();
  timer.scorri(ctx.currentTime + 20);
  assert.ok(l.tempo > 20);
});

test("loop impostato oltre B torna ad A; suFine solo alla fine vera", async () => {
  const { ctx, timer, l } = await pronto({ durata: 30 });
  let fini = 0;
  l.suFine(() => { fini += 1; });
  l.play();
  timer.scorri(25);
  l.loop(10, 20);
  circa(l.tempo, 10);
  timer.scorri(25 + 10 * 3 + 1); // tre giri: nessuna fine
  assert.equal(fini, 0);
  circa(l.tempo, 11);
  l.togliLoop();
  timer.scorri(ctx.currentTime + 100);
  assert.equal(fini, 1);
  assert.equal(l.inRiproduzione, false);
  circa(l.tempo, 30);
  assert.equal(vive(ctx, ctx.currentTime).length, 0);
});

test("test_volume_e_muto", async () => {
  const { ctx, l } = await pronto();
  const gain = (i) => ctx.sorgenti[i].uscite[0].gain.value;
  l.play();
  assert.deepEqual([gain(0), gain(1), gain(2)], [1, 0.3, 0]);
  l.volume("voce", 0.5);
  assert.equal(gain(1), 0.5);
  l.muto("voce", true);
  assert.equal(gain(1), 0);
  l.volume("voce", 0.8); // da muto resta zitto
  assert.equal(gain(1), 0);
  l.muto("voce", false);
  assert.equal(gain(1), 0.8);
  l.volume("nessuna", 1); // id sconosciuto: ignorato
  l.volume("base", 7);    // limitato a 0..1
  assert.equal(gain(0), 1);
  // le sorgenti nuove usano gli stessi gain
  l.vaiA(3);
  assert.equal(ctx.sorgenti[4].uscite[0].gain.value, 0.8);
});

test("test_canzone_senza_tracce", async () => {
  const vecchia = { id: "vecchia", tracce: [], mixer: {} };
  const tracce = tracceDaCanzone(vecchia);
  assert.deepEqual(tracce, [
    { id: "base", url: urlFile("vecchia", "base.mp3"), volume: 1 },
    { id: "voce", url: urlFile("vecchia", "voce.mp3"), volume: 0 },
  ]);
  // anche senza campi tracce e mixer
  assert.deepEqual(tracceDaCanzone({ id: "vecchia" }), tracce);
  // mixer.json salvato ha la precedenza
  assert.equal(tracceDaCanzone({ id: "vecchia", mixer: { voce: 0.6 } })[1].volume, 0.6);

  const ctx = contestoFinto();
  const chiamate = fetchFinto();
  const l = new Lettore(ctx, timerFinti(ctx));
  await l.carica(tracce);
  assert.deepEqual(chiamate, tracce.map((t) => t.url));
  l.play();
  partonoInsieme(ctx.sorgenti, 2, 0, 0);
  assert.deepEqual(ctx.sorgenti.map((s) => s.uscite[0].gain.value), [1, 0]);
});

test("tracce dalla canzone: volumi da mixer.json, altrimenti dalle tracce", () => {
  const song = {
    id: "c 1",
    tracce: [
      { id: "base", nome: "Base", file: "base.mp3", volume: 1.0 },
      { id: "cori", nome: "Cori", file: "cori.mp3", volume: 0.3 },
    ],
    mixer: { cori: 0.9, altro: 0.5 },
  };
  assert.deepEqual(tracceDaCanzone(song), [
    { id: "base", url: urlFile("c 1", "base.mp3"), volume: 1.0 },
    { id: "cori", url: urlFile("c 1", "cori.mp3"), volume: 0.9 },
  ]);
});

test("carica: errore di rete in italiano, nessuna riproduzione prima del caricamento", async () => {
  const ctx = contestoFinto();
  globalThis.fetch = async () => ({ ok: false, status: 404, arrayBuffer: async () => ({}) });
  const l = new Lettore(ctx, timerFinti(ctx));
  l.play();
  assert.equal(l.inRiproduzione, false);
  await assert.rejects(l.carica(TRE), /Impossibile scaricare/);
});

test("velocità ridotta: correttore d'intonazione dopo il mixer, escluso a 1.0", async () => {
  const { ctx, l } = await pronto({ scriptProcessor: true });
  assert.equal(l.intonazioneCorretta, true);
  const bus = ctx.sorgenti.length; // nessuna sorgente ancora
  assert.equal(bus, 0);
  l.play();
  const mixer = ctx.sorgenti[0].uscite[0].uscite[0];
  assert.deepEqual(mixer.uscite, [ctx.destination]); // a 1.0 nessun correttore
  l.velocita(0.7);
  assert.equal(mixer.uscite.length, 1);
  const proc = mixer.uscite[0];
  assert.equal(proc.tipo, "processore");
  assert.deepEqual(proc.uscite, [ctx.destination]);
  assert.ok(ctx.sorgenti.slice(3).every((s) => s.playbackRate.value === 0.7));
  l.velocita(1);
  assert.deepEqual(mixer.uscite, [ctx.destination]);

  // senza ScriptProcessor né AudioWorklet: la velocità cambia ma l'intonazione no
  const altro = await pronto();
  assert.equal(altro.l.intonazioneCorretta, false);
});

test("correttore: un La rallentato al 70% torna a 440 Hz", () => {
  const sr = 44100, n = 4096, f = 440 * 0.7;
  const c = new Correttore(sr);
  c.imposta(1 / 0.7);
  const fuori = [];
  let k = 0;
  for (let b = 0; b < 40; b++) {
    const L = new Float32Array(n), R = new Float32Array(n);
    for (let i = 0; i < n; i++, k++) L[i] = R[i] = Math.sin((2 * Math.PI * f * k) / sr);
    const oL = new Float32Array(n), oR = new Float32Array(n);
    c.processa([L, R], [oL, oR]);
    fuori.push(oL);
  }
  assert.ok(c.ritardo > 0 && c.ritardo < sr * 0.5, `ritardo ${c.ritardo}`);
  // frequenza dagli zeri in salita, sugli ultimi blocchi
  const s = new Float32Array(n * 20);
  fuori.slice(20).forEach((x, i) => s.set(x, i * n));
  let salite = 0;
  for (let i = 1; i < s.length; i++) if (s[i - 1] < 0 && s[i] >= 0) salite += 1;
  const stimata = salite / (s.length / sr);
  assert.ok(Math.abs(stimata - 440) < 6, `frequenza ${stimata}`);
});

test("loop: timer in ritardo di più giri, si riparte dal punto giusto", async () => {
  const { ctx, l } = await pronto();
  l.loop(10, 20);
  l.vaiA(10);
  l.play();
  ctx.currentTime = 35; // nessun timer scattato: 3,5 giri
  circa(l.tempo, 15);
  const nuove = vive(ctx, 35).filter((s) => s.avvio.when <= 35);
  partonoInsieme(nuove, 3, 35, 15);
});

test("con il correttore il tempo segue l'audio in ritardo, ma due salti veloci si sommano", async () => {
  const { ctx, timer, l } = await pronto({ scriptProcessor: true });
  l.velocita(0.5);
  l.play();
  const lat = 4096 / 44100; // ritardo del ScriptProcessor (SoundTouch qui non ha ancora ricevuto audio)
  timer.scorri(10);
  circa(l.tempo, (10 - lat) * 0.5);
  l.salta(-2);
  l.salta(-2);
  partonoInsieme(ctx.sorgenti.slice(6), 3, 10, 1);
  circa(l.tempo, 5 - lat * 0.5); // si sente ancora il tratto di prima
  timer.scorri(11);
  circa(l.tempo, 1 + (1 - lat) * 0.5);
});

test("play(quando): tutte le tracce partono all'istante dato, il tempo aspetta", async () => {
  const { ctx, timer, l } = await pronto();
  l.vaiA(4);
  timer.scorri(1);
  l.play(3);
  partonoInsieme(ctx.sorgenti, 3, 3, 4);
  circa(l.tempo, 4);
  timer.scorri(2);
  circa(l.tempo, 4);
  timer.scorri(5);
  circa(l.tempo, 6);
  // pausa prima della partenza: resta al punto di partenza, nessuna sorgente viva
  l.pausa();
  l.play(ctx.currentTime + 2);
  l.pausa();
  circa(l.tempo, 6);
  assert.equal(vive(ctx, ctx.currentTime + 3).length, 0);
  // un istante passato vale come adesso
  l.play(0);
  partonoInsieme(ctx.sorgenti.slice(-3), 3, 5, 6);
});

test("clic: oscillatore breve all'istante dato, annullaClic lo ferma", async () => {
  const { ctx, l } = await pronto();
  l.clic(2, true);
  l.clic(2.5, false);
  assert.equal(ctx.oscillatori.length, 2);
  const [a, b] = ctx.oscillatori;
  assert.equal(a.avvio, 2);
  assert.ok(a.fine > 2 && a.fine <= 2.1);
  assert.ok(a.frequency.value > b.frequency.value, "il primo click è più acuto");
  assert.equal(a.uscite[0].tipo, "gain");
  assert.deepEqual(a.uscite[0].uscite, [ctx.destination]);
  ctx.currentTime = 1;
  l.annullaClic();
  assert.equal(a.fine, 1);
  assert.equal(b.fine, 1);
});

test("chiudi: ferma tutto, scollega i nodi, lascia i buffer e chiude il contesto", async () => {
  const { ctx, timer, l } = await pronto({ scriptProcessor: true });
  l.velocita(0.7);
  l.play();
  l.clic(5, true);
  timer.scorri(2);
  const gains = ctx.sorgenti.slice(0, 3).map((s) => s.uscite[0]);
  const mixer = gains[0].uscite[0];
  const proc = mixer.uscite[0];
  await l.chiudi();
  assert.equal(ctx.chiuso, true);
  assert.equal(l.inRiproduzione, false);
  assert.equal(vive(ctx, 2).length, 0);
  assert.equal(ctx.oscillatori[0].fine, 2);
  for (const g of gains) assert.deepEqual(g.uscite, []);
  assert.deepEqual(mixer.uscite, []);
  assert.deepEqual(proc.uscite, []);
  assert.equal(l.durata, 0);
  assert.equal(timer.quanti, 0, "nessun timer resta attivo");
  // dopo la chiusura non suona più e una seconda chiusura non fa danni
  l.play();
  assert.equal(l.inRiproduzione, false);
  await l.chiudi();
});

test("AudioWorklet: finché non dice il suo ritardo la latenza resta piccola", async () => {
  const inviati = [];
  globalThis.AudioWorkletNode = class {
    constructor() { this.port = { onmessage: null, postMessage: (m) => inviati.push(m) }; }
    connect() {}
    disconnect() {}
  };
  try {
    const ctx = { currentTime: 0, sampleRate: 44100, audioWorklet: { addModule: async () => {} } };
    const c = await creaCorrettore(ctx);
    assert.equal(c.tipo, "worklet");
    c.imposta(1 / 0.7);
    ctx.currentTime = 0.1;
    circa(c.latenza, 0.1);
    // 10 s fermi a 70%: il worklet non manda niente, la latenza non cresce oltre il nominale
    ctx.currentTime = 10;
    assert.ok(c.latenza <= 0.3, `latenza ${c.latenza}`);
    // quando il worklet la dice, vale quella
    c.nodo.port.onmessage({ data: { ritardo: 4410 } });
    circa(c.latenza, 0.1);
  } finally {
    delete globalThis.AudioWorkletNode;
  }
});
