import test from "node:test";
import assert from "node:assert/strict";
import {
  RADICI, TIPI, scomponiSimbolo, etichettaRadice, componiSimbolo, testoRiga, testoOttava,
} from "../js/modifica.js";
import { modalitaEffettiva } from "../js/suona.js";
import { posizioneFumetto, passiVisibili } from "../js/guida.js";
import { accordiUsati, sottotitolo, nomeFile } from "../js/stampa.js";

test("scomponiSimbolo: lettere e Do-Re-Mi danno la stessa radice e lo stesso tipo", () => {
  assert.deepEqual(scomponiSimbolo("Am7"), { radice: "A", tipo: "m7" });
  assert.deepEqual(scomponiSimbolo("Lam7"), { radice: "A", tipo: "m7" });
  assert.deepEqual(scomponiSimbolo("Si♭"), { radice: "Bb", tipo: "" });
  assert.deepEqual(scomponiSimbolo("A#"), { radice: "Bb", tipo: "" });
  assert.deepEqual(scomponiSimbolo("Solsus4"), { radice: "G", tipo: "sus4" });
  assert.deepEqual(scomponiSimbolo("Mim"), { radice: "E", tipo: "m" });
  assert.deepEqual(scomponiSimbolo("Dbmaj7"), { radice: "C#", tipo: "maj7" });
  assert.deepEqual(scomponiSimbolo("C/E"), { radice: "C", tipo: "" });
});

test("scomponiSimbolo: tipo che la griglia non ha = null; simbolo sconosciuto = null", () => {
  assert.deepEqual(scomponiSimbolo("C9"), { radice: "C", tipo: null });
  assert.equal(scomponiSimbolo("N"), null);
  assert.equal(scomponiSimbolo(""), null);
  assert.equal(scomponiSimbolo("H7"), null);
  assert.equal(scomponiSimbolo(null), null);
});

test("griglia: 12 radici e i 9 tipi che lo spartito sa scrivere", () => {
  assert.equal(RADICI.length, 12);
  assert.deepEqual(TIPI.map(([k]) => k), ["", "m", "7", "maj7", "m7", "sus2", "sus4", "dim", "aug"]);
  for (const r of RADICI) assert.equal(scomponiSimbolo(r).radice, r);
});

test("etichette, simboli, testo della riga e ottava", () => {
  assert.equal(etichettaRadice("Bb", false), "B♭");
  assert.equal(etichettaRadice("Bb", true), "Si♭");
  assert.equal(etichettaRadice("F#", true), "Fa#");
  assert.equal(componiSimbolo("A", "m7"), "Am7");
  assert.equal(componiSimbolo("C", ""), "C");
  assert.equal(testoRiga({ parole: [{ testo: "Sole" }, { testo: "mio" }] }), "Sole mio");
  assert.equal(testoRiga(null), "");
  assert.deepEqual([-2, -1, 0, 1, 2].map(testoOttava), ["−2", "−1", "0", "+1", "+2"]);
});

test("modalitaEffettiva: in Modifica il testo si vede sempre", () => {
  assert.equal(modalitaEffettiva("spartito", 1024, 768, true), "entrambi");
  assert.equal(modalitaEffettiva("spartito", 800, 390, true), "testo");
  assert.equal(modalitaEffettiva("entrambi", 800, 390, true), "testo");
  assert.equal(modalitaEffettiva("entrambi", 800, 390, false), "spartito");
  assert.equal(modalitaEffettiva("testo", 1024, 768, true), "testo");
  assert.equal(modalitaEffettiva("spartito", 1024, 768), "spartito");
});

test("posizioneFumetto: sotto, sopra o al centro, sempre dentro lo schermo", () => {
  const W = 1000, H = 800, w = 400, h = 200;
  assert.deepEqual(posizioneFumetto({ top: 10, bottom: 60, left: 0, width: 100 }, w, h, W, H),
    { top: 72, left: 12, dove: "sotto" });
  const sopra = posizioneFumetto({ top: 700, bottom: 760, left: 900, width: 100 }, w, h, W, H);
  assert.equal(sopra.dove, "sopra");
  assert.equal(sopra.top, 700 - 12 - 200);
  assert.equal(sopra.left, W - w - 12);
  const alto = posizioneFumetto({ top: 100, bottom: 700, left: 0, width: 1000 }, w, h, W, H);
  assert.equal(alto.dove, "centro");
  assert.deepEqual(posizioneFumetto(null, w, h, W, H), { top: 300, left: 300, dove: "centro" });
});

test("passiVisibili: salta gli elementi che mancano o sono nascosti", () => {
  const visibile = { isConnected: true, closest: () => null };
  const nascosto = { isConnected: true, closest: () => ({}) };
  const staccato = { isConnected: false, closest: () => null };
  const passi = [{ titolo: "a" }, { elemento: visibile }, { elemento: nascosto }, { elemento: staccato }, { elemento: null }];
  assert.equal(passiVisibili(passi).length, 3);
});

test("stampa: accordi usati in ordine, senza ripetizioni e senza N", () => {
  const vista = {
    righe: [
      { parole: [{ testo: "a", accordo: "C" }, { testo: "b", accordo: null }, { testo: "c", accordo: "Am" }], strumentale: [] },
      { parole: [], strumentale: ["F", "C", "N", "G"] },
      { parole: [{ testo: "d", accordo: "G" }], strumentale: [] },
    ],
  };
  assert.deepEqual(accordiUsati(vista), ["C", "Am", "F", "G"]);
  assert.deepEqual(accordiUsati(null), []);
});

test("stampa: intestazione e nome del file", () => {
  assert.equal(sottotitolo({ tonalita: "Eb" }, "mib", "spartito"), "Tonalità Eb · Mi♭");
  assert.equal(sottotitolo({ tonalita: "C" }, "ukulele", "spartito"), "Tonalità C · Concert");
  assert.equal(sottotitolo({ tonalita: "C" }, "ukulele", "canzoniere"), "Tonalità C · Ukulele");
  assert.equal(nomeFile("Ciao/Mondo?", "spartito", "sib"), "Ciao Mondo - spartito Si♭");
  assert.equal(nomeFile("", "canzoniere", "concert"), "canzone - canzoniere Concert");
});
