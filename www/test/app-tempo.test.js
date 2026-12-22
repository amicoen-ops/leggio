// Loop a tempo: durata esatta, colpi sui battiti, intonazione ferma.
import assert from "node:assert/strict";
import { existsSync } from "node:fs";
import { test } from "node:test";

const pronto = existsSync(new URL("../../app/vendor/soundtouch/soundtouch.js", import.meta.url));
const { adatta, capisci, semitoniVerso, tonalitaDalNome } = pronto ? await import("../../app/ascolta/tempo.js") : {};
const SR = 44100, salta = pronto ? false : "manca «npm run prepara»";

function colpi(bpm, battiti) { // un colpo per battito, 220 Hz che si spegne
  const n = Math.round(battiti * 60 / bpm * SR), x = new Float32Array(n), uno = n / battiti;
  for (let i = 0; i < n; i++) { const t = (i % uno) / SR; x[i] = Math.sin(2 * Math.PI * 220 * t) * Math.exp(-18 * t); }
  return x;
}
function attacchi(x, battiti) { // scarto di ogni colpo dal suo battito, in ms
  const uno = x.length / battiti, giro = (i) => x[((i % x.length) + x.length) % x.length];
  return Array.from({ length: battiti }, (_, b) => {
    const c = Math.round(b * uno), e = (i) => { let s = 0; for (let k = 0; k < 220; k++) s += giro(i + k) ** 2; return s; };
    let best = -1, dove = 0;
    for (let d = -2600; d <= 2600; d += 20) { const v = e(c + d) - e(c + d - 220); if (v > best) { best = v; dove = d; } }
    return dove / SR * 1000;
  });
}

test("loop a tempo: durata esatta e colpi sui battiti", { skip: salta }, () => {
  for (const [da, a] of [[100, 120], [100, 84], [126, 90], [90, 135], [100, 100]]) {
    const x = adatta([colpi(da, 8)], Math.round(8 * 60 / a * SR))[0];
    assert.equal(x.length, Math.round(8 * 60 / a * SR));
    const s = attacchi(x, 8);
    assert.ok(s.every((v) => Math.abs(v) <= 10), `${da}->${a}: ${s.map(Math.round)}`);
  }
});

test("loop: battiti e velocità dal nome o dalla durata", { skip: salta }, () => {
  assert.deepEqual(capisci("Funky_Guitar 90bpm Am.wav", 16 * 60 / 90), { nome: "Funky Guitar 90bpm Am", battiti: 16, bpm: 90, durata: 16 * 60 / 90 });
  const coda = capisci("loop_120_BPM.mp3", 4.4); // 8 battiti e una coda
  assert.equal(coda.battiti, 8); assert.equal(coda.durata, 4);
  const muto = capisci("batteria.ogg", 4.8);
  assert.equal(muto.battiti, 8); assert.ok(Math.abs(muto.bpm - 100) < 0.01);
  assert.equal(capisci("x bpm140.wav", 8 * 60 / 140).battiti, 8);
});

test("loop: cambia l'intonazione, non il tempo; un suono fermo resta pulito", { skip: salta }, () => {
  const n = SR * 4, x = Float32Array.from({ length: n }, (_, i) => 0.5 * Math.sin(2 * Math.PI * 220 * i / SR));
  const giri = (y) => { let c = 0; for (let i = SR; i < 2 * SR; i++) if (y[i - 1] < 0 && y[i] >= 0) c++; return c; };
  assert.ok(Math.abs(giri(adatta([x], SR * 5)[0]) - 220) <= 3);
  assert.ok(Math.abs(giri(adatta([x], n, 12)[0]) - 440) <= 5);
  const y = adatta([colpi(100, 8)], Math.round(8 * 0.6 * SR), 3)[0];
  assert.ok(attacchi(y, 8).every((v) => Math.abs(v) <= 10));
});

test("loop: tonalità dal nome, e quanto spostarlo per il giro", { skip: salta }, () => {
  const casi = { "Guitar_90bpm_Am.wav": 0, "C#min pad 120.mp3": 4, "riff F maj.ogg": 5, "Bb_bass_100bpm.wav": 10, "groove 95 bpm E.wav": 4, "Drum loop 90bpm.wav": null, "A nice beat.wav": null, "D_120bpm.wav": 2 };
  for (const [n, v] of Object.entries(casi)) assert.equal(tonalitaDalNome(n), v, n);
  assert.deepEqual([semitoniVerso(0, 9), semitoniVerso(4, 0), semitoniVerso(0, 14), semitoniVerso(3, 3)], [-3, -4, 2, 0]);
});
