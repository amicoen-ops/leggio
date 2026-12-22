// Che cosa suona la band, un battito alla volta. Puro: niente audio, si prova con node.
import { minore, radice } from "./armonia.js";

// Uno stile è una battuta: `misura` battiti da `passi` parti ciascuno.
// Batteria: x forte, o medio, - piano. Basso: 1 3 5 6 8 = gradi dell'accordo, a = nota di
// passaggio verso l'accordo dopo. Chitarra: D plettrata in giù, U in su.
// A è la strofa (giri 1, 3…), B il ritornello (giri 2, 4…): B dice solo cosa cambia.
export const STILI = {
  pop: { nome: "Pop", misura: 4, passi: 4,
    A: { cassa: "x.....o.x.......", rullante: "....x.......x...", chiuso: "x.o.x.o.x.o.x.o." },
    B: { cassa: "x.....o.x.o.....", chiuso: "", ride: "x.o.x.o.x.o.x.o.", tamburello: "....o.......o..." },
    basso: "1.....1.1.....a.", chitarra: "D...D.U...U.D.U." },
  rock: { nome: "Rock", misura: 4, passi: 4,
    A: { cassa: "x.......x.x.....", rullante: "....x.......x...", chiuso: "x.x.x.x.x.x.x.x." },
    B: { cassa: "x..x....x.x.....", chiuso: "", aperto: "x...x...x...x..." },
    basso: "1.1.1.1.1.1.1.a.", chitarra: "D...D...D.D.D.U." },
  ballata: { nome: "Ballata", misura: 4, passi: 4,
    A: { cassa: "o.........o.....", bordo: "....o.......o...", chiuso: "o.-.o.-.o.-.o.-." },
    B: { cassa: "x.........x.....", bordo: "", rullante: "....o.......o...", chiuso: "", ride: "o.-.o.-.o.-.o.-." },
    basso: "1.........1...a.", chitarra: "D.......D...U..." },
  acustico: { nome: "Acustico", misura: 4, passi: 4,
    A: { cassa: "o.......o.......", shaker: "o-o-x-o-o-o-x-o-" },
    B: { cassa: "o...o...o...o...", tamburello: "....x.......x..." },
    basso: "1.......1.....5.", chitarra: "D...D.U...U.D.U." },
  funk: { nome: "Funk", misura: 4, passi: 4, corta: true,
    A: { cassa: "x.....x...x..o..", rullante: "....x.......x...", leggero: ".......-.-.....-", chiuso: "xoxoxoxoxoxoxoxo" },
    B: { cassa: "x..x..x...x..x..", chiuso: "x.x.x.x.x.x.x...", aperto: "..............x." },
    basso: "1..1..8...1.5.8.", chitarra: "..D..UD...D.U..." },
  disco: { nome: "Disco", misura: 4, passi: 4, corta: true,
    A: { cassa: "x...x...x...x...", rullante: "....x.......x...", chiuso: "x...x...x...x...", aperto: "..o...o...o...o." },
    B: { tamburello: "o.o.x.o.o.o.x.o." },
    basso: "1.8.1.8.1.8.1.8.", chitarra: "..D.U.D...D.U.D." },
  reggae: { nome: "Reggae", misura: 4, passi: 4, corta: true,
    A: { cassa: "........x.......", bordo: "........x.......", chiuso: "x.o.x.o.x.o.x.oo" },
    B: { cassa: "x.......x.......", rullante: "........x......." },
    basso: "1.....1.3...5...", chitarra: "....D.......D..." },
  bossa: { nome: "Bossa nova", misura: 4, passi: 4,
    A: { cassa: "o.....-.o.....-.", bordo: "o.....o.....o...", shaker: "o-o-o-o-o-o-o-o-" },
    B: { bordo: "o.....o...o...o.", conga: "......o.......oo", congamuta: "o...o...o...o..." },
    basso: "1.....5.5.....1.", chitarra: "D.....D...D..D.." },
  country: { nome: "Country", misura: 4, passi: 4,
    A: { cassa: "x.......x.......", leggero: "--o---o---o---oo" },
    B: { cassa: "x...x...x...x...", leggero: "o-x-o-x-o-x-o-xo" },
    basso: "1.......5.......", chitarra: "....D.U.....D.U." },
  blues: { nome: "Blues shuffle", misura: 4, passi: 3,
    A: { cassa: "x.....x.....", rullante: "...x.....x..", chiuso: "x.ox.ox.ox.o" },
    B: { cassa: "x.....x..o..", chiuso: "", ride: "x.ox.ox.ox.o" },
    basso: "1..3..5..6..", chitarra: "D.UD.UD.UD.U" },
  swing: { nome: "Swing", misura: 4, passi: 3, corta: true,
    A: { cassa: "-..-..-..-..", ride: "x..x.ox..x.o", pedale: "...o.....o.." },
    B: { leggero: ".....-.....-", bordo: ".........o.." },
    basso: "1..3..5..a..", chitarra: "D..D..D..D.." },
  valzer: { nome: "Valzer 3/4", misura: 3, passi: 2,
    A: { cassa: "x.....", bordo: "..o.o.", chiuso: "o.o.o." },
    B: { bordo: "", rullante: "..o.o.", chiuso: "", ride: "o.o.o." },
    basso: "1.....", chitarra: "..D.D." },
};
export const STILE_BASE = "pop";

const FORZE = { x: 1, o: 0.65, "-": 0.35 };
// ultimi due battiti prima di un cambio
const RULLATE = {
  4: { rullante: "x.xx....", tomalto: "....xx..", tombasso: "......xx", cassa: "x...x..." },
  3: { rullante: "x.x...", tomalto: "...x.x", tombasso: ".....x", cassa: "x..x.." },
  2: { rullante: "xx..", tomalto: "..x.", tombasso: "...x", cassa: "x.x." },
};

const gradi = (a) => ({ 1: 0, 3: minore(a) ? 3 : 4, 5: 7, 6: 9, 8: 12 });
export const notaBasso = (a) => 28 + ((radice(a) + 8) % 12); // dal Mi grave (28) al Mi♭ (39)

// Accordo da chitarra col barré, dal grave all'acuto: forma di Mi o di La.
export function plettrata(a) {
  const terza = minore(a) ? 15 : 16, r = 40 + ((radice(a) + 8) % 12);
  return (r < 45 ? [0, 7, 12, terza, 19, 24] : [0, 7, 12, terza, 19]).map((d) => r + d);
}

// Passi vuoti fino al prossimo colpo, senza uscire dall'accordo.
function lunghezza(riga, k, massimo) {
  let n = 1;
  while (n < massimo && (riga[(k + n) % riga.length] ?? ".") === ".") n++;
  return n;
}

// Gli eventi del battito `p` (vedi Percorso). `quando` e `durata` sono in battiti.
export function eventi(idStile, p) {
  const st = STILI[idStile] || STILI[STILE_BASE], { misura, passi } = st, out = [];
  const inBattuta = p.nel % misura, base = inBattuta * passi, restano = (p.battiti - p.battito) * passi;
  const quadro = p.giro % 2 ? { ...st.A, ...st.B } : st.A;
  // la rullata: gli ultimi due battiti del giro
  const alla = p.totale - p.nel, rulla = p.riempi && alla <= 2 && p.totale >= 4;
  const righe = rulla ? RULLATE[passi] : quadro, da = rulla ? (2 - alla) * passi : base;
  for (const [suono, riga] of Object.entries(righe)) {
    for (let i = 0; i < passi; i++) {
      const f = FORZE[riga[da + i]];
      if (f) out.push({ parte: "batteria", suono, quando: i / passi, forza: f });
    }
  }
  if (p.crash) out.push({ parte: "batteria", suono: "crash", quando: 0, forza: 0.8 });

  const g = gradi(p.accordo), r = notaBasso(p.accordo);
  for (let i = 0; i < passi; i++) {
    const inizio = p.battito === 0 && i === 0, k = base + i, manca = restano - i;
    // all'inizio di un accordo la fondamentale c'è sempre, anche a metà battuta
    let s = st.basso[k];
    if (inizio) s = "1";
    if (s !== ".") {
      let midi = r + (g[s] ?? 0);
      if (s === "a") midi = manca <= passi ? notaBasso(p.dopo) + (notaBasso(p.dopo) > r ? -1 : 1) : r + 7;
      out.push({ parte: "basso", midi, quando: i / passi, durata: lunghezza(st.basso, k, manca) / passi * 0.95, forza: inizio ? 1 : 0.85 });
    }
    let c = st.chitarra[k];
    // se l'accordo cambia dove lo stile tace, si plettra solo se poi tacerebbe fino alla fine
    if (inizio && c === "." && lunghezza(st.chitarra, k, restano) >= restano) c = "D";
    if (c !== ".") {
      const note = plettrata(p.accordo);
      out.push({ parte: "chitarra", note: c === "U" ? note.slice(-4).reverse() : note, quando: i / passi,
        durata: st.corta ? Math.min(0.4, 1 / passi * 1.2) : lunghezza(st.chitarra, k, manca) / passi, forza: c === "U" ? 0.6 : inBattuta % 2 ? 1 : 0.85 });
    }
  }
  return out;
}
