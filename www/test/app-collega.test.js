import test from "node:test";
import assert from "node:assert/strict";
import { normalizzaIndirizzo, indirizzoBreve } from "../../app/collega.js";

test("indirizzo del PC: porta 8000 se manca, solo http, niente percorso", () => {
  assert.equal(normalizzaIndirizzo("192.168.1.20"), "http://192.168.1.20:8000");
  assert.equal(normalizzaIndirizzo(" 192.168.1.20:8770 "), "http://192.168.1.20:8770");
  assert.equal(normalizzaIndirizzo("http://192.168.1.20:8000/#/suona/x"), "http://192.168.1.20:8000");
  assert.equal(normalizzaIndirizzo("https://pc-casa:8000"), "http://pc-casa:8000");
  assert.equal(normalizzaIndirizzo("PC-Casa"), "http://pc-casa:8000");
});

test("indirizzo non valido", () => {
  for (const s of ["", "   ", null, "192.168.1.20:99999", "http://", "a b"]) {
    assert.equal(normalizzaIndirizzo(s), null, String(s));
  }
});

test("indirizzo breve per la casella", () => {
  assert.equal(indirizzoBreve("http://192.168.1.20:8000"), "192.168.1.20:8000");
  assert.equal(indirizzoBreve(null), "");
});
