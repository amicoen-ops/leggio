// Disegni SVG degli accordi: ukulele, pianoforte, basso.
import { basso, noteAccordo, ukulele } from "./armonia.js";

const NS = "http://www.w3.org/2000/svg";
function el(tag, attributi, testo) {
  const e = document.createElementNS(NS, tag);
  for (const [k, v] of Object.entries(attributi)) e.setAttribute(k, String(v));
  if (testo !== undefined) e.textContent = testo;
  return e;
}

// Manico con 4 corde verticali: punti [{corda, tasto, testo?, forte?}], tasto 0 = a vuoto.
function manico(punti, etichetta) {
  const X = 16, PX = 20, Y = 24, PY = 19, TASTI = 5;
  const svg = el("svg", { viewBox: `0 0 ${X * 2 + PX * 3} ${Y + PY * TASTI + 6}`, role: "img", "aria-label": etichetta });
  const max = Math.max(...punti.map((p) => p.tasto)), premuti = punti.filter((p) => p.tasto > 0).map((p) => p.tasto);
  const primo = max > TASTI ? Math.min(...premuti) : 1;
  for (let i = 0; i <= TASTI; i++) svg.append(el("line", { x1: X, x2: X + 3 * PX, y1: Y + i * PY, y2: Y + i * PY, class: i === 0 && primo === 1 ? "capotasto" : "traversa" }));
  for (let c = 0; c < 4; c++) svg.append(el("line", { x1: X + c * PX, x2: X + c * PX, y1: Y, y2: Y + TASTI * PY, class: "corda" }));
  if (primo > 1) svg.append(el("text", { x: X - 5, y: Y + PY * 0.75, class: "scritta", "text-anchor": "end" }, String(primo)));
  for (const p of punti) {
    const x = X + p.corda * PX, vuota = p.tasto === 0, y = vuota ? Y - 11 : Y + (p.tasto - primo + 0.5) * PY;
    svg.append(el("circle", { cx: x, cy: y, r: p.testo ? 8.5 : vuota ? 5 : 7.5, class: `${vuota ? "vuota" : "pallino"}${p.forte ? " forte" : ""}` }));
    if (p.testo) svg.append(el("text", { x, y: y + 4, class: `grado${vuota ? " su-vuota" : ""}`, "text-anchor": "middle" }, p.testo));
  }
  return svg;
}

// Un'ottava di pianoforte con le tre note accese; la fondamentale è dell'altro colore.
function tastiera(a, etichetta) {
  const L = 16, A = 74, svg = el("svg", { viewBox: `0 0 ${L * 7 + 2} ${A + 2}`, role: "img", "aria-label": etichetta });
  const note = noteAccordo(a), classe = (pc) => (pc === note[0] ? " forte" : note.includes(pc) ? " accesa" : "");
  [0, 2, 4, 5, 7, 9, 11].forEach((pc, i) => svg.append(el("rect", { x: 1 + i * L, y: 1, width: L, height: A, rx: 2, class: `bianco${classe(pc)}` })));
  for (const [pc, i] of [[1, 1], [3, 2], [6, 4], [8, 5], [10, 6]]) svg.append(el("rect", { x: 1 + i * L - 5, y: 1, width: 10, height: A * 0.6, rx: 2, class: `nero${classe(pc)}` }));
  return svg;
}

export const STRUMENTI = { ukulele: "Ukulele", piano: "Piano", basso: "Basso" };

// `nome` serve per chi usa il lettore di schermo.
export function disegno(strumento, a, nome) {
  if (strumento === "piano") return tastiera(a, `${nome} al pianoforte`);
  if (strumento === "basso") return manico(basso(a).map((p) => ({ corda: p.corda, tasto: p.tasto, testo: p.grado, forte: p.grado === "1" })), `${nome} al basso`);
  return manico(ukulele(a).map((tasto, corda) => ({ corda, tasto })), `${nome} all'ukulele`);
}
