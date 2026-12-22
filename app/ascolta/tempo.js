// Mette a tempo un loop: cambia la durata senza cambiare l'intonazione (e viceversa).
// Ogni colpo si riprende intatto dall'originale e si mette nel suo punto esatto; se
// rallentando avanza spazio, la coda del colpo va avanti e indietro. Un suono senza colpi
// (un tappeto) si stira con SoundTouch.
import { SimpleFilter, SoundTouch } from "../vendor/soundtouch/soundtouch.js";

const PASSO = 64, FINESTRA = 128, ENTRA = 88; // in campioni: ~1,5 · 3 · 2 ms

// canali: Float32Array (1 o 2) lunghi esattamente un giro di loop. Dà canali lunghi `frame`.
export function adatta(canali, frame, semitoni = 0) {
  const n = canali[0].length;
  if (Math.abs(n - frame) <= 2 && !semitoni) return canali.map((c) => { const o = new Float32Array(frame); o.set(c.subarray(0, frame)); return o; });
  const inizi = attacchi(canali[0]), k = frame / n, vel = 2 ** (semitoni / 12);
  if (!inizi.length) return stira(canali, frame, semitoni);
  return canali.map((c) => {
    const o = new Float32Array(frame);
    inizi.forEach((da, i) => {
      const dopo = i + 1 < inizi.length ? inizi[i + 1] : inizi[0] + n, a = Math.round(da * k), spazio = Math.round(dopo * k) - a;
      const quanto = Math.max(1, dopo - da - 2 * ENTRA), coda = quanto / 2;
      for (let t = -ENTRA; t < spazio; t++) {
        let x = t * vel;
        if (x > quanto) { const r = (x - quanto) % (2 * coda); x = r < coda ? quanto - r : quanto - 2 * coda + r; }
        const peso = Math.min(1, (t + ENTRA) / ENTRA, (spazio - t) / ENTRA), y = da + x, y0 = Math.floor(y), f = y - y0;
        o[(a + t + frame) % frame] += (c[((y0 % n) + n) % n] * (1 - f) + c[(((y0 + 1) % n) + n) % n] * f) * peso;
      }
    });
    return o;
  });
}

const energia = (x, da) => { let t = 0; const n = x.length; for (let k = 0; k < FINESTRA; k++) { const v = x[(da + k + n) % n]; t += v * v; } return Math.sqrt(t); };
function salite(x, quanti, da = 0) {
  const e = Float32Array.from({ length: quanti + 3 }, (_, i) => energia(x, da + (i - 3) * PASSO));
  return Float32Array.from({ length: quanti }, (_, i) => Math.max(0, e[i + 3] - e[i]));
}

// Dove comincia ogni colpo, in campioni.
export function attacchi(x) {
  const q = Math.floor(x.length / PASSO), s = salite(x, q), massimo = s.reduce((a, b) => Math.max(a, b), 0), out = [], VICINI = 28; // ~40 ms
  if (massimo < 1e-3) return out;
  for (let i = 0; i < q; i++) {
    if (s[i] < 0.06 * massimo) continue;
    let picco = true;
    for (let d = -VICINI; d <= VICINI && picco; d++) { const v = s[(i + d + q) % q]; if (v > s[i] || (v === s[i] && d < 0)) picco = false; }
    if (!picco) continue;
    // si risale fino a dove il suono comincia a crescere
    let j = i;
    while (i - j < 6 && s[(j - 1 + q) % q] > 0.15 * s[i]) j--;
    out.push(Math.max(0, j * PASSO + FINESTRA - PASSO));
  }
  return out;
}

function stira(canali, frame, semitoni) {
  const n = canali[0].length, s = canali[0], d = canali[1] || canali[0], st = new SoundTouch();
  st.tempo = n / frame;
  if (semitoni) st.pitchSemitones = semitoni;
  // il loop si dà quattro volte di fila e si tiene il secondo giro: così inizio e fine si
  // incastrano e i margini del calcolo restano fuori
  const fonte = {
    extract(dove, quanti, da) {
      const q = Math.max(0, Math.min(quanti, 4 * n - da));
      for (let i = 0; i < q; i++) { const k = (da + i) % n; dove[2 * i] = s[k]; dove[2 * i + 1] = d[k]; }
      return q;
    },
  };
  const filtro = new SimpleFilter(fonte, st), pezzo = new Float32Array(2 * 4096), margine = Math.min(frame >> 2, 4096);
  const tutto = [new Float32Array(2 * frame + margine), new Float32Array(2 * frame + margine)];
  for (let pos = 0; pos < tutto[0].length;) {
    const q = filtro.extract(pezzo, 4096);
    if (!q) break;
    for (let i = 0; i < q && pos + i < tutto[0].length; i++) { tutto[0][pos + i] = pezzo[2 * i]; tutto[1][pos + i] = pezzo[2 * i + 1]; }
    pos += q;
  }
  const da = frame + ritardo(s, tutto[0], frame, margine);
  return tutto.slice(0, canali.length).map((c) => c.slice(da, da + frame));
}

// SoundTouch sposta tutto di una ventina di millisecondi: si confrontano gli attacchi prima
// e dopo e si taglia dove combaciano.
function ritardo(prima, dopo, frame, margine) {
  const q = Math.floor(frame / PASSO), m = Math.floor(margine / PASSO), a = new Float32Array(q), k = prima.length / frame;
  for (let i = 0; i < q; i++) a[i] = Math.max(0, energia(prima, Math.round(i * PASSO * k)) - energia(prima, Math.round((i - 3) * PASSO * k)));
  const b = salite(dopo, q + 2 * m, frame - m * PASSO);
  let migliore = 0, dove = 0;
  for (let d = -m; d <= m; d++) {
    let t = 0;
    for (let i = 0; i < q; i++) t += a[i] * b[i + d + m];
    if (t > migliore) { migliore = t; dove = d; }
  }
  return dove * PASSO;
}

const LETTERE = { C: 0, D: 2, E: 4, F: 5, G: 7, A: 9, B: 11 };
// Tonalità scritta nel nome («Am», «C#min», «F maj», o una lettera in fondo): la sua
// tonica maggiore relativa (0-11), così La minore e Do sono la stessa. null: non c'è.
export function tonalitaDalNome(file) {
  const t = ` ${file.replace(/\.[a-z0-9]{2,4}$/i, "").replace(/[_\-()[\],]+/g, " ")} `;
  const m = / ([A-G])([#♯b♭]?) ?(minor|min|m|major|maj) /.exec(t) || / ([A-G])([#♯b♭])() /.exec(t) || / ([A-G])()()$/.exec(t.replace(/ \d{2,3} ?bpm /i, " ").trimEnd());
  if (!m) return null;
  return (LETTERE[m[1]] + (/[#♯]/.test(m[2]) ? 1 : m[2] ? 11 : 0) + (/^m(in|inor)?$/.test(m[3]) ? 3 : 0)) % 12;
}
// Semitoni (da −5 a 6) per portare un loop da una tonalità a quella del giro.
export const semitoniVerso = (da, a) => { const d = ((a - da) % 12 + 12) % 12; return d > 6 ? d - 12 : d; };

// Battiti e velocità di un loop caricato dall'utente, dal nome del file e dalla durata.
// Dà {nome, bpm, battiti, durata}: `durata` è la parte che si ripete.
export function capisci(file, secondi) {
  const nome = file.replace(/\.[a-z0-9]{2,4}$/i, "").replace(/[_\s]+/g, " ").trim().slice(0, 60) || "Loop";
  const m = /(?:^|[^0-9])(\d{2,3})\s*[-_ ]?\s*bpm/i.exec(file) || /bpm\s*[-_ ]?\s*(\d{2,3})(?![0-9])/i.exec(file), scritto = m ? Number(m[1]) : 0;
  if (scritto >= 40 && scritto <= 240) {
    const b = secondi * scritto / 60, quarti = Math.max(1, Math.round(b / 4)) * 4;
    const battiti = Math.abs(b - quarti) < 1 && b > 2 ? quarti : Math.max(1, Math.round(b)), durata = battiti * 60 / scritto;
    // quasi giusto: la durata del file è più precisa del numero nel nome
    return Math.abs(durata - secondi) < 0.02 * secondi || durata > secondi ? { nome, battiti, bpm: battiti * 60 / secondi, durata: secondi } : { nome, battiti, bpm: scritto, durata };
  }
  const battiti = [2, 4, 8, 16, 32, 64, 128].reduce((a, b) => (Math.abs(Math.log2(b * 60 / secondi / 100)) < Math.abs(Math.log2(a * 60 / secondi / 100)) ? b : a));
  return { nome, battiti, bpm: battiti * 60 / secondi, durata: secondi };
}
