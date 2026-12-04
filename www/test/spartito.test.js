import test from "node:test";
import assert from "node:assert/strict";
import { posizioneBattuta, indiceNotaInBattuta, indiceFermata, prefissiFermate, Spartito } from "../js/spartito.js";
import * as api from "../js/api.js";

// 4/4 a 120 BPM (2 s a battuta) con un levare di un quarto (0.5 s) prima di 1.0 s
const battute = [
  { numero: 0, inizio: 0.5, fine: 1.0, quarti: 1 },
  { numero: 1, inizio: 1.0, fine: 3.0, quarti: 4 },
  { numero: 2, inizio: 3.0, fine: 5.0, quarti: 4 },
];

test("posizioneBattuta: lista vuota", () => {
  assert.equal(posizioneBattuta([], 3), null);
  assert.equal(posizioneBattuta(null, 3), null);
});

test("posizioneBattuta: prima dell'inizio", () => {
  assert.deepEqual(posizioneBattuta(battute, 0), { indice: 0, frazione: 0 });
  assert.deepEqual(posizioneBattuta(battute, -2), { indice: 0, frazione: 0 });
});

test("posizioneBattuta: sul confine fra due misure vale la seconda", () => {
  assert.deepEqual(posizioneBattuta(battute, 3.0), { indice: 2, frazione: 0 });
  assert.deepEqual(posizioneBattuta(battute, 1.0), { indice: 1, frazione: 0 });
});

test("posizioneBattuta: dentro una misura", () => {
  assert.deepEqual(posizioneBattuta(battute, 2.0), { indice: 1, frazione: 0.5 });
});

test("posizioneBattuta: levare (misura 0) è la prima misura, non la battuta 1", () => {
  assert.deepEqual(posizioneBattuta(battute, 0.75), { indice: 0, frazione: 0.5 });
  assert.equal(posizioneBattuta(battute, 0.5).indice, 0);
});

test("posizioneBattuta: dopo la fine, ultima misura con frazione 1", () => {
  assert.deepEqual(posizioneBattuta(battute, 5.0), { indice: 2, frazione: 1 });
  assert.deepEqual(posizioneBattuta(battute, 99), { indice: 2, frazione: 1 });
});

test("posizioneBattuta: ricerca binaria su tante misure", () => {
  const molte = Array.from({ length: 500 }, (_, i) => ({ numero: i + 1, inizio: i * 2, fine: i * 2 + 2, quarti: 4 }));
  assert.deepEqual(posizioneBattuta(molte, 777.5), { indice: 388, frazione: 0.75 });
});

test("indiceNotaInBattuta: ultima nota che è già cominciata", () => {
  assert.equal(indiceNotaInBattuta([0, 1, 2, 3], 0.6, 4), 2);
  assert.equal(indiceNotaInBattuta([0, 1, 2, 3], 0, 4), 0);
  assert.equal(indiceNotaInBattuta([0, 1, 2, 3], 1, 4), 3);
  assert.equal(indiceNotaInBattuta([0, 1.5, 3], 0.375, 4), 1); // esattamente sulla nota
});

test("indiceNotaInBattuta: lista vuota o prima nota non sull'inizio", () => {
  assert.equal(indiceNotaInBattuta([], 0.5, 4), 0);
  assert.equal(indiceNotaInBattuta([0.5, 2], 0, 4), 0);
});

test("indiceFermata: dal tempo alla fermata del cursore, levare compreso", () => {
  // fermate del cursore: levare con una nota, misura 1 con quattro, misura 2 con una pausa intera
  const fermate = [[0], [0, 1, 2, 3], [0]];
  assert.equal(indiceFermata(fermate, battute, 0), 0);    // prima dell'inizio
  assert.equal(indiceFermata(fermate, battute, 0.9), 0);  // nel levare
  assert.equal(indiceFermata(fermate, battute, 1.0), 1);  // primo tempo forte
  assert.equal(indiceFermata(fermate, battute, 2.2), 3);  // terzo quarto della misura 1
  assert.equal(indiceFermata(fermate, battute, 4.9), 5);  // misura 2
  assert.equal(indiceFermata(fermate, battute, 60), 5);   // dopo la fine
  assert.equal(indiceFermata(fermate, [], 1), null);
});

test("indiceFermata: misura senza fermate resta sull'ultima fermata prima", () => {
  const fermate = [[0], [], [0]];
  assert.equal(indiceFermata(fermate, battute, 2.0), 0);
});

test("prefissiFermate: fermate prima di ogni misura, calcolate una volta", () => {
  assert.deepEqual(prefissiFermate([[0], [0, 1, 2, 3], [0]]), [0, 1, 5]);
  assert.deepEqual(prefissiFermate([[0], [], [0]]), [0, 1, 1]);
  assert.deepEqual(prefissiFermate([]), []);
});

test("indiceFermata: con i prefissi già calcolati dà gli stessi risultati", () => {
  const fermate = [[0], [0, 1, 2, 3], [0]];
  const prime = prefissiFermate(fermate);
  for (const t of [0, 0.9, 1.0, 2.2, 4.9, 60]) {
    assert.equal(indiceFermata(fermate, battute, t, prime), indiceFermata(fermate, battute, t));
  }
  assert.equal(indiceFermata([[0], [], [0]], battute, 2.0, prefissiFermate([[0], [], [0]])), 0);
});

// OSMD e DOM finti: basta quello che usa Spartito.carica
function osmdFinto(caricamento) {
  const stato = { distrutti: 0, opzioni: null };
  globalThis.document = { createElement: () => ({ className: "", remove() {} }) };
  globalThis.opensheetmusicdisplay = {
    OpenSheetMusicDisplay: class {
      constructor(_el, opzioni) { stato.opzioni = opzioni; this.EngravingRules = {}; }
      load() { return caricamento(); }
      destroy() { stato.distrutti++; }
    },
  };
  return stato;
}

test("Spartito.carica: se OSMD non riesce a leggere il MusicXML, l'istanza a metà si distrugge", async () => {
  const stato = osmdFinto(async () => { throw new Error("MusicXML illeggibile"); });
  try {
    const s = new Spartito({ append() {} });
    await assert.rejects(s.carica("<rotto/>", battute), { message: "MusicXML illeggibile" });
    assert.equal(stato.distrutti, 1);
    assert.equal(s.osmd, null);
    assert.equal(s.pronto, false);
    s.chiudi();
    assert.equal(stato.distrutti, 1); // niente doppia distruzione
  } finally {
    delete globalThis.document;
    delete globalThis.opensheetmusicdisplay;
  }
});

test("Spartito: le parole sotto le note si scelgono prima di caricare (drawLyrics)", async () => {
  const stato = osmdFinto(async () => { throw new Error("basta così"); });
  try {
    const s = new Spartito({ append() {} });
    s.mostraParole(false);
    await assert.rejects(s.carica("<x/>", battute));
    assert.equal(stato.opzioni.drawLyrics, false);
    s.mostraParole(true);
    await assert.rejects(s.carica("<x/>", battute));
    assert.equal(stato.opzioni.drawLyrics, true);
  } finally {
    delete globalThis.document;
    delete globalThis.opensheetmusicdisplay;
  }
});

function finto(risposte) {
  const chiamate = [];
  globalThis.fetch = async (url, opz = {}) => {
    chiamate.push({ url, ...opz });
    const r = risposte.shift();
    return {
      ok: r.stato < 400, status: r.stato,
      json: async () => (typeof r.corpo === "string" ? JSON.parse(r.corpo) : r.corpo),
      text: async () => (typeof r.corpo === "string" ? r.corpo : JSON.stringify(r.corpo)),
    };
  };
  return chiamate;
}

test("api.spartito: testo XML con lo strumento", async () => {
  const c = finto([{ stato: 200, corpo: "<score-partwise/>" }]);
  assert.equal(await api.spartito("a b", "mib"), "<score-partwise/>");
  assert.equal(c[0].url, "/api/canzoni/a%20b/spartito?strumento=mib");
});

test("api.spartito: errore del server in italiano", async () => {
  finto([{ stato: 404, corpo: { errore: "Canzone non trovata" } }]);
  await assert.rejects(api.spartito("x", "concert"), { message: "Canzone non trovata" });
});

test("api.battute: JSON delle battute", async () => {
  const c = finto([{ stato: 200, corpo: { battute: [], metro: 4 } }]);
  assert.deepEqual(await api.battute("x"), { battute: [], metro: 4 });
  assert.equal(c[0].url, "/api/canzoni/x/spartito/battute");
});
