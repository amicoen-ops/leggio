// Dal microfono allo spettro che vuole la rete BTC: 144 bande (24 per ottava da Do1),
// una riga ogni 2048/22050 s, in logaritmo. È la CQT di librosa, con cui la rete è
// stata addestrata, calcolata in modo diretto: la banda più alta è a 2 kHz, quindi
// basta un audio a ~6 kHz e il conto è leggero anche su un telefono.

export const BANDE = 144;
export const RIGHE = 108;                 // righe che la rete guarda insieme (10 s)
export const PASSO = 2048 / 22050;        // secondi fra una riga e l'altra
const DO1 = 32.70319566257483;
const PER_OTTAVA = 24;
const RATIO = 2 ** (2 / PER_OTTAVA);
const Q = (RATIO + 1) / (RATIO - 1);
const MINIMO = 1e-6;
const FREQ_BASE = 6000;
const PROVVISORIE = 6;  // le ultime righe si ricalcolano: ai bassi manca ancora il «dopo»

// Livello medio a cui si porta lo spettro prima della rete: il microfono può essere
// lontano o basso, la rete invece conosce solo canzoni a volume pieno.
const MEDIA = -2.2279364109039306, DEVIAZIONE = 1.719106559064301, LIVELLO = -2.7;

export class Spettro {
  constructor(frequenza) {
    this.fattore = Math.max(1, Math.round(frequenza / FREQ_BASE));
    this.sr = frequenza / this.fattore;
    this.filtro = passaBasso(this.fattore);
    this.coda = new Float32Array(this.filtro.length); this.iCoda = 0; this.conta = 0;
    this.nuclei = Array.from({ length: BANDE }, (_, k) => nucleo(DO1 * 2 ** (k / PER_OTTAVA), this.sr));
    this.meta = Math.ceil(this.nuclei[0].re.length / 2);
    // anello: serve l'audio delle righe provvisorie più la finestra più lunga
    this.anello = new Float32Array(Math.ceil(this.sr * 6));
    this.scritti = 0;
    this.righe = [];      // ultime RIGHE righe, Float32Array(BANDE)
    this.prossima = 0;    // indice assoluto della prossima riga definitiva
    this.volume = 0;      // valore efficace, con discesa lenta
  }

  aggiungi(campioni) {
    const { filtro, coda, anello } = this, n = filtro.length, N = anello.length;
    let q = 0;
    for (let i = 0; i < campioni.length; i++) {
      const x = campioni[i];
      q += x * x;
      coda[this.iCoda] = x;
      this.iCoda = this.iCoda + 1 === n ? 0 : this.iCoda + 1;
      if (++this.conta < this.fattore) continue;
      this.conta = 0;
      let s = 0, k = this.iCoda;
      for (let j = 0; j < n; j++) { s += filtro[j] * coda[k]; k = k + 1 === n ? 0 : k + 1; }
      anello[this.scritti++ % N] = s;
    }
    const v = Math.sqrt(q / Math.max(1, campioni.length)), t = campioni.length / (this.sr * this.fattore);
    this.volume = Math.max(v, this.volume * Math.exp(-t / 0.4));
  }

  get secondi() { return this.scritti / this.sr; }

  riga(indice) {
    const centro = Math.round(indice * PASSO * this.sr), { anello, scritti } = this, N = anello.length;
    const primo = Math.max(0, scritti - N), out = new Float32Array(BANDE);
    for (let b = 0; b < BANDE; b++) {
      const { re, im, scala } = this.nuclei[b], da = centro - (re.length >> 1);
      let a = 0, c = 0;
      const i0 = Math.max(0, primo - da), i1 = Math.min(re.length, scritti - da);
      let p = (da + i0) % N;
      for (let i = i0; i < i1; i++) { const x = anello[p]; a += x * re[i]; c += x * im[i]; p = p + 1 === N ? 0 : p + 1; }
      out[b] = Math.log(Math.hypot(a, c) * scala + MINIMO);
    }
    return out;
  }

  // Ingresso della rete: {dati: Float32Array(RIGHE × BANDE), ultima} dove `ultima` è
  // l'indice assoluto dell'ultima riga. null se non c'è ancora abbastanza audio.
  finestra() {
    const ultima = Math.floor((this.scritti - 1) / (PASSO * this.sr));
    if (ultima < PROVVISORIE) return null;
    // se si è rimasti indietro (app in pausa) si salta quello che non è più nell'anello
    const persa = Math.floor((this.scritti - this.anello.length) / (PASSO * this.sr)) + PROVVISORIE + 1;
    if (this.prossima < persa) { this.righe = []; this.prossima = persa; }
    while (this.prossima <= ultima - PROVVISORIE) {
      this.righe.push(this.riga(this.prossima++));
      if (this.righe.length > RIGHE) this.righe.shift();
    }
    const tutte = this.righe.slice(-(RIGHE - PROVVISORIE));
    for (let i = this.prossima; i <= ultima; i++) tutte.push(this.riga(i));
    return { dati: normalizza(tutte), ultima, piene: tutte.length };
  }
}

// Righe -> ingresso della rete, a livello fisso; le righe che mancano restano silenzio.
export function normalizza(righe) {
  let somma = 0, n = 0;
  for (const r of righe) for (const v of r) { somma += v; n++; }
  const sposta = LIVELLO - (n ? somma / n : 0);
  const out = new Float32Array(RIGHE * BANDE).fill((Math.log(MINIMO) - MEDIA) / DEVIAZIONE);
  righe.forEach((r, i) => {
    const base = (RIGHE - righe.length + i) * BANDE;
    for (let b = 0; b < BANDE; b++) out[base + b] = (r[b] + sposta - MEDIA) / DEVIAZIONE;
  });
  return out;
}

function nucleo(f, sr) {
  const lung = (Q * sr) / f, n = Math.floor(lung) | 1, re = new Float32Array(n), im = new Float32Array(n);
  let somma = 0;
  for (let i = 0; i < n; i++) {
    const w = 0.5 - 0.5 * Math.cos((2 * Math.PI * (i + 0.5)) / n), fase = (2 * Math.PI * f * (i - (n >> 1))) / sr;
    re[i] = w * Math.cos(fase); im[i] = w * Math.sin(fase); somma += w;
  }
  // come librosa con scale=True, riportato alla lunghezza che avrebbe a 22050 Hz
  return { re, im, scala: Math.sqrt((Q * 22050) / f) / somma };
}

function passaBasso(fattore) {
  if (fattore === 1) return Float64Array.of(1);
  const taps = fattore * 24 + 1, meta = (taps - 1) / 2, fc = 0.43 / fattore, h = new Float64Array(taps);
  let somma = 0;
  for (let i = 0; i < taps; i++) {
    const x = i - meta, w = 0.5 - 0.5 * Math.cos((2 * Math.PI * (i + 0.5)) / taps);
    h[i] = (x === 0 ? 2 * fc : Math.sin(2 * Math.PI * fc * x) / (Math.PI * x)) * w;
    somma += h[i];
  }
  return h.map((v) => v / somma);
}
