import test from "node:test";
import assert from "node:assert/strict";
import { passoPolling, continuaDopoErrore } from "../js/lavori.js";

const L = (id, stato) => ({ id, stato });

test("continua solo con lavori attivi", () => {
  assert.equal(passoPolling(new Set(), [L("a", "in_coda")]).continua, true);
  assert.equal(passoPolling(new Set(), [L("a", "in_corso")]).continua, true);
  assert.equal(passoPolling(new Set(), [L("a", "errore")]).continua, false);
  assert.equal(passoPolling(new Set(), []).continua, false);
});

test("aggiorna le canzoni quando compare un lavoro pronto nuovo", () => {
  let r = passoPolling(new Set(), [L("a", "in_corso")]);
  assert.equal(r.aggiornaCanzoni, false);
  r = passoPolling(r.viste, [L("a", "pronta")]);
  assert.equal(r.aggiornaCanzoni, true);
  r = passoPolling(r.viste, [L("a", "pronta")]);
  assert.equal(r.aggiornaCanzoni, false);
});

test("lavoro finito prima del primo controllo: aggiorna comunque", () => {
  assert.equal(passoPolling(new Set(), [L("x", "pronta")]).aggiornaCanzoni, true);
});

test("dopo un errore di rete si continua se c'erano lavori attivi", () => {
  assert.equal(continuaDopoErrore(new Set(["a"])), true);
  assert.equal(continuaDopoErrore(new Set()), false);
});
