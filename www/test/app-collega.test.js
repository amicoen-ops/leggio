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

import { leggiFile, ERRORE_LETTURA } from "../js/api.js";

test("leggiFile: copia il file in memoria, o errore chiaro se non si legge", async () => {
  const b = await leggiFile(new Blob(["ciao"], { type: "audio/mpeg" }));
  assert.equal(b.size, 4);
  assert.equal(b.type, "audio/mpeg");
  const rotto = { size: 10, type: "", arrayBuffer: () => Promise.reject(new Error("NotReadableError")) };
  await assert.rejects(leggiFile(rotto), { message: ERRORE_LETTURA });
});
