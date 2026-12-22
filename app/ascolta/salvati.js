// Giri salvati sul telefono (localStorage), con un nome. Nessuna rete.
//
// Un brano salvato: {nome, quando, tonalita, bpm, traspo, giri: [[{accordo, battiti}, …], …]}.
// Accordi e tonalità sono quelli sentiti; `traspo` (semitoni) si applica solo a video e suono.

import { TRASPO_MAX } from "./armonia.js";

const CHIAVE = "leggio.ascolta.salvati";
export const NOME_MAX = 60;
export const BPM_MIN = 40, BPM_MAX = 220;

const pulisci = (nome) => String(nome ?? "").replace(/\s+/g, " ").trim().slice(0, NOME_MAX);
const chiaveNome = (nome) => pulisci(nome).toLocaleLowerCase("it");

// Dai secondi sentiti ai battiti: si cerca quanti battiti ha il giro, in modo che ogni
// accordo ne duri un numero intero e il tempo stia fra 70 e 140. Dà {bpm, accordi}.
export function inBattiti(giro) {
  let migliore = null;
  for (let n = giro.accordi.length; n <= 128; n++) {
    const uno = giro.periodo / n, bpm = 60 / uno;
    if (bpm < 70 || bpm > 140) continue;
    let errore = 0, dispari = 0;
    for (const s of giro.accordi) {
      const b = Math.max(1, Math.round(s.durata / uno));
      errore += Math.abs(s.durata / uno - b);
      if (b % 2) dispari++;
    }
    // a parità di errore: battute intere da 4, accordi da 2 o 4 battiti, tempi vicini a 100
    const voto = errore / giro.accordi.length + (n % 4 ? 0.15 : 0) + 0.15 * dispari / giro.accordi.length + 0.1 * Math.abs(Math.log2(bpm / 100));
    if (!migliore || voto < migliore.voto) migliore = { voto, n, uno, bpm };
  }
  // giro cortissimo o lentissimo: un battito per l'accordo più breve
  if (!migliore) { const uno = Math.min(...giro.accordi.map((s) => s.durata)); migliore = { uno, bpm: 60 / uno, n: Math.round(giro.periodo / uno) }; }
  const accordi = giro.accordi.map((s) => ({ accordo: s.accordo, battiti: Math.max(1, Math.round(s.durata / migliore.uno)) }));
  // gli arrotondamenti non devono allungare o accorciare il giro: la differenza va
  // all'accordo su cui pesa meno
  let manca = migliore.n - accordi.reduce((t, a) => t + a.battiti, 0);
  while (manca !== 0) {
    const verso = Math.sign(manca);
    let k = -1, v = -Infinity;
    accordi.forEach((a, i) => {
      if (a.battiti + verso < 1) return;
      const x = verso * (giro.accordi[i].durata / migliore.uno - a.battiti);
      if (x > v) { v = x; k = i; }
    });
    if (k < 0) break;
    accordi[k].battiti += verso; manca -= verso;
  }
  return { bpm: limitaBpm(migliore.bpm), accordi };
}
export const limitaBpm = (b) => Math.round(Math.min(BPM_MAX, Math.max(BPM_MIN, b)));

const intero = (x, da, a) => Number.isInteger(x) && x >= da && x <= a;

// Quello che si legge dalla memoria si controlla: una voce rovinata si salta.
function valido(b) {
  return !!b && typeof b.nome === "string" && !!pulisci(b.nome) && intero(b.bpm, BPM_MIN, BPM_MAX)
    && (b.traspo === undefined || intero(b.traspo, -TRASPO_MAX, TRASPO_MAX))
    && Array.isArray(b.giri) && b.giri.length > 0
    && b.giri.every((g) => Array.isArray(g) && g.length > 0 && g.every((s) => s && intero(s.accordo, 0, 23) && intero(s.battiti, 1, 256)))
    && (b.tonalita === null || (b.tonalita && intero(b.tonalita.tonica, 0, 11) && intero(b.tonalita.relativa, 0, 11)));
}

export class Salvati {
  constructor(memoria = globalThis.localStorage) { this.memoria = memoria; }

  // In ordine: dal più recente.
  elenco() {
    let v;
    try { v = JSON.parse(this.memoria.getItem(CHIAVE) || "[]"); } catch { return []; }
    return Array.isArray(v) ? v.filter(valido).sort((a, b) => (b.quando || 0) - (a.quando || 0)) : [];
  }

  trova(nome) { return this.elenco().find((b) => chiaveNome(b.nome) === chiaveNome(nome)) || null; }

  // Salva o sostituisce il brano con lo stesso nome. Se la memoria non accetta, errore.
  salva(brano) {
    const nuovo = { ...brano, nome: pulisci(brano.nome) };
    if (!valido(nuovo)) throw new Error("Scrivi un nome per il giro.");
    this.scrivi([nuovo, ...this.elenco().filter((b) => chiaveNome(b.nome) !== chiaveNome(nuovo.nome))]);
    return nuovo;
  }

  rinomina(vecchio, nome) {
    const b = this.trova(vecchio);
    if (!b) throw new Error("Questo giro non c'è più.");
    if (!pulisci(nome)) throw new Error("Scrivi un nome per il giro.");
    if (chiaveNome(vecchio) !== chiaveNome(nome) && this.trova(nome)) throw new Error("C'è già un giro con questo nome.");
    const nuovo = { ...b, nome: pulisci(nome) };
    this.scrivi(this.elenco().map((x) => (chiaveNome(x.nome) === chiaveNome(vecchio) ? nuovo : x)));
    return nuovo;
  }

  elimina(nome) { this.scrivi(this.elenco().filter((b) => chiaveNome(b.nome) !== chiaveNome(nome))); }

  scrivi(lista) {
    try { this.memoria.setItem(CHIAVE, JSON.stringify(lista)); } catch { throw new Error("Il telefono non ha salvato: memoria piena o non disponibile."); }
  }
}
