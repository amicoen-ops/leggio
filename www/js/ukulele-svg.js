// Diagrammi d'accordo per ukulele in SVG (corde G C E A da sinistra a destra).

const NS = "http://www.w3.org/2000/svg";
const TASTI_VISTI = 5;

// Geometria pura: tasti [g, c, e, a] (0 vuota, -1 muta) -> pallini, vuote, mute.
// `primo` è il tasto in cima alla griglia (1 = capotasto); i tasti dei pallini
// sono contati dalla cima della griglia (1..5).
export function puntiUkulele(tasti) {
  const premuti = tasti.filter((t) => t > 0);
  const max = premuti.length ? Math.max(...premuti) : 0;
  const primo = max > TASTI_VISTI ? Math.min(...premuti) : 1;
  const pallini = [], vuote = [], mute = [];
  tasti.forEach((t, corda) => {
    if (t < 0) mute.push(corda);
    else if (t === 0) vuote.push(corda);
    else pallini.push({ corda, tasto: t - primo + 1 });
  });
  return { primo, pallini, vuote, mute };
}

function el(tag, attributi, testo) {
  const e = document.createElementNS(NS, tag);
  for (const [k, v] of Object.entries(attributi)) e.setAttribute(k, String(v));
  if (testo !== undefined) e.textContent = testo;
  return e;
}

// Riquadro con il nome dell'accordo e il diagramma (o un trattino se non c'è).
export function diagrammaUkulele(simbolo, tasti, etichetta) {
  const box = document.createElement("figure");
  box.className = "diagramma";
  if (etichetta) {
    const e = document.createElement("figcaption");
    e.className = "etichetta";
    e.textContent = etichetta;
    box.append(e);
  }
  const nome = document.createElement("div");
  nome.className = "nome-accordo";
  nome.textContent = simbolo || "—";
  box.append(nome);
  if (!simbolo || !Array.isArray(tasti)) return box;

  const X0 = 20, PASSO_X = 20, Y0 = 26, PASSO_Y = 20;
  const larg = X0 * 2 + PASSO_X * 3, alt = Y0 + PASSO_Y * TASTI_VISTI + 8;
  const svg = el("svg", { viewBox: `0 0 ${larg} ${alt}`, role: "img", "aria-label": simbolo });
  const g = puntiUkulele(tasti);
  // tasti orizzontali; il capotasto è spesso se la griglia parte dal 1° tasto
  for (let i = 0; i <= TASTI_VISTI; i++) {
    const y = Y0 + i * PASSO_Y;
    svg.append(el("line", { x1: X0, x2: X0 + 3 * PASSO_X, y1: y, y2: y, class: i === 0 && g.primo === 1 ? "capotasto" : "traversa" }));
  }
  for (let c = 0; c < 4; c++) {
    const x = X0 + c * PASSO_X;
    svg.append(el("line", { x1: x, x2: x, y1: Y0, y2: Y0 + TASTI_VISTI * PASSO_Y, class: "corda" }));
  }
  if (g.primo > 1) svg.append(el("text", { x: X0 - 6, y: Y0 + PASSO_Y * 0.7, class: "primo-tasto", "text-anchor": "end" }, `${g.primo}`));
  for (const { corda, tasto } of g.pallini) {
    svg.append(el("circle", { cx: X0 + corda * PASSO_X, cy: Y0 + (tasto - 0.5) * PASSO_Y, r: 7, class: "pallino" }));
  }
  for (const corda of g.vuote) {
    svg.append(el("circle", { cx: X0 + corda * PASSO_X, cy: Y0 - 10, r: 5, class: "vuota" }));
  }
  for (const corda of g.mute) {
    svg.append(el("text", { x: X0 + corda * PASSO_X, y: Y0 - 5, class: "muta", "text-anchor": "middle" }, "×"));
  }
  box.append(svg);
  return box;
}
