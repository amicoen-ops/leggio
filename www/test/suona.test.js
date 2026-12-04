import test from "node:test";
import assert from "node:assert/strict";
import {
  htmlRiga, accordoCorrenteESuccessivo, testoTempo, pianoConteggio, modalitaEffettiva, strumentoSpartito,
} from "../js/suona.js";
import { rimanda } from "../js/mixer.js";
import { puntiUkulele } from "../js/ukulele-svg.js";

const p = (testo, inizio, accordo = null) => ({ testo, inizio, fine: inizio + 0.5, accordo });

test("htmlRiga: un blocco per parola con l'accordo sopra", () => {
  const riga = { inizio: 1, fine: 3, strumentale: [],
    parole: [p("Sole", 1, "C"), p("sul", 1.5), p("mare", 2, "Am")] };
  assert.deepEqual(htmlRiga(riga), {
    strumentale: false,
    blocchi: [
      { accordo: "C", testo: "Sole" },
      { accordo: "", testo: "sul" },
      { accordo: "Am", testo: "mare" },
    ],
  });
});

test("htmlRiga: nessuna N, né nelle parole né nelle righe strumentali", () => {
  const riga = { inizio: 0, fine: 1, strumentale: [], parole: [p("va", 0, "N"), p("bene", 0.5, null)] };
  const r = htmlRiga(riga);
  assert.deepEqual(r.blocchi.map((b) => b.accordo), ["", ""]);
  assert.ok(!JSON.stringify(r).includes('"N"'));
  const s = htmlRiga({ inizio: 0, fine: 4, parole: [], strumentale: ["C", "N", "G"] });
  assert.equal(s.testo, "| C | G |");
});

test("htmlRiga: la riga strumentale diventa | C | G | Am | F |", () => {
  const riga = { inizio: 4, fine: 8, parole: [], strumentale: ["C", "G", "Am", "F"] };
  assert.deepEqual(htmlRiga(riga), { strumentale: true, testo: "| C | G | Am | F |", blocchi: [] });
});

test("htmlRiga: il testo resta testo (niente HTML interpretato)", () => {
  const riga = { inizio: 0, fine: 1, strumentale: [], parole: [p("<b>forte</b>", 0, "C<i>")] };
  const r = htmlRiga(riga);
  // struttura senza DOM: la vista la mette con textContent, così <b> si vede com'è
  assert.deepEqual(r.blocchi, [{ accordo: "C<i>", testo: "<b>forte</b>" }]);
  assert.equal(typeof r.blocchi[0].testo, "string");
});

test("htmlRiga: riga senza parole e senza accordi", () => {
  assert.deepEqual(htmlRiga({ inizio: 0, fine: 1, parole: [], strumentale: [] }),
    { strumentale: false, blocchi: [] });
  assert.deepEqual(htmlRiga({ inizio: 0, fine: 1 }), { strumentale: false, blocchi: [] });
});

test("accordoCorrenteESuccessivo", () => {
  const acc = [
    { inizio: 1, fine: 2, simbolo: "C" },
    { inizio: 2, fine: 3, simbolo: "C" },
    { inizio: 3, fine: 4, simbolo: "G" },
    { inizio: 5, fine: 6, simbolo: "Am" },
  ];
  assert.deepEqual(accordoCorrenteESuccessivo([], 3), { corrente: null, successivo: null });
  assert.deepEqual(accordoCorrenteESuccessivo(acc, 0), { corrente: null, successivo: "C" });
  // il successivo è il prossimo accordo diverso
  assert.deepEqual(accordoCorrenteESuccessivo(acc, 1.5), { corrente: "C", successivo: "G" });
  assert.deepEqual(accordoCorrenteESuccessivo(acc, 3), { corrente: "G", successivo: "Am" });
  // nel buco tra due accordi: nessun corrente
  assert.deepEqual(accordoCorrenteESuccessivo(acc, 4.5), { corrente: null, successivo: "Am" });
  assert.deepEqual(accordoCorrenteESuccessivo(acc, 5.5), { corrente: "Am", successivo: null });
  assert.deepEqual(accordoCorrenteESuccessivo(acc, 9), { corrente: null, successivo: null });
});

test("testoTempo", () => {
  assert.equal(testoTempo(65.4), "1:05");
  assert.equal(testoTempo(0), "0:00");
  assert.equal(testoTempo(59.9), "0:59");
  assert.equal(testoTempo(600), "10:00");
  assert.equal(testoTempo(-3), "0:00");
  assert.equal(testoTempo(NaN), "0:00");
});

test("pianoConteggio: click e partenza in tempo del contesto", () => {
  const ritmo = { bpm: 120, metro: 4, beats: [], downbeats: [2, 4, 6] };
  const piano = pianoConteggio(ritmo, 2.5, 1, 10, 0);
  assert.equal(piano.partenza, 4);
  const circa = (a, b) => assert.ok(Math.abs(a - b) < 1e-9, `${a} != ${b}`);
  // 4 click mezzo secondo l'uno, la canzone parte mezzo secondo dopo l'ultimo
  assert.equal(piano.clic.length, 4);
  piano.clic.forEach((c, i) => circa(c.quando, 10.1 + i * 0.5));
  assert.deepEqual(piano.clic.map((c) => c.forte), [true, false, false, false]);
  circa(piano.avvio, 10.1 + 2);

  // al 50% tutto dura il doppio; la latenza del correttore sposta solo i click
  const lento = pianoConteggio(ritmo, 2.5, 0.5, 10, 0.2);
  lento.clic.forEach((c, i) => circa(c.quando, 10.1 + i * 1 + 0.2));
  circa(lento.avvio, 10.1 + 4);

  // senza bpm: nessun conteggio
  assert.equal(pianoConteggio({ bpm: 0, downbeats: [] }, 0, 1, 0, 0), null);
  assert.equal(pianoConteggio(null, 0, 1, 0, 0), null);
});

test("rimanda: una sola chiamata dopo l'ultimo cambio, subito con esegui", () => {
  let attesi = [];
  const timer = {
    setTimeout(f, ms) { attesi.push({ f, ms }); return attesi.length; },
    clearTimeout(id) { attesi[id - 1] = null; },
  };
  const chiamate = [];
  const r = rimanda((x) => chiamate.push(x), 1000, timer);
  r(1); r(2); r(3);
  assert.equal(attesi.filter(Boolean).length, 1);
  assert.equal(attesi.filter(Boolean)[0].ms, 1000);
  attesi.filter(Boolean)[0].f();
  assert.deepEqual(chiamate, [3]);
  r(4);
  r.esegui(); // alla chiusura della vista non si perde il cambio
  assert.deepEqual(chiamate, [3, 4]);
  assert.equal(attesi.filter(Boolean).length, 0);
  r.esegui(); // niente in sospeso: niente
  assert.deepEqual(chiamate, [3, 4]);
});

test("puntiUkulele: pallini, corde vuote e mute", () => {
  const g = puntiUkulele([0, 2, 3, -1]);
  assert.deepEqual(g.pallini, [{ corda: 1, tasto: 2 }, { corda: 2, tasto: 3 }]);
  assert.deepEqual(g.vuote, [0]);
  assert.deepEqual(g.mute, [3]);
  assert.equal(g.primo, 1);
  // forma alta: la griglia parte più in basso
  const alto = puntiUkulele([7, 7, 7, 5]);
  assert.equal(alto.primo, 5);
  assert.deepEqual(alto.pallini.map((x) => x.tasto), [3, 3, 3, 1]);
});

test("pianoConteggio con il loop A–B: non si esce dal loop", () => {
  const ritmo = { bpm: 120, metro: 4, beats: [], downbeats: [0, 2, 4, 6, 8, 10] };
  const circa = (a, b) => assert.ok(Math.abs(a - b) < 1e-9, `${a} != ${b}`);
  // fermo poco prima di B: il downbeat dopo (6) è oltre B, si conta verso il primo downbeat da A
  const p = pianoConteggio(ritmo, 5.5, 1, 0, 0, { a: 2.3, b: 5.8 });
  assert.equal(p.partenza, 4);
  circa(p.avvio, 0.1 + 2);
  // dentro il loop con un downbeat prima di B: come senza loop
  assert.equal(pianoConteggio(ritmo, 2.5, 1, 0, 0, { a: 2.3, b: 5.8 }).partenza, 4);
  // prima di A: si parte dal loop
  assert.equal(pianoConteggio(ritmo, 0.5, 1, 0, 0, { a: 2.3, b: 5.8 }).partenza, 4);
  // nessun downbeat dentro A–B: si conta verso A, con i click a 60/bpm prima di A
  const corto = pianoConteggio(ritmo, 3, 1, 0, 0, { a: 4.5, b: 5.5 });
  assert.equal(corto.partenza, 4.5);
  assert.equal(corto.clic.length, 4);
  circa(corto.avvio - corto.clic[3].quando, 0.5);
  // senza loop resta il comportamento di prima
  assert.equal(pianoConteggio(ritmo, 5.5, 1, 0, 0, null).partenza, 6);
});

test("modalitaEffettiva: «Entrambi» sul telefono in orizzontale diventa «Spartito»", () => {
  assert.equal(modalitaEffettiva("entrambi", 844, 390), "spartito");
  assert.equal(modalitaEffettiva("entrambi", 900, 500), "spartito"); // 500 px compresi
  assert.equal(modalitaEffettiva("entrambi", 1180, 820), "entrambi");
  assert.equal(modalitaEffettiva("entrambi", 390, 844), "entrambi");
  assert.equal(modalitaEffettiva("entrambi", 820, 1180), "entrambi");
});

test("modalitaEffettiva: Testo e Spartito restano come sono, sconosciuta = Testo", () => {
  assert.equal(modalitaEffettiva("testo", 844, 390), "testo");
  assert.equal(modalitaEffettiva("spartito", 844, 390), "spartito");
  assert.equal(modalitaEffettiva("spartito", 1180, 820), "spartito");
  assert.equal(modalitaEffettiva("boh", 1180, 820), "testo");
  assert.equal(modalitaEffettiva(null, 1180, 820), "testo");
});

test("strumentoSpartito: l'ukulele legge lo spartito Concert", () => {
  assert.equal(strumentoSpartito("ukulele"), "concert");
  assert.equal(strumentoSpartito("mib"), "mib");
  assert.equal(strumentoSpartito("sib"), "sib");
  assert.equal(strumentoSpartito("concert"), "concert");
});
