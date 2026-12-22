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

// --- giri salvati

import { inBattiti, Salvati } from "../../app/ascolta/salvati.js";
import { Percorso } from "../../app/ascolta/suonatore.js";

const sentito = (...x) => ({ accordi: x.map(([accordo, durata]) => ({ accordo, durata })), periodo: x.reduce((t, [, d]) => t + d, 0), inizio: 0 });
const memoria = () => { const m = new Map(); return { getItem: (k) => m.get(k) ?? null, setItem: (k, v) => m.set(k, String(v)) }; };
const esempio = (nome, quando = 1) => ({ nome, quando, tonalita: null, bpm: 100, giri: [[{ accordo: C, battiti: 4 }, { accordo: G, battiti: 4 }]] });

test("dai secondi ai battiti: misure imprecise, battute intere", () => {
  const a = inBattiti(sentito([C, 1.95], [G, 2.05], [Am, 1.9], [F, 2.1])); // 120 al minuto
  assert.equal(a.bpm, 120);
  assert.deepEqual(a.accordi.map((s) => s.battiti), [4, 4, 4, 4]);
  // Sim 3,8 s, Mim 1,9 s, Fa♯m 1,9 s a circa 126
  const b = inBattiti(sentito([23, 4.0], [Em, 1.7], [18, 1.9]));
  assert.deepEqual(b.accordi.map((s) => s.battiti), [8, 4, 4]);
  // nessun accordo sparisce, il totale torna
  const c = inBattiti(sentito([C, 0.5], [G, 7.5]));
  assert.ok(c.accordi.every((s) => s.battiti >= 1));
  assert.ok(Math.abs(c.accordi.reduce((t, s) => t + s.battiti, 0) * 60 / c.bpm - 8) < 0.2);
});

test("salvati: salva, sostituisce, rinomina, elimina", () => {
  const m = memoria(), s = new Salvati(m);
  assert.deepEqual(s.elenco(), []);
  s.salva(esempio("  La   mia  ", 1)); s.salva(esempio("Seconda", 2));
  assert.deepEqual(new Salvati(m).elenco().map((b) => b.nome), ["Seconda", "La mia"]);
  s.salva({ ...esempio("la MIA", 3), bpm: 80 });
  assert.equal(s.elenco().length, 2);
  assert.equal(s.trova("La mia").bpm, 80);
  assert.throws(() => s.rinomina("Seconda", "La mia"), /già/);
  s.rinomina("Seconda", "seconda!");
  assert.throws(() => s.salva(esempio("   ")), /nome/);
  s.elimina("La mia");
  assert.deepEqual(s.elenco().map((b) => b.nome), ["seconda!"]);
});

test("salvati: memoria piena dà errore, dati rovinati si saltano", () => {
  const piena = { getItem: () => null, setItem: () => { throw new Error("quota"); } };
  assert.throws(() => new Salvati(piena).salva(esempio("x")), /non ha salvato/);
  const m = memoria();
  m.setItem("leggio.ascolta.salvati", "{rotto");
  assert.deepEqual(new Salvati(m).elenco(), []);
  m.setItem("leggio.ascolta.salvati", JSON.stringify([null, { nome: "x" }, { ...esempio("y"), giri: [[{ accordo: 99, battiti: 1 }]] }, esempio("buono")]));
  assert.deepEqual(new Salvati(m).elenco().map((b) => b.nome), ["buono"]);
});

test("percorso: conta 4, poi il giro; il cambio di giro aspetta la fine", () => {
  const p = new Percorso([[{ accordo: C, battiti: 2 }, { accordo: G, battiti: 1 }], [{ accordo: F, battiti: 1 }]]);
  assert.deepEqual([1, 2, 3, 4].map(() => p.avanza().indice), [-1, -1, -1, -1]);
  assert.deepEqual([1, 2, 3, 4].map(() => p.avanza().accordo), [C, C, G, C]);
  p.scegli(1);
  assert.deepEqual([1, 2, 3, 4].map(() => p.avanza().accordo), [C, G, F, F]);
});

import { trasporta, trasportaTonalita, trasportoFacile } from "../../app/ascolta/armonia.js";

test("trasporto: su e giù, maggiori e minori, nomi nella nuova tonalità", () => {
  assert.equal(trasporta(C, -1), 11);
  assert.equal(trasporta(Am, 3), 12); // Dom
  assert.equal(trasporta(NESSUNO, 5), NESSUNO);
  const t = trasportaTonalita({ tonica: 11, minore: true, relativa: 2 }, 2); // Sim -> Do♯m
  assert.equal(nomeAccordo(trasporta(18, 2), t), "G♯m"); // Fa♯m -> Sol♯m
  assert.equal(trasportaTonalita(null, 2), null);
});

test("trasporto facile: Mi♭m La♭m Re♭ con l'ukulele diventa comodo; Do Sol Lam Fa resta", () => {
  for (const s of ["ukulele", "piano", "basso"]) {
    const prima = [15, 20, 1], k = trasportoFacile(prima, s);
    assert.ok(k !== 0 && Math.abs(k) <= 6, `${s} ${k}`);
    assert.ok(prima.map((a) => trasporta(a, k) % 12).every((p) => [0, 2, 4, 5, 7, 9, 11].includes(p)), `${s}: accordi senza alterazioni`);
  }
  assert.equal(trasportoFacile([C, G, Am, F], "ukulele"), 0);
  assert.equal(trasportoFacile([C, G, Am, F], "piano"), 0);
});

test("salvati: il trasporto si ricorda, uno fuori misura no", () => {
  const s = new Salvati(memoria());
  s.salva({ ...esempio("x"), traspo: -3 });
  assert.equal(s.trova("x").traspo, -3);
  assert.throws(() => s.salva({ ...esempio("y"), traspo: 40 }));
});

import { pallini } from "../../app/ascolta/salvati.js";

test("pallini: La 4, Fa♯m 2, Re 1, Mi 1 anche con durate imprecise", () => {
  assert.deepEqual(pallini(sentito([9, 8.6], [18, 4.0], [2, 1.9], [4, 1.75])), [4, 2, 1, 1]);
  assert.deepEqual(pallini(sentito([C, 2], [G, 2])), [1, 1]);
});

test("giri: il pezzo riconosciuto all'inizio sparisce quando arriva il giro intero, una strofa vera no", () => {
  const giri = new Giri(), due = (...a) => { const g = sentito(...a.map((x) => [x, 2])); giri.aggiungi(g); giri.aggiungi(g); };
  due(9, 2); due(9, 2, 4); due(9, 18, 2, 4);
  assert.deepEqual(giri.lista.map(accordi), [[9, 18, 2, 4]]);
  assert.equal(giri.attuale, 0);
  const altri = new Giri(), strofa = sentito([9, 2], [2, 2]);
  for (let i = 0; i < 8; i++) altri.aggiungi(strofa);
  for (let i = 0; i < 2; i++) altri.aggiungi(sentito([9, 2], [18, 2], [2, 2], [4, 2]));
  assert.equal(altri.lista.length, 2);
});

import { eventi, notaBasso, plettrata, STILI } from "../../app/ascolta/banda.js";
import { voceValida } from "../../app/ascolta/magazzino.js";

test("stili: ogni riga dura una battuta", () => {
  for (const [id, s] of Object.entries(STILI)) {
    const n = s.misura * s.passi;
    for (const [r, v] of Object.entries({ ...s.A, ...s.B, basso: s.basso, chitarra: s.chitarra })) assert.ok(v.length === n || v === "", `${id} ${r} ${v.length}`);
    for (const r of [s.basso, s.chitarra]) assert.equal(r.length, n, id);
  }
});

test("band: basso sulla fondamentale a ogni accordo, note dell'accordo, tutto dentro il battito", () => {
  for (const id of Object.keys(STILI)) {
    const p = new Percorso([[{ accordo: C, battiti: 4 }, { accordo: Am, battiti: 2 }, { accordo: G, battiti: 1 }, { accordo: F, battiti: 1 }]]);
    for (let i = 0; i < 4; i++) p.avanza();
    let chitarre = 0;
    for (let i = 0; i < 40; i++) {
      const x = p.avanza(), e = eventi(id, x);
      if (x.battito === 0) assert.equal(e.find((v) => v.parte === "basso" && v.quando === 0).midi, notaBasso(x.accordo), id);
      for (const v of e) {
        assert.ok(v.quando >= 0 && v.quando < 1 && v.forza > 0 && v.forza <= 1);
        if (v.durata) assert.ok(v.quando + v.durata <= x.battiti - x.battito + 0.45, `${id}: non esce dall'accordo`);
        if (v.parte === "chitarra") chitarre++;
      }
    }
    assert.ok(chitarre >= 10, id);
  }
  assert.deepEqual([...new Set(plettrata(Am).map((n) => n % 12))].sort((a, b) => a - b), [0, 4, 9]);
  assert.deepEqual([...new Set(plettrata(G).map((n) => n % 12))].sort((a, b) => a - b), [2, 7, 11]);
});

test("band: rullata prima del cambio di giro, piatto subito dopo, ritornello diverso", () => {
  const g = [{ accordo: C, battiti: 4 }, { accordo: G, battiti: 4 }], p = new Percorso([g, g]);
  for (let i = 0; i < 4; i++) p.avanza();
  const suoni = (x) => eventi("pop", x).filter((v) => v.parte === "batteria").map((v) => v.suono);
  const prima = Array.from({ length: 8 }, () => suoni(p.avanza()));
  assert.ok(!prima.flat().includes("tombasso") && prima.flat().includes("chiuso"));
  p.scegli(1);
  assert.ok(Array.from({ length: 8 }, () => suoni(p.avanza())).slice(6).flat().includes("tombasso"));
  const dopo = p.avanza();
  assert.equal(dopo.giro, 1);
  assert.ok(suoni(dopo).includes("crash") && suoni(dopo).includes("ride") && !suoni(dopo).includes("chiuso"));
});

test("catalogo: tutte le voci sono valide e i file sono quelli", async () => {
  const { readFileSync } = await import("node:fs"), { createHash } = await import("node:crypto");
  const qui = new URL("../../catalogo/", import.meta.url), { voci } = JSON.parse(readFileSync(new URL("elenco.json", qui)));
  assert.ok(voci.length >= 20 && new Set(voci.map((v) => v.id)).size === voci.length);
  for (const v of voci) {
    assert.ok(voceValida(v), v.id);
    const d = readFileSync(new URL(v.file, qui));
    assert.equal(d.length, v.byte); assert.equal(createHash("sha256").update(d).digest("hex"), v.sha256);
    assert.match(v.fonte, /CC0/);
  }
  assert.ok(!voceValida({ ...voci[0], file: "../x.ogg" }) && !voceValida({ ...voci[0], bpm: "100" }) && !voceValida(null));
});

import { accordiDi, battuta, proposte, stileAdatto, tonalitaDi } from "../../app/ascolta/crea.js";
import { Ritmo } from "../../app/ascolta/ritmo.js";

test("ritmo: legge la velocità dai colpi, anche con fruscio; silenzio e tappeto non ne hanno una", () => {
  for (const bpm of [72, 96, 126, 142]) {
    const r = new Ritmo(48000), uno = 48000 * 60 / bpm, x = new Float32Array(48000 * 20);
    let seme = 1;
    for (let i = 0; i < x.length; i++) {
      seme = (seme * 16807) % 2147483647;
      const n = seme / 2147483647 - 0.5, b = Math.floor(i / uno), t = (i % uno) / 48000, m = (i % (uno / 2)) / 48000;
      x[i] = 0.004 * n + 0.1 * Math.sin(2 * Math.PI * (b % 2 ? 190 : 70) * t) * Math.exp(-20 * t) + 0.03 * n * Math.exp(-60 * m);
    }
    r.aggiungi(x);
    assert.ok(Math.abs(r.velocita.bpm / bpm - 1) < 0.015, `${bpm} -> ${r.velocita.bpm}`);
  }
  const salta = new Ritmo(48000), lette = [142, 142.4, 71, 142.2];
  Object.defineProperty(salta, "velocita", { get: () => ({ bpm: lette.shift() }) });
  for (let i = 0; i < 3; i++) salta.aggiorna();
  assert.ok(Math.abs(salta.aggiorna() - 142.2) < 0.01);
  const muto = new Ritmo(48000);
  assert.equal(muto.velocita, null);
  muto.aggiungi(new Float32Array(48000 * 12));
  assert.equal(muto.velocita, null);
});

test("battiti: comanda la velocità sentita", () => {
  // 4 accordi da 4 battiti a 142: dalle sole durate sembrerebbe più lento
  const g = sentito([C, 1.7], [G, 1.65], [Am, 1.75], [F, 1.66]), a = inBattiti(g, 142);
  assert.equal(a.bpm, 142);
  assert.deepEqual(a.accordi.map((s) => s.battiti), [4, 4, 4, 4]);
  // velocità che non torna con il giro: si usano le durate
  assert.ok(inBattiti(sentito([C, 0.6], [G, 0.6]), 40).accordi.every((s) => s.battiti >= 1));
});

test("crea: giri pronti nella tonalità, accordi della scala, stile dalla velocità", () => {
  const la = tonalitaDi(9, false), lam = tonalitaDi(9, true);
  assert.deepEqual(proposte(la).find((p) => p.nome === "Anni '60").giro.map((s) => nomeAccordo(s.accordo, la)), ["A", "F♯m", "D", "E"]);
  assert.deepEqual(proposte(lam).find((p) => p.nome === "Andaluso").giro.map((s) => nomeAccordo(s.accordo, lam)), ["Am", "G", "F", "E"]);
  assert.deepEqual(accordiDi(tonalitaDi(0, false)).map((a) => nomeAccordo(a, tonalitaDi(0, false))), ["C", "Dm", "Em", "F", "G", "Am", "B♭"]);
  for (const t of [la, lam]) for (const p of proposte(t)) assert.equal(p.giro.reduce((x, s) => x + s.battiti, 0) % 4, 0, p.nome);
  const pop = proposte(la)[0].giro, blues = proposte(la).find((p) => p.nome.startsWith("Blues")).giro;
  assert.equal(stileAdatto(65, pop, la), "ballata"); assert.equal(stileAdatto(100, pop, la), "pop");
  assert.equal(stileAdatto(126, pop, lam), "disco"); assert.equal(stileAdatto(150, pop, la), "rock");
  assert.equal(stileAdatto(100, blues, la), "blues");
  assert.equal(stileAdatto(100, [{ accordo: C, battiti: 3 }, { accordo: G, battiti: 3 }], null), "valzer");
});

test("batti il tempo: media degli ultimi colpi, dopo una pausa si riparte", () => {
  assert.equal(battuta([0, 500, 1000]), null);
  assert.equal(battuta([0, 500, 1000, 1500]), 120);
  assert.equal(battuta([0, 300, 600, 900, 9000, 9600, 10200, 10800]), 100);
});

test("alterna: dopo la rullata si passa al giro seguente e poi si torna", () => {
  const g = (a) => [{ accordo: a, battiti: 8 }, { accordo: F, battiti: 8 }], p = new Percorso([g(C), g(G)]);
  p.alterna = true;
  for (let i = 0; i < 4; i++) p.avanza();
  const giri = Array.from({ length: 96 }, () => p.avanza().giro);
  assert.deepEqual([0, 31, 32, 63, 64, 95].map((i) => giri[i]), [0, 0, 1, 1, 0, 0]);
});

import { wav } from "../../app/ascolta/file-audio.js";
import { unaVolta } from "../../app/ascolta/suonatore.js";

test("file audio: intestazione WAV, campioni alternati e tagliati al massimo", () => {
  const v = new DataView(wav([Float32Array.of(0, 0.5, 2), Float32Array.of(-1, 0, -3)], 44100));
  assert.equal(v.byteLength, 44 + 12);
  assert.deepEqual([v.getUint32(4, true), v.getUint16(22, true), v.getUint32(24, true), v.getUint32(28, true), v.getUint32(40, true)], [48, 2, 44100, 176400, 12]);
  assert.deepEqual([0, 1, 2, 3, 4, 5].map((i) => v.getInt16(44 + 2 * i, true)), [0, -32767, 16384, 0, 32767, -32767]);
});

test("file audio: una volta è il giro, o tutti i giri se si alternano", () => {
  const g = (...b) => b.map((battiti) => ({ accordo: C, battiti }));
  assert.equal(unaVolta([g(4, 4), g(8, 8)], 1, false), 16);
  assert.equal(unaVolta([g(4, 4), g(8, 8, 8)], 0, true), 32 + 24);
  // e il percorso, dopo quei battiti, è tornato al primo giro
  const p = new Percorso([g(4, 4), g(8, 8, 8)]); p.alterna = true; p.conta = 0;
  for (let i = 0; i < 56; i++) p.avanza();
  assert.deepEqual([p.quale, p.nel], [0, 0]);
});
