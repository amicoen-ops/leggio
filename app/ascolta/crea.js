// Costruisce un giro da tonalità, tempo e accordi, e sceglie lo stile adatto. La finestra
// «Crea un giro» sta in fondo; il resto è puro.
import { mod12, nomeAccordo } from "./armonia.js";
import { STILI } from "./banda.js";
import { BPM_MAX, BPM_MIN, limitaBpm } from "./salvati.js";

export const tonalitaDi = (tonica, minore) => ({ tonica, minore, relativa: minore ? mod12(tonica + 3) : tonica });

// Accordi come gradi: semitoni dalla tonica, +12 se minore. [grado, battiti]
const PROPOSTE = {
  maggiore: [
    { nome: "Pop", gradi: [[0, 4], [7, 4], [21, 4], [5, 4]] },
    { nome: "Anni '60", gradi: [[0, 8], [21, 8], [5, 4], [7, 4]] },
    { nome: "Emozionante", gradi: [[21, 4], [5, 4], [0, 4], [7, 4]] },
    { nome: "Rock and roll", gradi: [[0, 4], [5, 4], [7, 4], [5, 4]] },
    { nome: "Blues 12 battute", gradi: [[0, 16], [5, 8], [0, 8], [7, 4], [5, 4], [0, 8]] },
    { nome: "Jazz", gradi: [[14, 4], [7, 4], [0, 8]] },
    { nome: "Rock", gradi: [[0, 4], [10, 4], [5, 4], [0, 4]] },
  ],
  minore: [
    { nome: "Pop", gradi: [[12, 4], [8, 4], [3, 4], [10, 4]] },
    { nome: "Andaluso", gradi: [[12, 4], [10, 4], [8, 4], [7, 4]] },
    { nome: "Classico", gradi: [[12, 8], [17, 4], [7, 4]] },
    { nome: "Rock", gradi: [[12, 4], [10, 4], [8, 4], [10, 4]] },
    { nome: "Dance", gradi: [[12, 4], [3, 4], [10, 4], [17, 4]] },
    { nome: "Blues 12 battute", gradi: [[12, 16], [17, 8], [12, 8], [7, 4], [17, 4], [12, 8]] },
  ],
};
const SCALA = { maggiore: [0, 14, 16, 5, 7, 21, 10], minore: [12, 3, 17, 19, 7, 8, 10] };

const daGrado = (g, tonica) => mod12(g % 12 + tonica) + (g >= 12 ? 12 : 0);
const modo = (t) => (t.minore ? "minore" : "maggiore");
export const proposte = (t) => PROPOSTE[modo(t)].map((p) => ({ nome: p.nome, giro: p.gradi.map(([g, battiti]) => ({ accordo: daGrado(g, t.tonica), battiti })) }));
export const accordiDi = (t) => SCALA[modo(t)].map((g) => daGrado(g, t.tonica));

// Lo stile che di solito va con quella velocità e quel giro. È un punto di partenza.
export function stileAdatto(bpm, giro, tonalita) {
  const b = giro.map((s) => s.battiti), tot = b.reduce((x, y) => x + y, 0);
  if (tot % 3 === 0 && b.every((x) => x % 3 === 0) && tot % 4) return "valzer";
  const t = tonalita?.tonica ?? -1, blues = giro.every((s) => [0, 5, 7].includes(mod12(s.accordo - t))) && tot === 48;
  if (blues) return "blues";
  if (bpm < 78) return "ballata";
  if (bpm < 116) return "pop";
  if (bpm < 134) return tonalita?.minore ? "disco" : "pop";
  return "rock";
}

// Velocità battuta col dito: gli ultimi colpi (ms). null se sono pochi.
export function battuta(colpi) {
  let k = colpi.length - 1;
  while (k > 0 && colpi[k] - colpi[k - 1] < 1600 && colpi.length - k < 9) k--;
  const n = colpi.length - 1 - k;
  return n < 3 ? null : limitaBpm(60000 * n / (colpi[colpi.length - 1] - colpi[k]));
}

// --- la finestra

const $ = (id) => document.getElementById(id);
const MASSIMO = 12;
let scelta = { tonica: 0, minore: false, bpm: 100, stile: "auto", quanto: 4, giro: [], proposta: 0 }, colpi = [], casa = null, conLoop = null;

function bottone(testo, premuto, fatto) {
  const b = document.createElement("button");
  b.type = "button"; b.textContent = testo; b.onclick = fatto;
  if (premuto !== null) b.setAttribute("aria-pressed", String(premuto));
  return b;
}
function cambia(nuovo) {
  const era = scelta;
  scelta = { ...scelta, ...nuovo };
  // cambiando tonalità il giro la segue
  if (era.tonica !== scelta.tonica || era.minore !== scelta.minore) {
    const t = tonalitaDi(scelta.tonica, scelta.minore), p = proposte(t);
    if (scelta.proposta >= 0) { scelta.proposta = Math.min(scelta.proposta, p.length - 1); scelta.giro = p[scelta.proposta].giro; }
    else if (era.minore === scelta.minore) scelta.giro = scelta.giro.map((s) => ({ ...s, accordo: mod12(s.accordo + scelta.tonica - era.tonica) + (s.accordo >= 12 ? 12 : 0) }));
    else { const a = accordiDi(tonalitaDi(era.tonica, era.minore)), b = accordiDi(t); scelta.giro = scelta.giro.map((s) => ({ ...s, accordo: a.includes(s.accordo) ? b[a.indexOf(s.accordo)] : s.accordo })); }
  }
  disegna();
}

function disegna() {
  const t = tonalitaDi(scelta.tonica, scelta.minore), nome = (a) => nomeAccordo(a, t, casa.doremi());
  $("crea-tonica").replaceChildren(...Array.from({ length: 12 }, (_, i) => new Option(nomeAccordo(i + (scelta.minore ? 12 : 0), tonalitaDi(i, scelta.minore), casa.doremi()), String(i))));
  $("crea-tonica").value = String(scelta.tonica);
  $("crea-maggiore").setAttribute("aria-pressed", String(!scelta.minore)); $("crea-minore").setAttribute("aria-pressed", String(scelta.minore));
  $("crea-bpm").textContent = `${scelta.bpm} bpm`;
  $("crea-piano").disabled = scelta.bpm <= BPM_MIN; $("crea-veloce").disabled = scelta.bpm >= BPM_MAX;
  $("crea-stile").value = scelta.stile;
  $("crea-proposte").replaceChildren(...proposte(t).map((p, i) => bottone(p.nome, scelta.proposta === i, () => cambia({ giro: p.giro, proposta: i }))));
  $("crea-giro").replaceChildren(...scelta.giro.map((s, i) => {
    const b = bottone(`${nome(s.accordo)} · ${s.battiti}`, null, () => cambia({ giro: scelta.giro.filter((_, k) => k !== i), proposta: -1 }));
    b.setAttribute("aria-label", `Togli ${nome(s.accordo)}, ${s.battiti} battiti`);
    return b;
  }));
  $("crea-accordi").replaceChildren(...accordiDi(t).map((a) => {
    const b = bottone(nome(a), null, () => cambia({ giro: [...scelta.giro, { accordo: a, battiti: scelta.quanto }], proposta: -1 }));
    b.setAttribute("aria-label", `Aggiungi ${nome(a)}`); b.disabled = scelta.giro.length >= MASSIMO;
    return b;
  }));
  for (const b of $("crea-quanto").children) b.setAttribute("aria-pressed", String(Number(b.textContent) === scelta.quanto));
  $("crea-suona").disabled = !scelta.giro.length;
  $("crea-loop").textContent = conLoop ? `Con il loop «${conLoop.nome}».` : "";
}

// casa: {doremi(), fatto({tonalita, bpm, stile, loop, giro})}
export function apriCrea(pagina, loop = null) {
  casa = pagina; conLoop = loop; colpi = [];
  if (loop) { let b = loop.bpm; while (b > 160) b /= 2; while (b < 60) b *= 2; scelta.bpm = limitaBpm(b); }
  if (!scelta.giro.length) { scelta.proposta = 0; scelta.giro = proposte(tonalitaDi(scelta.tonica, scelta.minore))[0].giro; }
  disegna();
  $("crea").showModal();
}

export function preparaCrea() {
  $("crea-stile").append(new Option("Automatico", "auto"), ...Object.entries(STILI).map(([id, s]) => new Option(s.nome, id)));
  $("crea-tonica").onchange = (e) => cambia({ tonica: Number(e.target.value) });
  $("crea-maggiore").onclick = () => cambia({ minore: false });
  $("crea-minore").onclick = () => cambia({ minore: true });
  $("crea-piano").onclick = () => cambia({ bpm: limitaBpm(scelta.bpm - 2) });
  $("crea-veloce").onclick = () => cambia({ bpm: limitaBpm(scelta.bpm + 2) });
  $("crea-batti").onclick = () => { colpi.push(performance.now()); const b = battuta(colpi); if (b) cambia({ bpm: b }); };
  $("crea-stile").onchange = (e) => cambia({ stile: e.target.value });
  $("crea-quanto").replaceChildren(...[2, 4, 8].map((n) => bottone(String(n), false, () => cambia({ quanto: n }))));
  $("crea-svuota").onclick = () => cambia({ giro: [], proposta: -1 });
  $("crea-annulla").onclick = () => $("crea").close();
  $("crea-suona").onclick = () => {
    const tonalita = tonalitaDi(scelta.tonica, scelta.minore), { bpm, giro } = scelta;
    $("crea").close();
    casa.fatto({ tonalita, bpm, giro, loop: conLoop?.id ?? null, stile: scelta.stile === "auto" ? stileAdatto(bpm, giro, tonalita) : scelta.stile });
  };
}
