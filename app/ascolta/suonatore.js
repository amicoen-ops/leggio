// Suona un giro salvato con la band (batteria, basso, chitarra), il battito e un loop, a
// tempo sull'orologio dell'audio. La pagina chiede solo `posizione()`.
import { trasporta } from "./armonia.js";
import { eventi, notaBasso, plettrata, STILI } from "./banda.js";

const ANTICIPO = 0.25;   // secondi di suono preparati in anticipo
export const CONTEGGIO = 4;

// Il percorso da suonare, un battito alla volta: puro, senza audio.
export class Percorso {
  constructor(giri, quale = 0) {
    this.giri = giri; this.quale = quale; this.prossimo = null; this.conta = -CONTEGGIO;
    this.alterna = false; // true: dopo circa 32 battiti passa da solo al giro seguente
    this.i = 0; this.b = 0; this.nel = 0; this.passata = 0; this.rullato = false;
  }

  // Il cambio di giro avviene alla fine di quello in corso (subito, durante il conteggio).
  scegli(quale) {
    if (this.conta < 0) { this.quale = quale; this.prossimo = null; } else this.prossimo = quale === this.quale ? null : quale;
  }

  // {giro, indice, battito, accordo, battiti, nel, totale, dopo, riempi, crash}
  // battito 0 = l'accordo comincia; indice -1 = conteggio; nel = battito dentro il giro;
  // dopo = accordo seguente; riempi = qui finisce una frase; crash = ne comincia una.
  avanza() {
    if (this.conta < 0) { const battito = CONTEGGIO + this.conta++; return { giro: this.quale, indice: -1, battito, accordo: null }; }
    const giro = this.giri[this.quale], s = giro[this.i], totale = giro.reduce((t, x) => t + x.battiti, 0);
    // una rullata circa ogni 32 battiti, e sempre prima di cambiare giro
    const ogni = Math.max(1, Math.round(32 / totale)), riempi = this.prossimo !== null || (this.passata + 1) % ogni === 0;
    const dopo = (giro[this.i + 1] || this.giri[this.prossimo ?? this.quale][0]).accordo;
    if (this.alterna && this.giri.length > 1 && riempi && this.prossimo === null && this.nel === 0) this.prossimo = (this.quale + 1) % this.giri.length;
    const out = { giro: this.quale, indice: this.i, battito: this.b, accordo: s.accordo, battiti: s.battiti, nel: this.nel, totale, dopo, riempi, crash: this.nel === 0 && this.rullato };
    this.nel++;
    if (++this.b >= s.battiti) {
      this.b = 0;
      if (++this.i >= giro.length) {
        this.i = this.nel = 0; this.passata++; this.rullato = riempi;
        if (this.prossimo !== null) { this.quale = this.prossimo; this.prossimo = null; this.passata = 0; }
      }
    }
    return out;
  }
}

// --- campioni della band (dentro l'app)

const VOLUMI = { cassa: 0.9, rullante: 0.7, leggero: 0.45, bordo: 0.6, chiuso: 0.3, aperto: 0.32, pedale: 0.35, ride: 0.32, crash: 0.42,
  tomalto: 0.7, tombasso: 0.75, shaker: 0.3, tamburello: 0.32, conga: 0.5, congamuta: 0.4 };
let campioni = null;
function carica(ctx) {
  campioni ??= (async () => {
    const qui = (f) => new URL(`./suoni/${f}`, import.meta.url);
    const prendi = async (f) => { const r = await fetch(qui(f)); if (!r.ok) throw new Error("mancano i suoni della band"); return r; };
    const nomi = await (await prendi("elenco.json")).json();
    return new Map(await Promise.all(nomi.map(async (n) => [n, await ctx.decodeAudioData(await (await prendi(`${n}.ogg`)).arrayBuffer())])));
  })();
  campioni.catch(() => { campioni = null; });
  return campioni;
}
function note(mappa, prefisso) {
  return [...mappa].filter(([n]) => n.startsWith(prefisso)).map(([n, b]) => [Number(n.slice(prefisso.length)), b]);
}
// Uno strumento scaricato: un file con gli Ogg uno dopo l'altro.
export const apriStrumento = (ctx, v) => Promise.all(v.pezzi.map(async ([midi, da, quanti]) => [midi, await ctx.decodeAudioData(v.dati.slice(da, da + quanti))]));

export class Suonatore {
  // opzioni: {bpm, traspo, stile, parti:{batteria,basso,chitarra}, volumi:{…,loop}, battito,
  // strumenti:{basso,chitarra}, loop:{buffer,bpm,battiti}|null}; si possono cambiare mentre
  // suona (dopo i volumi e le parti: `mescola()`).
  constructor(giri, quale, opzioni) {
    this.opzioni = { ...opzioni };
    this.percorso = new Percorso(giri, quale);
    this.percorso.alterna = !!opzioni.alterna;
    this.ctx = opzioni.ctx || new AudioContext(); // ctx: per scrivere su file, OfflineAudioContext
    this.uscita = new DynamicsCompressorNode(this.ctx, { threshold: -10, ratio: 6, attack: 0.004, release: 0.15 });
    this.uscita.connect(this.ctx.destination);
    this.parti = {};
    for (const n of ["batteria", "basso", "chitarra", "loop"]) { this.parti[n] = new GainNode(this.ctx); this.parti[n].connect(this.uscita); }
    this.fila = []; this.adesso = null; this.giri = {}; this.contati = 0; this.inLoop = null; this.accese = { basso: [], chitarra: [], aperto: [] };
    this.mescola();
  }

  mescola() {
    const { parti, volumi } = this.opzioni;
    for (const [n, g] of Object.entries(this.parti)) {
      const v = n === "loop" || parti[n] ? volumi[n] ** 1.6 : 0;
      if (this.opzioni.ctx) g.gain.value = v; else g.gain.setTargetAtTime(v, this.ctx.currentTime, 0.02);
    }
  }

  async caricaSuoni() {
    this.suoni = await carica(this.ctx);
    this.note = { basso: note(this.suoni, "basso"), chitarra: note(this.suoni, "chitarra") };
    for (const p of ["basso", "chitarra"]) await this.cambiaStrumento(p, this.opzioni.strumenti?.[p]);
  }

  async avvia() {
    await Promise.all([this.caricaSuoni(), this.ctx.resume()]);
    if (this.fermato) return;
    this.tempo = this.ctx.currentTime + 0.1;
    this.timer = setInterval(() => this.prepara(), 60);
    this.prepara();
  }

  async cambiaStrumento(parte, voce) {
    this.note[parte] = voce ? await apriStrumento(this.ctx, voce) : note(this.suoni, parte);
  }

  prepara() {
    // dopo un blocco del telefono si riparte da adesso, senza recuperare tutto insieme
    if (this.tempo < this.ctx.currentTime) { this.tempo = this.ctx.currentTime + 0.05; this.fermaLoop(this.tempo); }
    while (this.tempo < this.ctx.currentTime + ANTICIPO) this.battito();
  }

  // Prepara un battito a `tempo` e va avanti.
  battito() {
    const p = this.percorso.avanza(), uno = 60 / this.opzioni.bpm;
    this.fila.push({ quando: this.tempo, p });
    if (p.indice < 0 || this.opzioni.battito) this.colpo(this.tempo, p.indice < 0 ? p.battito === 0 : p.nel % (STILI[this.opzioni.stile]?.misura || 4) === 0);
    if (p.indice >= 0) {
      const t = this.opzioni.traspo || 0;
      for (const e of eventi(this.opzioni.stile, { ...p, accordo: trasporta(p.accordo, t), dopo: trasporta(p.dopo, t) })) this.evento(e, uno);
      this.loop();
      this.contati++;
    }
    this.tempo += uno;
  }

  // Dove si è nel suono che esce adesso dall'altoparlante.
  posizione() {
    const t = this.ctx.currentTime - (this.ctx.outputLatency || 0);
    while (this.fila.length && this.fila[0].quando <= t) this.adesso = this.fila.shift().p;
    return this.adesso;
  }

  evento(e, uno) {
    const quando = this.tempo + e.quando * uno, forza = e.forza * (0.93 + 0.07 * Math.random());
    if (e.parte === "batteria") {
      // due colpi diversi a turno, dove ci sono
      const k = (this.giri[e.suono] = ((this.giri[e.suono] || 0) + 1) % 2), b = this.suoni.get(e.suono) || this.suoni.get(`${e.suono}${k + 1}`);
      if (e.suono === "chiuso" || e.suono === "pedale" || e.suono === "aperto") this.smorza("aperto", quando);
      const v = this.campione(b, quando, forza * VOLUMI[e.suono], 1, null, this.parti.batteria);
      if (e.suono === "aperto") this.accese.aperto.push(v);
      return;
    }
    this.smorza(e.parte, quando);
    const fine = quando + e.durata * uno;
    if (e.parte === "basso") this.accese.basso.push(this.suona("basso", e.midi, quando, fine, forza * 0.85));
    else e.note.forEach((m, i) => this.accese.chitarra.push(this.suona("chitarra", m, quando + i * 0.009, fine, forza * 0.2)));
  }

  // Il campione più vicino, portato all'altezza giusta.
  suona(parte, midi, quando, fine, forza) {
    const [m, b] = this.note[parte].reduce((x, y) => (Math.abs(y[0] - midi) < Math.abs(x[0] - midi) ? y : x));
    return this.campione(b, quando, forza, 2 ** ((midi - m) / 12), fine, this.parti[parte]);
  }

  campione(buffer, quando, forza, velocita, fine, dove) {
    const s = new AudioBufferSourceNode(this.ctx, { buffer, playbackRate: velocita }), g = new GainNode(this.ctx, { gain: forza });
    s.connect(g).connect(dove);
    s.start(quando);
    if (fine) { g.gain.setTargetAtTime(0, fine, 0.025); s.stop(fine + 0.2); }
    return { s, g, quando };
  }

  smorza(quali, quando) {
    for (const v of this.accese[quali]) if (v.quando < quando) { v.g.gain.setTargetAtTime(0, quando, 0.012); try { v.s.stop(quando + 0.1); } catch { /* già finita */ } }
    this.accese[quali] = [];
  }

  // Il loop riparte ogni `battiti`; uno nuovo (o rifatto a un'altra velocità) entra alla
  // battuta dopo, già nel punto giusto. Finché non è rifatto si corregge la velocità.
  loop() {
    const l = this.opzioni.loop, bpm = this.opzioni.bpm, giro = l ? this.contati % l.battiti : 0;
    const cambia = l !== (this.inLoop?.l || null);
    if (this.inLoop && this.inLoop.bpm !== bpm) { this.inLoop.v.s.playbackRate.setValueAtTime(bpm / this.inLoop.l.bpm, this.tempo); this.inLoop.bpm = bpm; }
    if (!(cambia ? this.contati % 4 === 0 || !l : l && giro === 0)) return;
    this.fermaLoop(this.tempo);
    if (!l) return;
    const s = new AudioBufferSourceNode(this.ctx, { buffer: l.buffer, playbackRate: bpm / l.bpm }), g = new GainNode(this.ctx, { gain: 0 });
    g.gain.setValueAtTime(0, this.tempo); g.gain.linearRampToValueAtTime(0.9, this.tempo + 0.003);
    s.connect(g).connect(this.parti.loop);
    s.start(this.tempo, giro * 60 / l.bpm);
    this.inLoop = { l, bpm, v: { s, g } };
  }

  fermaLoop(quando) {
    if (!this.inLoop) return;
    const { s, g } = this.inLoop.v;
    g.gain.setTargetAtTime(0, quando, 0.003); s.stop(quando + 0.03);
    this.inLoop = null;
  }

  colpo(quando, forte) {
    const o = new OscillatorNode(this.ctx, { type: "square", frequency: forte ? 2093 : 1568 }), g = new GainNode(this.ctx, { gain: 0 }), f = forte ? 0.3 : 0.17;
    g.gain.setValueAtTime(0, quando);
    g.gain.linearRampToValueAtTime(f, quando + 0.002);
    g.gain.exponentialRampToValueAtTime(0.001, quando + 0.05);
    o.connect(g).connect(this.uscita);
    o.start(quando); o.stop(quando + 0.07);
  }

  ferma() { this.fermato = true; clearInterval(this.timer); this.ctx.close(); }
}

// --- su file

// Battiti di una «volta»: il giro, oppure tutti i giri se si alternano (~32 battiti l'uno).
export function unaVolta(giri, quale, alterna) {
  const lungo = (g) => g.reduce((t, x) => t + x.battiti, 0);
  return alterna && giri.length > 1 ? giri.reduce((t, g) => t + lungo(g) * Math.max(1, Math.round(32 / lungo(g))), 0) : lungo(giri[quale]);
}

// L'accompagnamento come AudioBuffer stereo. `opzioni` come per Suonatore.
// esatto: dura battiti interi e si ripete senza stacchi (le code finali rientrano
// all'inizio); se no comincia pulito e chiude con un accordo finale.
export async function suFile(giri, quale, opzioni, volte, esatto) {
  const SR = 44100, uno = 60 / opzioni.bpm, battiti = unaVolta(giri, quale, opzioni.alterna) * volte, PRIMA = 0.05, passi = esatto ? 2 : 1;
  const frame = Math.round(battiti * uno * SR), ctx = new OfflineAudioContext(2, Math.ceil(PRIMA * SR) + frame * passi + (esatto ? SR >> 2 : 4 * SR), SR);
  const s = new Suonatore(giri, quale, { ...opzioni, ctx });
  await s.caricaSuoni();
  s.percorso.conta = 0; s.tempo = PRIMA;
  for (let q = 0; q < passi; q++) {
    Object.assign(s.percorso, { passata: 0, quale, prossimo: null }); s.contati = 0; s.fermaLoop(s.tempo); // il secondo passaggio ricomincia come il primo
    s.tempo = PRIMA + q * frame / SR;
    for (let b = 0; b < battiti; b++) s.battito();
  }
  if (!esatto) {
    s.fermaLoop(s.tempo);
    const a = trasporta(giri[quale][0].accordo, opzioni.traspo || 0);
    for (const e of [{ parte: "batteria", suono: "crash", forza: 1 }, { parte: "batteria", suono: "cassa", forza: 1 }, { parte: "basso", midi: notaBasso(a), durata: 2.4 / uno, forza: 1 },
      { parte: "chitarra", note: plettrata(a), durata: 2.4 / uno, forza: 1 }]) s.evento({ quando: 0, ...e }, uno);
  }
  const tutto = await ctx.startRendering(), da = Math.round(PRIMA * SR) + (esatto ? frame : 0) - (esatto ? 0 : Math.round(0.03 * SR)), quanti = esatto ? frame : tutto.length - da;
  const out = new AudioBuffer({ length: quanti, numberOfChannels: 2, sampleRate: SR });
  for (let c = 0; c < 2; c++) out.copyToChannel(tutto.getChannelData(c).subarray(da, da + quanti), c);
  // volume pieno, senza distorcere
  let picco = 0;
  for (let c = 0; c < 2; c++) for (const v of out.getChannelData(c)) if (Math.abs(v) > picco) picco = Math.abs(v);
  if (picco > 0) for (let c = 0; c < 2; c++) { const x = out.getChannelData(c); for (let i = 0; i < x.length; i++) x[i] *= 0.95 / picco; }
  return out;
}

// --- loop a tempo

let lavoratore = null, numero = 0;
const attese = new Map();
function chiedi(canali, frame, semitoni) {
  if (!lavoratore) {
    lavoratore = new Worker(new URL("./tempo-lavoratore.js", import.meta.url), { type: "module" });
    lavoratore.onmessage = ({ data }) => { const a = attese.get(data.id); attese.delete(data.id); if (data.errore) a?.no(new Error(data.errore)); else a?.ok(data.canali); };
    lavoratore.onerror = (e) => { for (const a of attese.values()) a.no(new Error(e.message || "il loop non parte")); attese.clear(); lavoratore = null; };
  }
  return new Promise((ok, no) => { const id = ++numero; attese.set(id, { ok, no }); lavoratore.postMessage({ id, canali, frame, semitoni }, canali.map((c) => c.buffer)); });
}

// Da un loop del magazzino al suono alla velocità chiesta: {buffer, bpm, battiti}.
export async function preparaLoop(voce, bpm, semitoni = voce.semitoni || 0) {
  const ctx = new OfflineAudioContext(1, 1, 44100), b = await ctx.decodeAudioData(voce.dati.slice(0));
  const n = Math.min(b.length, Math.round((voce.durata || voce.battiti * 60 / voce.bpm) * b.sampleRate)), frame = Math.round(voce.battiti * 60 / bpm * b.sampleRate);
  const canali = Array.from({ length: Math.min(2, b.numberOfChannels) }, (_, i) => b.getChannelData(i).slice(0, n));
  const pronti = await chiedi(canali, frame, semitoni), buffer = new AudioBuffer({ length: frame, numberOfChannels: pronti.length, sampleRate: b.sampleRate });
  pronti.forEach((c, i) => buffer.copyToChannel(c, i));
  return { id: voce.id, buffer, bpm, battiti: voce.battiti };
}
