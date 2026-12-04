import test from "node:test";
import assert from "node:assert/strict";
import {
  posizioneBattuta, indiceNotaInBattuta, indiceFermata, prefissiFermate, serveRidisegno, Spartito,
} from "../js/spartito.js";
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

test("serveRidisegno: solo se la larghezza è cambiata davvero (o mai disegnato)", () => {
  assert.equal(serveRidisegno(800, 800), false);
  assert.equal(serveRidisegno(800.4, 800), false); // arrotondamenti del layout
  assert.equal(serveRidisegno(640, 800), true);
  assert.equal(serveRidisegno(800, null), true);
  assert.equal(serveRidisegno(0, 800), false);      // nascosto o fuori dalla pagina: OSMD non disegna
});

// OSMD che si carica davvero: conta i disegni
function osmdContaDisegni() {
  const stato = { disegni: 0, larghezza: 800 };
  globalThis.document = {
    createElement: () => ({
      className: "", dataset: {}, remove() {},
      get clientWidth() { return stato.larghezza; },
    }),
  };
  globalThis.opensheetmusicdisplay = {
    OpenSheetMusicDisplay: class {
      constructor(_el, opzioni) { this.opzioni = opzioni; this.EngravingRules = {}; stato.opzioni = opzioni; }
      async load() {
        this.cursor = {
          Iterator: { EndReached: true, moveToNextVisibleVoiceEntry() {} },
          resetIterator() {}, show() {}, update() {}, cursorElement: null,
        };
      }
      IsReadyToRender() { return true; }
      render() { stato.disegni++; this.opzioni.onRender(); }
      destroy() {}
    },
  };
  return stato;
}
const pausa = (ms) => new Promise((r) => setTimeout(r, ms));
const contenitoreFinto = () => ({ append() {}, scrollTo() {}, getBoundingClientRect: () => ({ top: 0 }) });

test("Spartito nascosto (Testo): zoom e parole non ridisegnano; mostrato, un solo disegno", async () => {
  const stato = osmdContaDisegni();
  try {
    const s = new Spartito(contenitoreFinto());
    await s.carica("<x/>", battute);
    assert.equal(stato.disegni, 1);
    s.mostra(false);
    s.zoom(2);
    s.mostraParole(false);
    stato.larghezza = 700;
    s.suRidimensiona();
    await pausa(400);
    assert.equal(stato.disegni, 1);
    s.mostra(true);
    await pausa(20);
    assert.equal(stato.disegni, 2);
    s.mostra(true);
    await pausa(20);
    assert.equal(stato.disegni, 2); // niente da cambiare: niente disegno
    s.chiudi();
  } finally {
    delete globalThis.document;
    delete globalThis.opensheetmusicdisplay;
  }
});

test("Spartito nascosto: se torna la stessa larghezza (mixer aperto e chiuso), nessun disegno", async () => {
  const stato = osmdContaDisegni();
  try {
    const s = new Spartito(contenitoreFinto());
    await s.carica("<x/>", battute);
    s.mostra(false);
    stato.larghezza = 500;
    s.suRidimensiona();
    stato.larghezza = 800;
    s.suRidimensiona();
    s.mostra(true);
    await pausa(400);
    assert.equal(stato.disegni, 1);
    s.chiudi();
  } finally {
    delete globalThis.document;
    delete globalThis.opensheetmusicdisplay;
  }
});

test("Spartito visibile: più ridimensionamenti di fila danno un solo disegno, poi il cursore torna all'orologio", async () => {
  const stato = osmdContaDisegni();
  try {
    let ora = 1.5;
    const s = new Spartito(contenitoreFinto(), { orologio: () => ora });
    await s.carica("<x/>", battute);
    const tempi = [];
    const aggiorna = s.aggiorna.bind(s);
    s.aggiorna = (t) => { tempi.push(t); aggiorna(t); };
    stato.larghezza = 600;
    s.suRidimensiona();
    stato.larghezza = 650;
    s.suRidimensiona();
    s.suRidimensiona();
    assert.equal(stato.disegni, 1); // non subito
    ora = 4.2;
    await pausa(400);
    assert.equal(stato.disegni, 2);
    assert.deepEqual(tempi, [4.2]); // subito dopo il disegno, al tempo del lettore
    s.chiudi();
    stato.larghezza = 300;
    s.suRidimensiona();
    await pausa(400);
    assert.equal(stato.disegni, 2); // chiuso: niente
  } finally {
    delete globalThis.document;
    delete globalThis.opensheetmusicdisplay;
  }
});

test("Spartito: mentre arriva un altro strumento il foglio vecchio non si ridisegna", async () => {
  const stato = osmdContaDisegni();
  try {
    const s = new Spartito(contenitoreFinto());
    await s.carica("<x/>", battute);
    s.attendiCarica();
    s.mostraParole(false);
    s.zoom(2);
    stato.larghezza = 600;
    s.suRidimensiona();
    s.mostra(true);
    await pausa(400);
    assert.equal(stato.disegni, 1);
    await s.carica("<y/>", battute); // il nuovo si disegna, una volta
    assert.equal(stato.disegni, 2);
    assert.equal(stato.opzioni.drawLyrics, false);
    s.svuota();
    assert.equal(s.pronto, false);
    s.chiudi();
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
  const c = finto([{ stato: 200, corpo: { battute: [] } }]);
  assert.deepEqual(await api.battute("x"), { battute: [] });
  assert.equal(c[0].url, "/api/canzoni/x/spartito/battute");
});
