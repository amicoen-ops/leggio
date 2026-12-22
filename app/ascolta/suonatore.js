// Suona un giro salvato: battito e accompagnamento sintetici, a tempo sull'orologio
// dell'audio. La pagina chiede solo `posizione()`.
import { noteAccordo, radice, trasporta } from "./armonia.js";

const ANTICIPO = 0.25;   // secondi di suono preparati in anticipo
export const CONTEGGIO = 4;

// Il percorso da suonare, un battito alla volta: puro, senza audio.
export class Percorso {
  constructor(giri, quale = 0) { this.giri = giri; this.quale = quale; this.prossimo = null; this.conta = -CONTEGGIO; this.i = 0; this.b = 0; }

  // Il cambio di giro avviene alla fine di quello in corso (subito, durante il conteggio).
  scegli(quale) {
    if (this.conta < 0) { this.quale = quale; this.prossimo = null; } else this.prossimo = quale === this.quale ? null : quale;
  }

  // {giro, indice, battito, accordo}: battito 0 = l'accordo comincia; indice -1 = conteggio.
  avanza() {
    if (this.conta < 0) { const battito = CONTEGGIO + this.conta++; return { giro: this.quale, indice: -1, battito, accordo: null }; }
    const s = this.giri[this.quale][this.i], out = { giro: this.quale, indice: this.i, battito: this.b, accordo: s.accordo };
    if (++this.b >= s.battiti) {
      this.b = 0;
      if (++this.i >= this.giri[this.quale].length) {
        this.i = 0;
        if (this.prossimo !== null) { this.quale = this.prossimo; this.prossimo = null; }
      }
    }
    return out;
  }
}

export class Suonatore {
  // opzioni: {bpm, traspo, accordi, battito, senzaBasso}, si possono cambiare mentre suona
  constructor(giri, quale, opzioni) {
    this.opzioni = { ...opzioni };
    this.percorso = new Percorso(giri, quale);
    this.ctx = new AudioContext();
    this.uscita = new DynamicsCompressorNode(this.ctx, { threshold: -14 });
    this.uscita.connect(this.ctx.destination);
    this.fila = []; this.adesso = null;
  }

  async avvia() {
    await this.ctx.resume();
    this.tempo = this.ctx.currentTime + 0.1;
    this.timer = setInterval(() => this.prepara(), 60);
    this.prepara();
  }

  prepara() {
    // dopo un blocco del telefono si riparte da adesso, senza recuperare tutto insieme
    if (this.tempo < this.ctx.currentTime) this.tempo = this.ctx.currentTime + 0.05;
    while (this.tempo < this.ctx.currentTime + ANTICIPO) {
      const p = this.percorso.avanza(), uno = 60 / this.opzioni.bpm;
      this.fila.push({ quando: this.tempo, p });
      if (p.indice < 0 || this.opzioni.battito) this.colpo(this.tempo, p.battito === 0);
      if (p.indice >= 0 && this.opzioni.accordi) this.accordo(p, uno);
      this.tempo += uno;
    }
  }

  // Dove si è nel suono che esce adesso dall'altoparlante.
  posizione() {
    const t = this.ctx.currentTime - (this.ctx.outputLatency || 0);
    while (this.fila.length && this.fila[0].quando <= t) this.adesso = this.fila.shift().p;
    return this.adesso;
  }

  nota(midi, quando, durata, forza, tipo) {
    const o = new OscillatorNode(this.ctx, { type: tipo, frequency: 440 * 2 ** ((midi - 69) / 12) }), g = new GainNode(this.ctx, { gain: 0 });
    g.gain.setValueAtTime(0, quando);
    g.gain.linearRampToValueAtTime(forza, quando + 0.01);
    g.gain.exponentialRampToValueAtTime(0.001, quando + durata);
    o.connect(g).connect(this.uscita);
    o.start(quando); o.stop(quando + durata + 0.02);
  }

  colpo(quando, forte) { this.nota(forte ? 96 : 91, quando, 0.05, forte ? 0.35 : 0.2, "square"); }

  accordo(p, uno) {
    const forte = p.battito === 0, a = trasporta(p.accordo, this.opzioni.traspo || 0);
    if (!this.opzioni.senzaBasso && p.battito % 2 === 0) this.nota(40 + ((radice(a) + 8) % 12), this.tempo, uno * 1.8, 0.4, "triangle");
    // le tre note in una zona fissa (Sol3-Fa♯4), così i cambi non saltano; arpeggio rapidissimo
    noteAccordo(a).map((n) => 55 + ((n + 5) % 12)).sort((a, b) => a - b)
      .forEach((m, i) => this.nota(m, this.tempo + i * 0.012, uno * (forte ? 1.6 : 0.9), forte ? 0.2 : 0.11, "triangle"));
  }

  ferma() { clearInterval(this.timer); this.ctx.close(); }
}
