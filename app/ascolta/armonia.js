// Accordi semplici come numeri: 0-11 maggiori (0 = Do), 12-23 minori, -1 nessuno.

export const NESSUNO = -1;
export const mod12 = (n) => ((n % 12) + 12) % 12;
export const radice = (a) => a % 12;
export const minore = (a) => a >= 12;
// fondamentale, terza, quinta
export const noteAccordo = (a) => [radice(a), mod12(radice(a) + (minore(a) ? 3 : 4)), mod12(radice(a) + 7)];

const DIESIS = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"];
const BEMOLLI = ["C", "Db", "D", "Eb", "E", "F", "Gb", "G", "Ab", "A", "Bb", "B"];
const DOREMI = { C: "Do", D: "Re", E: "Mi", F: "Fa", G: "Sol", A: "La", B: "Si" };
// stessi criteri di pc/leggio/armonia.py: maggiori che si scrivono coi bemolli
const A_BEMOLLI = new Set([1, 3, 5, 6, 8, 10]);
// per grado della maggiore: true = si scrive abbassato (♭) quando la nota non è in scala
const GRADO_BEMOLLE = new Set([3, 8, 10]);

export function nomeNota(pc, tonalita, doremi = false) {
  let nome;
  if (!tonalita) nome = [1, 6, 8].includes(pc) ? DIESIS[pc] : BEMOLLI[pc]; // C#, F#, G# ma Eb, Bb
  else {
    const grado = mod12(pc - tonalita.relativa);
    nome = (A_BEMOLLI.has(tonalita.relativa) || GRADO_BEMOLLE.has(grado) && !(tonalita.minore && grado === 8) ? BEMOLLI : DIESIS)[pc];
  }
  if (doremi) nome = DOREMI[nome[0]] + nome.slice(1);
  return nome.replace("#", "♯").replace("b", "♭");
}

export function nomeAccordo(a, tonalita, doremi = false) {
  if (a === NESSUNO || a === null || a === undefined) return "—";
  return nomeNota(radice(a), tonalita, doremi) + (minore(a) ? "m" : "");
}

// Accordi della tonalità maggiore (I ii iii IV V vi) con quanto pesano.
const GRADI = [[0, 1], [14, 0.8], [16, 0.7], [5, 1], [7, 1], [21, 1]];

// `durate`: quanto si è sentito ogni accordo (24 valori, secondi).
// Dà {tonica, minore, relativa} (relativa = la maggiore con la stessa armatura) o null.
export function stimaTonalita(durate) {
  if (durate.reduce((s, d) => s + d, 0) < 4) return null;
  let migliore = null;
  const prova = (voto, t) => { if (!migliore || voto > migliore.voto + 1e-9) migliore = { voto, ...t }; };
  for (let t = 0; t < 12; t++) {
    let v = 0;
    for (const [g, p] of GRADI) v += p * durate[mod12(g + t) + (g >= 12 ? 12 : 0)];
    const vi = mod12(t + 9);
    prova(v + 0.4 * durate[t] + 0.3 * durate[mod12(t + 7)], { tonica: t, minore: false, relativa: t });
    prova(v + 0.4 * durate[vi + 12] + 0.6 * durate[mod12(t + 4)] + 0.2 * durate[mod12(t + 4) + 12], { tonica: vi, minore: true, relativa: t });
  }
  return { tonica: migliore.tonica, minore: migliore.minore, relativa: migliore.relativa };
}

// --- Trasporto

export const TRASPO_MAX = 6;

export const trasporta = (a, semitoni) => (a === NESSUNO || a === null || a === undefined ? a : mod12(radice(a) + semitoni) + (minore(a) ? 12 : 0));
export const trasportaTonalita = (t, semitoni) => t && { ...t, tonica: mod12(t.tonica + semitoni), relativa: mod12(t.relativa + semitoni) };

const NERI = new Set([1, 3, 6, 8, 10]);

// Quanto è scomodo un accordo: 0 = facilissimo.
export function difficolta(strumento, a) {
  if (strumento === "piano") return noteAccordo(a).filter((n) => NERI.has(n)).length;
  if (strumento === "basso") return (NERI.has(radice(a)) ? 2 : 0) + basso(a)[0].tasto * 0.2;
  // ukulele: dita da mettere, tasti lontani, e il barré (Sib, Si…) pesa molto
  const t = ukulele(a), premuti = t.filter(Boolean), min = Math.min(...t);
  return premuti.length + 0.7 * Math.max(0, Math.max(...t) - 2) + (min > 0 ? 2 : 0);
}

// Trasporto con gli accordi più comodi. Parte dagli accordi sentiti, non da quelli già
// trasportati; a parità vince lo spostamento più piccolo, poi quello verso il basso
// (con l'ukulele si recupera con il capotasto).
export function trasportoFacile(accordi, strumento) {
  let migliore = null;
  for (let s = -TRASPO_MAX; s < TRASPO_MAX; s++) {
    const d = accordi.map((a) => difficolta(strumento, trasporta(a, s)));
    const voto = d.reduce((x, y) => x + y, 0) / d.length + 0.5 * Math.max(...d) + 0.03 * Math.abs(s) + (s > 0 ? 0.01 : 0);
    if (!migliore || voto < migliore.voto - 1e-9) migliore = { voto, s };
  }
  return migliore ? migliore.s : 0;
}

// --- Come si suonano

const CORDE_UKULELE = [7, 0, 4, 9]; // G C E A
// stesse forme di pc/leggio/ukulele.py
const FORME = {
  0: [0, 0, 0, 3], 2: [2, 2, 2, 0], 4: [4, 4, 4, 2], 5: [2, 0, 1, 0], 7: [0, 2, 3, 2], 9: [2, 1, 0, 0], 10: [3, 2, 1, 1],
  14: [2, 2, 1, 0], 16: [0, 4, 3, 2], 21: [2, 0, 0, 0], 23: [4, 2, 2, 2],
};

export function ukulele(a) {
  if (FORME[a]) return FORME[a].slice();
  const note = noteAccordo(a);
  let migliore = null;
  for (let n = 0; n < 6 ** 4; n++) {
    const t = [Math.floor(n / 216), Math.floor(n / 36) % 6, Math.floor(n / 6) % 6, n % 6];
    const classi = t.map((x, i) => (CORDE_UKULELE[i] + x) % 12);
    if (!classi.every((c) => note.includes(c)) || !classi.includes(note[0]) || !classi.includes(note[1])) continue;
    const premuti = t.filter(Boolean), max = Math.max(...t);
    const voto = [note.filter((x) => !classi.includes(x)).length, premuti.length ? max - Math.min(...premuti) : 0, max, t.reduce((s, x) => s + x, 0)];
    if (!migliore || confronta(voto, migliore.voto) < 0) migliore = { voto, t };
  }
  return migliore.t;
}
function confronta(a, b) { for (let i = 0; i < a.length; i++) if (a[i] !== b[i]) return a[i] - b[i]; return 0; }

const CORDE_BASSO = [4, 9, 2, 7]; // E A D G, dalla più grave
// Posizioni sul basso entro il 5° tasto: fondamentale (la più grave) e la quinta e la
// terza più vicine sopra di lei. [{corda, tasto, grado}], grado "1" | "3" | "5".
export function basso(a) {
  const [f, t, q] = noteAccordo(a);
  const tasto = (corda, pc) => mod12(pc - CORDE_BASSO[corda]);
  const corda = tasto(0, f) <= tasto(1, f) || tasto(1, f) > 4 ? 0 : 1;
  const base = tasto(corda, f);
  const altezza = (c, x) => CORDE_BASSO[c] + (c >= 2 ? 12 : 0) + x;
  const out = [{ corda, tasto: base, grado: "1" }];
  for (const [pc, grado] of [[t, "3"], [q, "5"]]) {
    let scelta = null;
    for (let c = corda; c < 4; c++) {
      const x = tasto(c, pc);
      if (altezza(c, x) <= altezza(corda, base) || Math.abs(x - base) > 4) continue;
      const v = Math.abs(x - base) + 0.1 * c;
      if (!scelta || v < scelta.v) scelta = { v, corda: c, tasto: x, grado };
    }
    if (scelta) out.push({ corda: scelta.corda, tasto: scelta.tasto, grado });
  }
  return out;
}
