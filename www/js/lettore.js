// Lettore multitraccia: tutte le tracce partono insieme, un solo orologio.
//
// Il tempo della canzone viene sempre da ctx.currentTime: ogni tratto suonato
// ricorda l'istante di partenza (inizio), la posizione di partenza (offset) e la
// velocità: tempo = offset + (ctx.currentTime - inizio) * velocità.
// Ogni cambio di posizione, velocità o loop ferma tutte le sorgenti e le ricrea
// con lo stesso `when` e lo stesso offset. Il ritorno da B ad A del loop è
// programmato in anticipo all'istante esatto di B, non affidato a un timer.
//
// Velocità < 1: playbackRate = v su tutte le sorgenti (più lente e più gravi),
// poi dopo il mixer SoundTouch alza l'intonazione di 1/v. Il correttore è un
// AudioWorklet se c'è (solo localhost o HTTPS), altrimenti un ScriptProcessor
// (su HTTP in rete locale il browser non offre l'AudioWorklet). Senza nessuno
// dei due la velocità cambia ma l'intonazione no: `intonazioneCorretta` è false.
// A velocità 1 il correttore è scollegato: nessuna elaborazione, nessun ritardo.
import { urlFile } from "./api.js";
import { limitaLoop, passoVelocita } from "./tempo.js";
import { Correttore } from "./intonazione.js";

const BLOCCO_SCRIPT = 4096;   // campioni per chiamata del ScriptProcessor
const MARGINE_SVEGLIA = 0.005; // s dopo l'evento, per il timer
const DURATA_CLIC = 0.05;      // s di ogni click del conteggio
const LATENZA_NOMINALE = 0.3;  // s, tetto finché il worklet non dice il suo ritardo

const TRACCE_VECCHIE = [
  { id: "base", file: "base.mp3", volume: 1.0 },
  { id: "voce", file: "voce.mp3", volume: 0.0 },
];

// Tracce per `carica` da una canzone di GET /api/canzoni/{id}: volumi da
// mixer.json se salvati, altrimenti quelli delle tracce. Canzone vecchia senza
// tracce: base 1.0 e voce 0.0.
export function tracceDaCanzone(song) {
  const mixer = (song && song.mixer) || {};
  const tracce = song && song.tracce && song.tracce.length ? song.tracce : TRACCE_VECCHIE;
  return tracce.map((t) => ({
    id: t.id,
    url: urlFile(song.id, t.file),
    volume: Number.isFinite(mixer[t.id]) ? mixer[t.id] : t.volume,
  }));
}

// Correttore d'intonazione da mettere dopo il mixer, o null.
// Restituisce { nodo, imposta(pitch), latenza } (latenza in secondi).
export async function creaCorrettore(ctx) {
  if (ctx.audioWorklet && typeof AudioWorkletNode === "function") {
    try {
      await ctx.audioWorklet.addModule(new URL("./intonazione-worklet.js", import.meta.url));
      const nodo = new AudioWorkletNode(ctx, "leggio-intonazione", {
        numberOfInputs: 1, numberOfOutputs: 1, outputChannelCount: [2],
      });
      let ritardo = null, dal = ctx.currentTime;
      nodo.port.onmessage = (e) => { if (e.data && e.data.ritardo >= 0) ritardo = e.data.ritardo; };
      return {
        nodo, tipo: "worklet",
        imposta(pitch) { ritardo = null; dal = ctx.currentTime; nodo.port.postMessage({ pitch }); },
        // finché il worklet non ha detto il suo ritardo: il tempo dall'ultimo imposta, ma al
        // massimo il nominale (da fermo il worklet non manda niente e il tempo crescerebbe)
        get latenza() {
          return ritardo === null ? Math.min(ctx.currentTime - dal, LATENZA_NOMINALE) : ritardo / ctx.sampleRate;
        },
      };
    } catch { /* si passa al ScriptProcessor */ }
  }
  if (typeof ctx.createScriptProcessor === "function") {
    const nodo = ctx.createScriptProcessor(BLOCCO_SCRIPT, 2, 2);
    const c = new Correttore(ctx.sampleRate);
    nodo.onaudioprocess = (e) => {
      const i = e.inputBuffer, o = e.outputBuffer;
      const ingressi = [i.getChannelData(0), i.numberOfChannels > 1 ? i.getChannelData(1) : i.getChannelData(0)];
      c.processa(ingressi, [o.getChannelData(0), o.getChannelData(1)]);
    };
    return {
      nodo, tipo: "script",
      imposta(pitch) { c.imposta(pitch); },
      // il ScriptProcessor aggiunge un blocco di ritardo al ritardo di SoundTouch
      get latenza() { return (c.ritardo + BLOCCO_SCRIPT) / ctx.sampleRate; },
    };
  }
  return null;
}

const timerPredefinito = {
  setTimeout: (f, ms) => setTimeout(f, ms),
  clearTimeout: (id) => clearTimeout(id),
};

export class Lettore {
  // timer: { setTimeout, clearTimeout } (i test ne passano uno finto).
  constructor(ctx = new AudioContext(), timer = timerPredefinito) {
    this.ctx = ctx;
    this._timer = timer;
    this._tracce = [];           // { id, buffer, gain, volume, muto }
    this._durata = 0;
    this._mix = ctx.createGain();
    this._mix.connect(ctx.destination);
    this._correttore = null;
    this._preparaCorrettore = null;
    this._correttoreInUso = false;
    this.intonazioneCorretta = false;
    this._v = 1;
    this._loop = null;           // { a, b }
    this._fermo = 0;             // posizione quando non suona
    this._tratto = null;         // tratto in corso: { inizio, offset, v, sorgenti, fine, seguente }
    this._storia = [];           // tratti appena finiti: si sentono ancora per la latenza
    this._sveglia = null;
    this._suFine = [];
    this._clic = [];             // oscillatori del conteggio programmati
    this._chiuso = false;
  }

  // Scarica e decodifica tutte le tracce; prima non si suona.
  async carica(tracce) {
    if (this._chiuso) return;
    this.pausa();
    if (!this._preparaCorrettore) this._preparaCorrettore = creaCorrettore(this.ctx);
    const scaricate = await Promise.all(tracce.map(async (t) => {
      let r;
      try { r = await fetch(t.url); } catch { r = null; }
      if (!r || !r.ok) throw new Error(`Impossibile scaricare la traccia «${t.id}»`);
      const dati = await r.arrayBuffer();
      let buffer;
      try { buffer = await this.ctx.decodeAudioData(dati); } catch {
        throw new Error(`Impossibile leggere l'audio della traccia «${t.id}»`);
      }
      return { t, buffer };
    }));
    this._correttore = await this._preparaCorrettore;
    if (this._chiuso) return;
    this.intonazioneCorretta = !!this._correttore;
    for (const vecchia of this._tracce) vecchia.gain.disconnect();
    this._tracce = scaricate.map(({ t, buffer }) => {
      const gain = this.ctx.createGain();
      gain.connect(this._mix);
      const traccia = { id: t.id, buffer, gain, volume: limita01(t.volume), muto: false };
      gain.gain.value = traccia.volume;
      return traccia;
    });
    this._durata = Math.max(0, ...this._tracce.map((x) => x.buffer.duration));
    this._fermo = 0;
    this._storia = [];
    this._instrada();
  }

  get durata() { return this._durata; }
  get inRiproduzione() { return this._tratto !== null; }
  get velocitaAttuale() { return this._v; }
  get loopAttuale() { return this._loop ? { ...this._loop } : null; }
  // Secondi tra la partenza delle sorgenti e il suono in uscita (correttore d'intonazione).
  get latenzaUscita() { return this._latenza(); }

  // Secondi della canzone che si sentono adesso.
  get tempo() {
    if (!this._tratto) return this._fermo;
    this._avanza();
    if (!this._tratto) return this._fermo;
    return this._posizioneA(this.ctx.currentTime - this._latenza());
  }

  // quando: istante del contesto in cui partire (conteggio d'attacco); senza, subito.
  play(quando) {
    if (this._tratto || !this._tracce.length) return;
    if (this.ctx.state === "suspended" && this.ctx.resume) this.ctx.resume();
    let da = this._fermo;
    if (da >= this._durata) da = 0;
    this._riparti(da, quando);
  }

  pausa() {
    if (!this._tratto) return;
    const t = this.tempo;
    if (!this._tratto) return; // finita proprio ora
    this._fermaTutto();
    this._fermo = t;
  }

  vaiA(t) {
    const pos = Math.min(Math.max(0, t), this._durata);
    if (this._tratto) this._riparti(pos);
    else this._fermo = pos;
  }

  salta(delta) { this.vaiA(this._allaSorgente() + delta); }

  volume(id, v) {
    const t = this._tracce.find((x) => x.id === id);
    if (!t) return;
    t.volume = limita01(v);
    this._applicaVolume(t);
  }

  muto(id, si) {
    const t = this._tracce.find((x) => x.id === id);
    if (!t) return;
    t.muto = !!si;
    this._applicaVolume(t);
  }

  // Velocità 0.5..1.0 a passi di 0.05.
  velocita(v) {
    const nuova = passoVelocita(Math.round(v * 20) / 20, 0);
    if (nuova === this._v) return;
    const t = this._allaSorgente();
    this._v = nuova;
    this._instrada();
    if (this._tratto) this._riparti(t);
  }

  loop(a, b) {
    const fine = Math.min(b, this._durata);
    if (!(a >= 0 && a < fine)) return;
    this._loop = { a, b: fine };
    if (!this._tratto) {
      if (this._fermo >= fine) this._fermo = a;
      return;
    }
    const t = this._allaSorgente();
    this._riparti(t >= fine ? a : t);
  }

  togliLoop() {
    if (!this._loop) return;
    this._loop = null;
    if (this._tratto) this._riparti(this._allaSorgente());
  }

  // cb() quando la canzone arriva alla fine (non quando il loop riparte).
  suFine(cb) { this._suFine.push(cb); }

  // Click breve del conteggio all'istante `quando` del contesto (forte = più acuto).
  clic(quando, forte = false) {
    if (this._chiuso) return;
    const o = this.ctx.createOscillator();
    const g = this.ctx.createGain();
    o.frequency.value = forte ? 1760 : 1320;
    g.gain.value = 0.6;
    o.connect(g);
    g.connect(this.ctx.destination);
    o.start(quando);
    o.stop(quando + DURATA_CLIC);
    o.onended = () => { g.disconnect(); this._clic = this._clic.filter((x) => x.o !== o); };
    this._clic.push({ o, g });
  }

  annullaClic() {
    const ora = this.ctx.currentTime;
    for (const { o, g } of this._clic) {
      try { o.stop(ora); } catch { /* già fermato */ }
      g.disconnect();
    }
    this._clic = [];
  }

  // Chiude il lettore: ferma tutto, scollega i nodi, lascia i buffer, chiude il contesto.
  async chiudi() {
    if (this._chiuso) return;
    this._chiuso = true;
    this._fermaTutto();
    this.annullaClic();
    for (const t of this._tracce) t.gain.disconnect();
    this._tracce = [];
    this._durata = 0;
    this._fermo = 0;
    this._loop = null;
    this._suFine = [];
    this._mix.disconnect();
    if (this._correttore) this._correttore.nodo.disconnect();
    this._correttore = null;
    this._correttoreInUso = false;
    if (this.ctx.close && this.ctx.state !== "closed") {
      try { await this.ctx.close(); } catch { /* già chiuso */ }
    }
  }

  // --- interno

  _applicaVolume(t) { t.gain.gain.value = t.muto ? 0 : t.volume; }

  _latenza() { return this._correttoreInUso ? this._correttore.latenza : 0; }

  // Posizione che le sorgenti stanno leggendo adesso: davanti a `tempo` della
  // latenza del correttore. I salti partono da qui, così due salti veloci si sommano.
  _allaSorgente() {
    if (this._tratto) this._avanza();
    return this._tratto ? this._posizioneA(this.ctx.currentTime) : this._fermo;
  }

  // Posizione della canzone all'istante T del contesto.
  _posizioneA(T) {
    let tr = this._tratto;
    for (let i = this._storia.length - 1; T < tr.inizio && i >= 0; i--) {
      if (T >= this._storia[i].inizio) tr = this._storia[i];
    }
    if (T < tr.inizio) return this._tratto.offset;
    return Math.min(this._durata, tr.offset + (T - tr.inizio) * tr.v);
  }

  // Collega il correttore dopo il mixer solo a velocità < 1.
  _instrada() {
    const serve = !!this._correttore && this._v < 1;
    if (serve) this._correttore.imposta(1 / this._v);
    if (serve === this._correttoreInUso) return;
    this._mix.disconnect();
    if (serve) {
      this._mix.connect(this._correttore.nodo);
      this._correttore.nodo.connect(this.ctx.destination);
    } else {
      this._correttore.nodo.disconnect();
      this._mix.connect(this.ctx.destination);
    }
    this._correttoreInUso = serve;
  }

  // Sorgenti di tutte le tracce, tutte con lo stesso when e lo stesso offset.
  _sorgenti(when, offset, fine) {
    return this._tracce.map((t) => {
      const s = this.ctx.createBufferSource();
      s.buffer = t.buffer;
      s.playbackRate.value = this._v;
      s.connect(t.gain);
      s.start(when, offset);
      if (fine !== undefined) s.stop(fine);
      return s;
    });
  }

  // Tratto da `offset` che parte all'istante `inizio`. Con il loop attivo (e
  // partenza prima di B) finisce a B e il tratto seguente da A è già programmato.
  _nuovoTratto(inizio, offset) {
    const lp = this._loop;
    const conLoop = lp && offset < lp.b;
    const fine = conLoop ? inizio + (lp.b - offset) / this._v : undefined;
    return { inizio, offset, v: this._v, fine, conLoop, sorgenti: this._sorgenti(inizio, offset, fine), seguente: null };
  }

  _programmaSeguente(tr) {
    if (tr.conLoop) tr.seguente = this._nuovoTratto(tr.fine, this._loop.a);
  }

  _riparti(offset, quando) {
    const ora = this.ctx.currentTime;
    const prima = this._tratto;
    this._fermaSorgenti(ora);
    // il tratto vecchio si sente ancora per la latenza del correttore
    if (prima) this._ricorda(prima);
    this._tratto = this._nuovoTratto(quando > ora ? quando : ora, offset);
    this._programmaSeguente(this._tratto);
    this._programmaSveglia();
  }

  _ricorda(tr) {
    this._storia.push({ inizio: tr.inizio, offset: tr.offset, v: tr.v });
    if (this._storia.length > 8) this._storia.shift();
  }

  // Passa ai tratti del loop già cominciati; chiude la canzone se è finita.
  _avanza() {
    const ora = this.ctx.currentTime;
    let tr = this._tratto;
    while (tr && tr.seguente && ora >= tr.seguente.inizio) {
      if (ora >= tr.seguente.fine) {
        // timer in ritardo di più di un giro: si riparte dal punto giusto del loop
        const { a, b } = this._loop;
        this._riparti(limitaLoop(tr.offset + (ora - tr.inizio) * tr.v, a, b));
        return;
      }
      this._ricorda(tr);
      tr = this._tratto = tr.seguente;
      this._programmaSeguente(tr);
    }
    if (tr && !tr.conLoop) {
      const fineCanzone = tr.inizio + (this._durata - tr.offset) / tr.v + this._latenza();
      if (ora >= fineCanzone) this._finisci();
    }
  }

  _finisci() {
    this._fermaTutto();
    this._fermo = this._durata;
    for (const cb of this._suFine) {
      try { cb(); } catch (e) { console.error(e); }
    }
  }

  _programmaSveglia() {
    if (this._sveglia !== null) this._timer.clearTimeout(this._sveglia);
    this._sveglia = null;
    const tr = this._tratto;
    if (!tr) return;
    const quando = tr.seguente
      ? tr.seguente.inizio
      : tr.inizio + (this._durata - tr.offset) / tr.v + this._latenza();
    const ms = Math.max(0, (quando - this.ctx.currentTime + MARGINE_SVEGLIA) * 1000);
    this._sveglia = this._timer.setTimeout(() => {
      this._sveglia = null;
      this._avanza();
      if (this._tratto) this._programmaSveglia();
    }, ms);
  }

  _fermaSorgenti(quando) {
    for (let tr = this._tratto; tr; tr = tr.seguente) {
      for (const s of tr.sorgenti) {
        try { s.stop(quando); } catch { /* già fermata */ }
      }
    }
  }

  _fermaTutto() {
    this._fermaSorgenti(this.ctx.currentTime);
    this._tratto = null;
    this._storia = [];
    if (this._sveglia !== null) this._timer.clearTimeout(this._sveglia);
    this._sveglia = null;
  }
}

function limita01(v) {
  const n = Number(v);
  return Number.isFinite(n) ? Math.min(1, Math.max(0, n)) : 0;
}
