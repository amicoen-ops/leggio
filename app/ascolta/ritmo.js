// La velocità della musica (battiti al minuto) dai colpi che si sentono: attacchi in
// quattro bande ogni 10 ms, poi autocorrelazione degli ultimi 30 secondi.
const PASSO = 0.01, MEMORIA = 3000, MINIMI = 800; // passi da 10 ms: 30 s e 8 s
const TAGLI = [150, 800, 4000]; // Hz

export class Ritmo {
  constructor(frequenza) {
    this.passo = Math.round(frequenza * PASSO); this.fps = frequenza / this.passo;
    this.k = TAGLI.map((f) => 1 - Math.exp(-2 * Math.PI * f / frequenza));
    this.y = [0, 0, 0]; this.e = [0, 0, 0, 0]; this.n = 0; this.prima = null; this.attacchi = []; this.lette = [];
  }

  aggiungi(x) {
    const { k, y, e } = this;
    for (let i = 0; i < x.length; i++) {
      const v = x[i];
      for (let b = 0; b < 3; b++) y[b] += k[b] * (v - y[b]);
      e[0] += y[0] * y[0]; e[1] += (y[1] - y[0]) ** 2; e[2] += (y[2] - y[1]) ** 2; e[3] += (v - y[2]) ** 2;
      if (++this.n < this.passo) continue;
      const l = e.map((q) => Math.log(q / this.passo + 1e-9));
      let s = 0;
      if (this.prima) for (let b = 0; b < 4; b++) s += Math.max(0, l[b] - this.prima[b]);
      this.prima = l.map((q, b) => (this.prima ? this.prima[b] * 0.5 + q * 0.5 : q));
      this.attacchi.push(s);
      e.fill(0); this.n = 0;
    }
    if (this.attacchi.length > MEMORIA) this.attacchi.splice(0, this.attacchi.length - MEMORIA);
  }

  // Funzione che dice quanto una velocità torna con i colpi (0-1 circa); null se ha sentito poco.
  voto() {
    const n = this.attacchi.length;
    if (n < MINIMI) return null;
    // si toglie la media locale: contano i colpi, non il volume
    const x = new Float64Array(n), W = 20;
    let s = 0;
    for (let i = -W; i < n; i++) { s += this.attacchi[i + W] || 0; s -= this.attacchi[i - W - 1] || 0; if (i >= 0) x[i] = this.attacchi[i] - s / (2 * W + 1); }
    const max = Math.min(n >> 1, 700), r = new Float64Array(max + 1);
    for (let d = 0; d <= max; d++) { let t = 0; for (let i = d; i < n; i++) t += x[i] * x[i - d]; r[d] = t / (n - d); }
    const zero = r[0] || 1, a = (d) => { const i = Math.floor(d), f = d - i; return i + 1 > max ? 0 : (r[i] * (1 - f) + r[i + 1] * f) / zero; };
    // un battito torna dopo 1, 2, 3, 4 e 8 battiti
    return (bpm) => { const u = 60 * this.fps / bpm; return (a(u) + a(2 * u) + 0.5 * a(3 * u) + a(4 * u) + 0.5 * a(8 * u)) / 4; };
  }

  // La velocità su cui concordano le ultime letture: una lettura a metà o al doppio non conta.
  // Da chiamare ogni paio di secondi. null se non si è ancora sentito un ritmo.
  aggiorna() {
    const v = this.velocita;
    if (v) { this.lette.push(v.bpm); if (this.lette.length > 11) this.lette.shift(); }
    let m = null;
    for (const a of this.lette) { const n = this.lette.filter((b) => Math.abs(b / a - 1) < 0.02); if (!m || n.length >= m.length) m = n; }
    return m && m.reduce((x, y) => x + y, 0) / m.length;
  }

  // {bpm, voto} più probabile fra 60 e 180, o null.
  get velocita() {
    const v = this.voto();
    if (!v) return null;
    let m = null;
    for (let bpm = 60; bpm <= 180; bpm *= 1.002) {
      const p = v(bpm) * Math.exp(-0.5 * (Math.log2(bpm / 104) / 0.7) ** 2);
      if (!m || p > m.p) m = { p, bpm };
    }
    return m.p > 0.03 ? { bpm: m.bpm, voto: m.p } : null;
  }
}
