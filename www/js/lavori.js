// Decisioni del polling dei lavori (pure, testabili).
const ATTIVI = ["in_coda", "in_corso"];

// `viste`: id dei lavori pronti già visti. Ritorna lo stato nuovo e cosa fare.
export function passoPolling(viste, lista) {
  const attivi = lista.filter((l) => ATTIVI.includes(l.stato)).map((l) => l.id);
  const pronti = lista.filter((l) => l.stato === "pronta").map((l) => l.id);
  const nuovi = pronti.filter((id) => !viste.has(id));
  return {
    viste: new Set([...viste, ...pronti]),
    aggiornaCanzoni: nuovi.length > 0,
    continua: attivi.length > 0,
    attivi: new Set(attivi),
  };
}

// Dopo un errore di rete si continua se prima c'erano lavori attivi.
export function continuaDopoErrore(attiviPrima) {
  return attiviPrima.size > 0;
}
