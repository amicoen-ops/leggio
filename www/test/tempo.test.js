import {test} from 'node:test';
import assert from 'node:assert/strict';
import {indiceRiga, indiceParola, limitaLoop, passoVelocita,
  prossimoDownbeat, battiteConteggio} from '../js/tempo.js';

const righe = [{inizio: 1, fine: 3}, {inizio: 3, fine: 5}, {inizio: 8, fine: 9}];

test('indiceRiga: lista vuota, prima, confine, dopo', () => {
  assert.equal(indiceRiga([], 5), -1);
  assert.equal(indiceRiga(righe, 0.5), -1);
  assert.equal(indiceRiga(righe, 1), 0);
  assert.equal(indiceRiga(righe, 2.9), 0);
  assert.equal(indiceRiga(righe, 3), 1);
  assert.equal(indiceRiga(righe, 7.9), 1);
  assert.equal(indiceRiga(righe, 100), 2);
});

test('indiceParola', () => {
  const r = {parole: [{inizio: 1}, {inizio: 2}, {inizio: 3}]};
  assert.equal(indiceParola({parole: []}, 5), -1);
  assert.equal(indiceParola({}, 5), -1);
  assert.equal(indiceParola(r, 0.9), -1);
  assert.equal(indiceParola(r, 1), 0);
  assert.equal(indiceParola(r, 2), 1);
  assert.equal(indiceParola(r, 2.5), 1);
  assert.equal(indiceParola(r, 99), 2);
});

test('limitaLoop', () => {
  assert.equal(limitaLoop(5, 10, 20), 5);
  assert.equal(limitaLoop(15, 10, 20), 15);
  assert.equal(limitaLoop(20, 10, 20), 10);
  assert.equal(limitaLoop(25, 10, 20), 15);
  assert.equal(limitaLoop(35, 10, 20), 15);
  assert.equal(limitaLoop(25, 20, 20), 25);
  assert.equal(limitaLoop(25, 30, 20), 25);
});

test('passoVelocita', () => {
  assert.equal(passoVelocita(1.0, 1), 1.0);
  assert.equal(passoVelocita(1.0, -1), 0.95);
  assert.equal(passoVelocita(0.5, -1), 0.5);
  assert.equal(passoVelocita(0.7, 1), 0.75);
  assert.equal(passoVelocita(0.85, -1), 0.8);
  let v = 1.0;
  for (let i = 0; i < 10; i++) v = passoVelocita(v, -1);
  assert.equal(v, 0.5);
});

test('prossimoDownbeat', () => {
  const d = [0.5, 2.5, 4.5];
  assert.equal(prossimoDownbeat(d, 0), 0.5);
  assert.equal(prossimoDownbeat(d, 2.5), 2.5);
  assert.equal(prossimoDownbeat(d, 2.5 + 1e-7), 2.5);
  assert.equal(prossimoDownbeat(d, 2.6), 4.5);
  assert.equal(prossimoDownbeat(d, 9), 9);
  assert.equal(prossimoDownbeat([], 3), 3);
});

test('battiteConteggio', () => {
  const ritmo = {bpm: 120, downbeats: [0, 2, 4], metro: 4};
  assert.deepEqual(battiteConteggio(ritmo, 1.5), [0, 0.5, 1, 1.5]);
  const neg = battiteConteggio({bpm: 120, downbeats: [0.5], metro: 3}, 0);
  assert.deepEqual(neg, [-1, -0.5, 0]);
  assert.equal(battiteConteggio({bpm: 0, downbeats: [1], metro: 4}, 0).length, 0);
  assert.equal(battiteConteggio({downbeats: [1], metro: 4}, 0).length, 0);
  assert.equal(battiteConteggio({bpm: 60, downbeats: [], metro: 4}, 10).length, 4);
});
