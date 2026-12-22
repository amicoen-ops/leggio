// Dalle probabilità della rete agli accordi nel tempo, e dagli accordi al giro.
import { NESSUNO, noteAccordo, stimaTonalita } from "./armonia.js";
import { PASSO } from "./spettro.js";

export const CLASSI = 25;       // 24 accordi + «nessun accordo»
const MEMORIA = Math.round(90 / PASSO);  // si ricordano gli ultimi 90 s
const MATURE = Math.round(1.2 / PASSO);  // dopo 1,2 s una riga cambia poco

// Uscita della rete BTC (Do, Dom, Do♯, Do♯m, … , nessuno) -> nostri numeri; 24 = nessuno.
export const daBTC = (i) => (i === 24 ? 24 : (i >> 1) + (i & 1 ? 12 : 0));

export class LineaDelTempo {
  constructor() { this.azzera(); }

  azzera() { this.righe = []; this.prima = 0; this.ora = NESSUNO; this.sfida = null; this.durate = new Float64Array(24); this.contate = 0; }

  get fine() { return this.prima + this.righe.length; }

  // `prob`: RIGHE × 25 della rete, l'ultima riga ha indice assoluto `ultima`. Le righe
  // più nuove si riscrivono a ogni passaggio (la rete le vede con più contesto).
  // `piene`: quante righe contengono audio vero. `silenzio`: adesso non suona niente.
  aggiungi(prob, ultima, piene, silenzio) {
    const totale = prob.length / CLASSI, riscrivi = Math.min(piene, 40);
    for (let k = riscrivi - 1; k >= 0; k--) {
      const indice = ultima - k;
      if (indice > this.fine) { this.righe = []; this.prima = indice; this.contate = indice; }
      if (indice < this.prima) continue;
      const r = new Float32Array(CLASSI), da = (totale - 1 - k) * CLASSI;
      for (let c = 0; c < CLASSI; c++) r[daBTC(c)] = prob[da + c];
      const pos = indice - this.prima;
      if (pos < this.righe.length) {
        if (this.righe[pos][24] === 1) continue; // già segnata come silenzio
        this.righe[pos] = r;
      } else {
        if (silenzio) { r.fill(0); r[24] = 1; }
        this.righe.push(r);
      }
    }
    const extra = this.righe.length - MEMORIA;
    if (extra > 0) { this.righe.splice(0, extra); this.prima += extra; }
    for (; this.contate < this.fine - MATURE; this.contate++) {
      const r = this.righe[this.contate - this.prima];
      if (!r) continue;
      for (let a = 0; a < 24; a++) this.durate[a] = this.durate[a] * 0.9995 + r[a] * PASSO;
    }
    this.aggiornaOra(silenzio);
  }

  get tonalita() { return stimaTonalita(Array.from(this.durate)); }

  // Accordo di adesso: media delle righe recenti; per cambiare, il nuovo deve
  // vincere nettamente oppure per due passaggi di fila (niente sfarfallio).
  aggiornaOra(silenzio) {
    if (silenzio) { this.ora = NESSUNO; this.sfida = null; return; }
    const v = media(this.righe.slice(-7, -2));
    if (!v) return;
    const a = piuAlto(v), nuovo = a === 24 ? NESSUNO : a;
    if (nuovo === this.ora) { this.sfida = null; return; }
    if (v[a] > 0.75 || this.sfida === nuovo) { this.ora = nuovo; this.sfida = null; } else this.sfida = nuovo;
  }

  // Accordi uno dopo l'altro: [{accordo, inizio, fine}] in secondi, senza lampi più corti
  // di `minimo` secondi. L'ultimo può ancora allungarsi.
  accordi(minimo = 0.6) {
    return segmenti(viterbi(this.righe, 3), minimo / PASSO).map((s) => ({
      accordo: s.accordo, inizio: (this.prima + s.da) * PASSO, fine: (this.prima + s.a) * PASSO,
    }));
  }
}

const piuAlto = (v) => { let m = 0; for (let i = 1; i < v.length; i++) if (v[i] > v[m]) m = i; return m; };

function media(righe) {
  if (!righe.length) return null;
  const v = new Float64Array(CLASSI);
  for (const r of righe) for (let c = 0; c < CLASSI; c++) v[c] += r[c] / righe.length;
  return v;
}

// Percorso migliore fra gli accordi, dove ogni cambio costa. Con `anello` la fine si
// attacca all'inizio (serve per il giro: si percorre due volte e si tiene la seconda).
function viterbi(righe, costo, anello = false) {
  const n = righe.length, giri = anello ? 3 : 1;
  let punti = new Float64Array(CLASSI);
  const da = [];
  for (let i = 0; i < n * giri; i++) {
    const m = piuAlto(punti), salto = punti[m] - costo, r = righe[i % n], d = new Uint8Array(CLASSI), nuovi = new Float64Array(CLASSI);
    for (let c = 0; c < CLASSI; c++) {
      if (punti[c] >= salto) { nuovi[c] = punti[c]; d[c] = c; } else { nuovi[c] = salto; d[c] = m; }
      nuovi[c] += Math.log(r[c] + 0.02);
    }
    punti = nuovi; da.push(d);
  }
  const out = new Array(n);
  let c = piuAlto(punti);
  for (let i = n * giri - 1; i >= 0; i--) { if (!anello || Math.floor(i / n) === 1) out[i % n] = c; c = da[i][c]; }
  return out;
}

function segmenti(accordi, minimo) {
  let s = [];
  accordi.forEach((c, i) => {
    const a = c === 24 ? NESSUNO : c, u = s[s.length - 1];
    if (u && u.accordo === a) u.a = i + 1; else s.push({ accordo: a, da: i, a: i + 1 });
  });
  for (;;) {
    const k = s.findIndex((x, i) => i < s.length - 1 && x.a - x.da < minimo);
    if (k < 0 || s.length < 2) return s;
    if (k > 0) s[k - 1].a = s[k].a; else s[1].da = s[0].da;
    s.splice(k, 1);
    s = s.reduce((o, x) => { const u = o[o.length - 1]; if (u && u.accordo === x.accordo) u.a = x.a; else o.push(x); return o; }, []);
  }
}

// --- Il giro

const PERIODO_MIN = 3, PERIODO_MAX = 34; // secondi
const SOGLIA = 0.6;
const ACCORDI_MAX = 8;                 // più lungo di così è un pezzo di canzone, non un giro
export const RITARDO = 0.45;             // secondi fra il suono e l'accordo riconosciuto

// Cerca il giro che si ripete alla fine della linea del tempo.
// Dà null oppure {accordi: [{accordo, durata}], periodo, inizio, fiducia}: `inizio` è un
// istante (secondi) in cui il giro parte, così si sa sempre a che punto si è.
export function trovaGiro(linea) {
  const righe = linea.righe.slice(0, Math.max(0, linea.righe.length - 4)), n = righe.length;
  const pMin = Math.round(PERIODO_MIN / PASSO), pMax = Math.min(Math.round(PERIODO_MAX / PASSO), Math.floor(n / 2));
  if (pMax < pMin) return null;
  const voti = new Float64Array(pMax + 1);
  for (let p = pMin; p <= pMax; p++) {
    // quanto le ultime righe somigliano a quelle di un periodo prima
    const quante = Math.min(n - p, Math.max(p, Math.round(14 / PASSO)));
    let s = 0;
    for (let i = n - quante; i < n; i++) s += somiglianza(righe[i], righe[i - p]);
    voti[p] = s / quante;
  }
  const massimi = [];
  for (let p = pMin + 1; p < pMax; p++) if (voti[p] >= SOGLIA && voti[p] >= voti[p - 1] && voti[p] >= voti[p + 1]) massimi.push(p);
  if (pMax > pMin && voti[pMax] >= SOGLIA && voti[pMax] > voti[pMax - 1]) massimi.push(pMax);
  if (!massimi.length) return null;
  const top = Math.max(...massimi.map((p) => voti[p]));
  // il più corto fra quelli quasi buoni quanto il migliore: gli altri sono multipli
  for (const p of massimi) {
    if (voti[p] < top - 0.07) continue;
    const g = componi(righe, p, linea);
    if (g) return { ...g, fiducia: voti[p] };
  }
  return null;
}

function somiglianza(a, b) {
  if (a[24] > 0.5 || b[24] > 0.5) return 0;
  let s = 0, x = 0, y = 0;
  for (let c = 0; c < 24; c++) { s += a[c] * b[c]; x += a[c] * a[c]; y += b[c] * b[c]; }
  return s / (Math.sqrt(x * y) + 1e-9);
}

// Media delle ultime ripetizioni (al più 4, finché somigliano): gli errori di una
// ripetizione li corregge un'altra. Poi si ricavano gli accordi, ad anello.
function componi(righe, p, linea) {
  const n = righe.length, ultima = righe.slice(n - p), blocchi = [ultima];
  for (let k = 2; k <= 4 && n - k * p >= 0; k++) {
    const b = righe.slice(n - k * p, n - (k - 1) * p);
    let s = 0;
    for (let i = 0; i < p; i++) s += somiglianza(b[i], ultima[i]);
    if (s / p < SOGLIA - 0.1) break;
    blocchi.push(b);
  }
  const medie = Array.from({ length: p }, (_, i) => media(blocchi.map((b) => b[i])));
  const c = viterbi(medie, 5, true).map((x) => (x === 24 ? NESSUNO : x));
  // segmenti sull'anello
  const tagli = [];
  for (let i = 0; i < p; i++) if (c[i] !== c[(i + p - 1) % p]) tagli.push(i);
  if (tagli.length < 2) return null; // un accordo solo non è un giro
  let seg = tagli.map((t, i) => ({ accordo: c[t], da: t, lung: (tagli[(i + 1) % tagli.length] - t + p) % p || p }));
  seg = unisci(seg.filter((s) => s.accordo !== NESSUNO && s.lung * PASSO >= 0.45));
  // due o più giri uguali di fila (con durate un po' diverse) sono un giro solo
  let giri = 1;
  for (let m = Math.floor(seg.length / 2); m >= 2; m--) {
    if (seg.length % m || !seg.every((s, i) => s.accordo === seg[i % m].accordo)) continue;
    giri = seg.length / m;
  }
  if (giri > 1) { return componi(righe, Math.round(p / giri), linea); }
  if (seg.length < 2 || seg.length > ACCORDI_MAX) return null;
  const k = partenza(seg, linea.tonalita);
  seg = [...seg.slice(k), ...seg.slice(0, k)];
  // le durate riempiono tutto il periodo: ogni accordo dura fino al successivo
  const accordi = seg.map((s, i) => ({
    accordo: s.accordo, durata: (((seg[(i + 1) % seg.length].da - s.da + p) % p) || p) * PASSO,
  }));
  return { accordi, periodo: p * PASSO, inizio: (linea.prima + n - p + seg[0].da) * PASSO };
}

function unisci(seg) {
  const o = [];
  for (const s of seg) { const u = o[o.length - 1]; if (u && u.accordo === s.accordo) u.lung += s.lung; else o.push({ ...s }); }
  if (o.length > 1 && o[0].accordo === o[o.length - 1].accordo) { const u = o.pop(); o[0].da = u.da; o[0].lung += u.lung; }
  return o;
}

// Da dove si scrive il giro: dalla tonica se c'è (la più lunga), se no dall'accordo più lungo.
function partenza(seg, tonalita) {
  const tonica = tonalita ? tonalita.tonica + (tonalita.minore ? 12 : 0) : -9;
  let k = 0;
  const voto = (s) => s.lung + (s.accordo === tonica ? 1e6 : 0);
  seg.forEach((s, i) => { if (voto(s) > voto(seg[k])) k = i; });
  return k;
}

// Stessi accordi nello stesso ordine, da qualunque punto si parta?
export function stessoGiro(a, b) {
  const x = a.accordi.map((s) => s.accordo), y = b.accordi.map((s) => s.accordo);
  if (x.length !== y.length) return false;
  return x.some((_, k) => x.every((c, i) => c === y[(i + k) % y.length]));
}

// Lo stesso giro sentito un po' diverso: un solo accordo cambia, e in uno che ha due
// note in comune (La♭m al posto di Si, per esempio). Dà di quanto è girato, o -1.
function giroSimile(a, b) {
  const x = a.accordi, y = b.accordi, n = x.length;
  if (n !== y.length || n < 3) return -1;
  for (let k = 0; k < n; k++) {
    const diversi = x.map((s, i) => [s.accordo, y[(i + k) % n].accordo]).filter(([p, q]) => p !== q);
    if (diversi.length <= 1 && diversi.every(([p, q]) => inComune(p, q) === 2)) return k;
  }
  return -1;
}
const inComune = (a, b) => { const q = noteAccordo(b); return noteAccordo(a).filter((n) => q.includes(n)).length; };

function indiceA(giro, t) {
  const { accordi, periodo } = giro;
  let x = (((t - giro.inizio) % periodo) + periodo) % periodo, k = 0;
  while (k < accordi.length - 1 && x >= accordi[k].durata) x -= accordi[k++].durata;
  return k;
}

// A che punto del giro si è all'istante `t`, sapendo che `ora` è l'accordo che suonava
// RITARDO secondi fa: fra gli accordi uguali a `ora` vince il più vicino secondo
// l'orologio. -1: l'accordo non è nel giro.
export function posizioneNelGiro(giro, t, ora) {
  if (ora === NESSUNO) return -1;
  const { accordi } = giro, n = accordi.length, k = indiceA(giro, t - RITARDO);
  for (const d of [0, 1, -1, 2, -2, 3, -3, 4, -4]) {
    const i = (((k + d) % n) + n) % n;
    if (accordi[i].accordo === ora) return i;
  }
  return accordi.findIndex((s) => s.accordo === ora);
}

// `corto` è un pezzo di `lungo`? Stessi accordi nello stesso ordine, ma ne manca qualcuno.
function pezzoDi(corto, lungo) {
  const x = corto.accordi.map((s) => s.accordo), y = lungo.accordi.map((s) => s.accordo);
  if (x.length >= y.length) return false;
  return y.some((_, k) => { let i = 0; for (let j = 0; j < y.length; j++) if (y[(j + k) % y.length] === x[i]) i++; return i >= x.length; });
}
const POCHE = 6; // ricerche (2 s l'una): un giro sentito meno di così era un primo tentativo

// I giri del brano, nell'ordine in cui si sono sentiti (strofa, ritornello…).
export class Giri {
  constructor() { this.lista = []; this.attuale = -1; this.nuovo = null; }

  // Un giro nuovo entra solo se confermato da due ricerche di fila.
  aggiungi(giro) {
    if (!giro) { this.nuovo = null; return; }
    const i = this.lista.findIndex((g) => stessoGiro(g, giro));
    if (i >= 0) { this.lista[i] = { ...giro, volte: this.lista[i].volte + 1 }; this.attuale = i; this.nuovo = null; return; }
    for (let j = 0; j < this.lista.length; j++) {
      const k = giroSimile(giro, this.lista[j]), noto = this.lista[j];
      if (k < 0) continue;
      // si tengono i nomi già mostrati, con i tempi appena sentiti
      const n = giro.accordi.length;
      this.lista[j] = { ...giro, volte: noto.volte + 1, accordi: giro.accordi.map((s, x) => ({ ...s, accordo: noto.accordi[(x + k) % n].accordo })) };
      this.attuale = j; this.nuovo = null;
      return;
    }
    if (this.nuovo && stessoGiro(this.nuovo, giro)) {
      // all'inizio si riconosce solo un pezzo del giro: quando arriva intero lo sostituisce
      this.lista = this.lista.filter((g) => g.volte >= POCHE || !pezzoDi(g, giro));
      this.lista.push({ ...giro, volte: 2 });
      if (this.lista.length > 6) this.lista.shift();
      this.attuale = this.lista.length - 1;
      this.nuovo = null;
    } else this.nuovo = giro;
  }

  get giro() { return this.lista[this.attuale] || null; }
}
