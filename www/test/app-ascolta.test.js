import test from "node:test";
import assert from "node:assert/strict";
import { basso, NESSUNO, nomeAccordo, noteAccordo, stimaTonalita, ukulele } from "../../app/ascolta/armonia.js";
import { CLASSI, daBTC, Giri, LineaDelTempo, posizioneNelGiro, stessoGiro, trovaGiro } from "../../app/ascolta/giro.js";
import { BANDE, normalizza, PASSO, RIGHE, Spettro } from "../../app/ascolta/spettro.js";

const C = 0, F = 5, G = 7, Am = 21, Dm = 14, Em = 16;

// Riga della rete: probabilità `p` sull'accordo, il resto sparso.
function riga(accordo, p = 0.9) {
  const r = new Float32Array(CLASSI).fill((1 - p) / (CLASSI - 1));
  r[accordo === NESSUNO ? 24 : accordo] = p;
  return r;
}
// Linea del tempo già scritta: [[accordo, secondi], …] ripetuto `volte`.
function linea(giro, volte, sbagli = 0) {
  const l = new LineaDelTempo();
  let t = 0, n = 0;
  for (let v = 0; v < volte; v++) for (const [a, s] of giro) {
    t += s;
    while (n * PASSO < t) { n++; l.righe.push(riga(sbagli && n % sbagli === 0 ? (a + 5) % 24 : a)); l.durate[a] += PASSO; }
  }
  return l;
}
const accordi = (g) => g.accordi.map((s) => s.accordo);

test("nomi: alterazioni secondo la tonalità, Do-Re-Mi, nessun accordo", () => {
  const mi = { tonica: 4, minore: false, relativa: 4 }, mibm = { tonica: 3, minore: true, relativa: 6 };
  assert.equal(nomeAccordo(8 + 12, mi), "G♯m");
  assert.equal(nomeAccordo(3 + 12, mibm), "E♭m");
  assert.equal(nomeAccordo(10, null), "B♭");
  assert.equal(nomeAccordo(Am, null, true), "Lam");
  assert.equal(nomeAccordo(NESSUNO, null), "—");
});

test("tonalità dagli accordi sentiti", () => {
  const d = new Array(24).fill(0);
  d[C] = 10; d[F] = 5; d[G] = 5; d[Am] = 4;
  assert.deepEqual(stimaTonalita(d), { tonica: 0, minore: false, relativa: 0 });
  const pari = new Array(24).fill(0); // C G Am F alla pari: è Do, non La minore
  for (const a of [C, G, Am, F]) pari[a] = 4;
  assert.equal(stimaTonalita(pari).minore, false);
  const m = new Array(24).fill(0);
  m[Am] = 10; m[Dm] = 5; m[4] = 5;
  assert.deepEqual(stimaTonalita(m), { tonica: 9, minore: true, relativa: 0 });
  assert.equal(stimaTonalita(new Array(24).fill(0)), null);
});

test("ukulele: ogni accordo semplice ha solo note sue, con fondamentale e terza", () => {
  assert.deepEqual(ukulele(C), [0, 0, 0, 3]);
  assert.deepEqual(ukulele(Am), [2, 0, 0, 0]);
  for (let a = 0; a < 24; a++) {
    const note = noteAccordo(a), suonate = ukulele(a).map((t, i) => ([7, 0, 4, 9][i] + t) % 12);
    assert.ok(suonate.every((n) => note.includes(n)), `accordo ${a}`);
    assert.ok(suonate.includes(note[0]) && suonate.includes(note[1]), `accordo ${a}`);
  }
});

test("basso: fondamentale, terza e quinta giuste ed entro la mano", () => {
  for (let a = 0; a < 24; a++) {
    const p = basso(a), note = noteAccordo(a);
    assert.deepEqual(p.map((x) => x.grado), ["1", "3", "5"], `accordo ${a}`);
    p.forEach((x, i) => assert.equal(([4, 9, 2, 7][x.corda] + x.tasto) % 12, note[i], `accordo ${a}`));
    assert.ok(Math.max(...p.map((x) => x.tasto)) - Math.min(...p.map((x) => x.tasto)) <= 4);
  }
});

test("classi della rete: Do, Dom, Do♯… nessuno", () => {
  assert.deepEqual([0, 1, 2, 19, 24].map(daBTC), [0, 12, 1, 21, 24]);
});

test("giro: trovato dopo due ripetizioni, dalla tonica, con le durate", () => {
  const giro = [[F, 2], [G, 2], [C, 4], [Am, 2]];
  assert.equal(trovaGiro(linea(giro, 1)), null);
  const g = trovaGiro(linea(giro, 3));
  assert.deepEqual(accordi(g), [C, Am, F, G]);
  [4, 2, 2, 2].forEach((d, i) => assert.ok(Math.abs(g.accordi[i].durata - d) < 0.25, `${g.accordi[i].durata}`));
  assert.ok(Math.abs(g.periodo - 10) < 0.15);
});

test("giro: regge righe sbagliate; un accordo fermo non è un giro", () => {
  assert.deepEqual(accordi(trovaGiro(linea([[C, 2], [G, 2], [Am, 2], [F, 2]], 4, 5))), [C, G, Am, F]);
  assert.equal(trovaGiro(linea([[C, 40]], 1)), null);
});

test("giri: strofa e ritornello restano, lo stesso giro ruotato non si ripete", () => {
  const g = (a) => ({ accordi: a.map((accordo) => ({ accordo, durata: 2 })), periodo: a.length * 2, inizio: 0 });
  assert.ok(stessoGiro(g([C, G, Am, F]), g([Am, F, C, G])));
  assert.ok(!stessoGiro(g([C, G, Am, F]), g([C, Am, G, F])));
  const giri = new Giri();
  giri.aggiungi(g([C, G, Am, F]));
  assert.equal(giri.giro, null, "serve una conferma");
  giri.aggiungi(g([C, G, Am, F]));
  giri.aggiungi(g([Dm, G])); giri.aggiungi(g([Dm, G]));
  giri.aggiungi(null);
  assert.deepEqual(giri.lista.map(accordi), [[C, G, Am, F], [Dm, G]]);
  assert.deepEqual(accordi(giri.giro), [Dm, G], "resta anche se per un po' non si trova");
  // un accordo scambiato con uno quasi uguale (Em al posto di G) non è un giro nuovo
  giri.aggiungi(g([C, Em, Am, F]));
  assert.equal(giri.lista.length, 2);
  assert.deepEqual(accordi(giri.giro), [C, G, Am, F]);
});

test("posizione nel giro: fra accordi uguali decide il tempo, se no l'orecchio", () => {
  const g = { accordi: [C, G, C, F].map((accordo) => ({ accordo, durata: 2 })), periodo: 8, inizio: 1 };
  assert.equal(posizioneNelGiro(g, 1.5 + 0.45, C), 0);
  assert.equal(posizioneNelGiro(g, 5.5 + 0.45, C), 2);
  assert.equal(posizioneNelGiro(g, 1.5, F), 3);
  assert.equal(posizioneNelGiro(g, 1.5, Am), -1);
  assert.equal(posizioneNelGiro(g, 1.5, NESSUNO), -1);
});

test("linea del tempo: accordo di adesso, silenzio, memoria limitata", () => {
  const l = new LineaDelTempo(), prob = new Float32Array(RIGHE * CLASSI);
  for (let i = 0; i < RIGHE; i++) prob[i * CLASSI + 14] = 1; // 14 nella rete = Sol
  l.aggiungi(prob, 10, 11, false);
  assert.equal(l.ora, G);
  for (let u = 15; u < 1500; u += 5) l.aggiungi(prob, u, RIGHE, false);
  assert.ok(l.righe.length * PASSO <= 90.1);
  assert.equal(l.accordi().length, 1);
  l.aggiungi(prob, 1505, RIGHE, true);
  assert.equal(l.ora, NESSUNO);
});

test("spettro: una nota accende la sua banda, a ogni frequenza del microfono", () => {
  for (const sr of [44100, 48000, 16000]) {
    const s = new Spettro(sr), x = Float32Array.from({ length: sr * 3 }, (_, i) => 0.01 * Math.sin((2 * Math.PI * 440 * i) / sr));
    for (let i = 0; i < x.length; i += 2048) s.aggiungi(x.subarray(i, i + 2048));
    assert.ok(Math.abs(s.secondi - 3) < 0.01);
    const f = s.finestra(), r = f.dati.subarray((RIGHE - 15) * BANDE, (RIGHE - 14) * BANDE);
    assert.equal(r.indexOf(Math.max(...r)), 90, `${sr}`); // La4: 45 semitoni sopra Do1
  }
});

test("spettro: il livello del microfono non cambia l'ingresso della rete; dopo una pausa riparte", () => {
  const r = Array.from({ length: 20 }, (_, i) => Float32Array.from({ length: BANDE }, (_, b) => Math.sin(i + b)));
  const piano = r.map((v) => v.map((x) => x - 4)), a = normalizza(r), b = normalizza(piano);
  assert.ok(a.every((v, i) => Math.abs(v - b[i]) < 1e-4));
  const s = new Spettro(48000);
  assert.equal(s.finestra(), null);
  for (let i = 0; i < 48 * 30; i++) s.aggiungi(new Float32Array(1000));
  assert.ok(s.finestra().piene < RIGHE); // 30 s senza analisi: si riparte dal presente
});
