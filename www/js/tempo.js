// Funzioni pure del tempo: righe, parole, loop, velocità, conteggio.

// Riga corrente: l'ultima con inizio <= t; -1 prima della prima.
export function indiceRiga(righe, t) {
  let lo = 0, hi = righe.length - 1, r = -1;
  while (lo <= hi) {
    const m = (lo + hi) >> 1;
    if (righe[m].inizio <= t) { r = m; lo = m + 1; } else hi = m - 1;
  }
  return r;
}

// Parola corrente: l'ultima con inizio <= t; -1 se prima o senza parole.
export function indiceParola(riga, t) {
  const p = (riga && riga.parole) || [];
  let r = -1;
  for (let i = 0; i < p.length && p[i].inizio <= t; i++) r = i;
  return r;
}

// Se il loop è valido e t ha superato b, torna dentro a..b.
export function limitaLoop(t, a, b) {
  if (!(a < b) || t < b) return t;
  return a + ((t - b) % (b - a));
}

// Velocità 0.5..1.0 a passi di 0.05.
export function passoVelocita(v, delta) {
  const n = Math.round(v * 100) + delta * 5;
  return Math.min(100, Math.max(50, n)) / 100;
}

// Primo downbeat >= t (tolleranza 1e-6); se non c'è, t.
export function prossimoDownbeat(downbeats, t) {
  for (const d of downbeats || []) if (d >= t - 1e-6) return d;
  return t;
}

// Click del conteggio: `metro` tempi, l'ultimo a d - 60/bpm.
export function battiteConteggio(ritmo, t) {
  const bpm = ritmo && ritmo.bpm;
  if (!(bpm > 0)) return [];
  const n = ritmo.metro > 0 ? ritmo.metro : 4;
  const passo = 60 / bpm;
  const d = prossimoDownbeat(ritmo.downbeats, t);
  const out = [];
  for (let i = n; i >= 1; i--) out.push(d - i * passo);
  return out;
}
