// Modalità Modifica della vista Suona: accordi sulle parole e sulle righe strumentali,
// testo di una riga, griglia e ottava dello spartito, «Torna all'originale».
//
// Tutto si salva sul PC (POST /api/canzoni/{id}/modifica): la pagina manda l'accordo
// come lo vede sullo strumento scelto e il server lo riporta in Concert. Dopo ogni
// modifica la vista Suona ricarica testo e spartito (funzione `dopo`).
import * as api from "./api.js";

export const RADICI = ["C", "C#", "D", "Eb", "E", "F", "F#", "G", "Ab", "A", "Bb", "B"];
export const TIPI = [
  ["", "maggiore"], ["m", "minore"], ["7", "7"], ["maj7", "maj7"], ["m7", "m7"],
  ["sus2", "sus2"], ["sus4", "sus4"], ["dim", "dim"], ["aug", "aug"],
];
const NATURALI = { C: 0, D: 2, E: 4, F: 5, G: 7, A: 9, B: 11 };
const DA_DOREMI = { Do: "C", Re: "D", Mi: "E", Fa: "F", Sol: "G", La: "A", Si: "B" };
const IN_DOREMI = Object.fromEntries(Object.entries(DA_DOREMI).map(([k, v]) => [v, k]));

// --- funzioni pure

// "Am7", "Lam7", "Si♭", "C/E" -> { radice, tipo } con la radice scritta come in RADICI
// e il tipo fra TIPI (null se è un tipo che la griglia non ha). Non riconosciuto: null.
export function scomponiSimbolo(simbolo) {
  if (!simbolo || simbolo === "N") return null;
  const testa = String(simbolo).split("/")[0];
  let lettera, resto;
  const d = testa.match(/^(Sol|Do|Re|Mi|Fa|La|Si)(.*)$/);
  if (d) { lettera = DA_DOREMI[d[1]]; resto = d[2]; } else {
    const a = testa.match(/^([A-G])(.*)$/);
    if (!a) return null;
    lettera = a[1];
    resto = a[2];
  }
  let alter = 0;
  if (resto.startsWith("#")) { alter = 1; resto = resto.slice(1); }
  else if (resto.startsWith("b") || resto.startsWith("♭")) { alter = -1; resto = resto.slice(1); }
  const radice = RADICI[(NATURALI[lettera] + alter + 12) % 12];
  return { radice, tipo: TIPI.some(([k]) => k === resto) ? resto : null };
}

// Nome della radice sul tasto: "Bb" -> "B♭", o in Do-Re-Mi "Si♭".
export function etichettaRadice(radice, doremi) {
  const lettera = radice[0];
  const alter = radice.slice(1).replace("b", "♭");
  return (doremi ? IN_DOREMI[lettera] : lettera) + alter;
}

export const componiSimbolo = (radice, tipo) => `${radice}${tipo || ""}`;

// Parole di una riga della vista, separate da uno spazio (per la casella del testo).
export const testoRiga = (riga) => ((riga && riga.parole) || []).map((p) => p.testo).join(" ");

// 1 -> "+1", -2 -> "−2", 0 -> "0"
export const testoOttava = (n) => (n > 0 ? `+${n}` : n < 0 ? `−${-n}` : "0");

// --- interfaccia

function el(tag, classe, testo) {
  const e = document.createElement(tag);
  if (classe) e.className = classe;
  if (testo !== undefined) e.textContent = testo;
  return e;
}

function tasto(testo, classe, etichetta) {
  const b = el("button", `tasto ${classe || ""}`.trim(), testo);
  b.type = "button";
  if (etichetta) b.setAttribute("aria-label", etichetta);
  return b;
}

const premuto = (b, si) => b.setAttribute("aria-pressed", String(!!si));

// opzioni: { id, radice (dove mettere le finestre), strumento(), strumentoSpartito(),
//   doremi(), vista(), dopo({ spartito }), mostraErrore(e), modificata, suCambio(attiva) }
export function creaModifica(opzioni) {
  const { id } = opzioni;
  let attiva = false;
  let modificata = !!opzioni.modificata;
  let spostaDa = null;        // { riga, parola, accordo } mentre si sceglie dove spostare
  let occupato = false;
  let finestra = null;
  let impostazioni = null;    // { griglia, ottava, automatica } per lo strumento dello spartito
  let richiestaImpostazioni = 0;

  // Pannello sotto la barra in alto
  const pannello = el("section", "pannello-modifica");
  pannello.hidden = true;
  pannello.setAttribute("aria-label", "Modifica");
  const guida = el("p", "guida-modifica");
  const gSpartito = el("div", "gruppo-modifica");
  gSpartito.append(el("span", "etichetta-modifica", "Spartito"));
  const tQuarto = tasto("1/4", "", "Griglia semplice, in quarti");
  const tOttavo = tasto("1/8", "", "Griglia in crome");
  const tSedicesimo = tasto("1/16", "", "Griglia in semicrome");
  const sceltaGriglia = el("div", "scelta");
  sceltaGriglia.append(tQuarto, tOttavo, tSedicesimo);
  const tGiu = tasto("−", "", "Spartito un'ottava sotto");
  const valoreOttava = el("span", "valore-ottava", "…");
  const tSu = tasto("+", "", "Spartito un'ottava sopra");
  const tAuto = tasto("Auto", "", "Ottava scelta dal programma");
  const ottava = el("div", "ottava");
  ottava.append(el("span", "etichetta-modifica", "Ottava"), tGiu, valoreOttava, tSu, tAuto);
  gSpartito.append(sceltaGriglia, ottava);
  const tOriginale = tasto("Torna all'originale", "pericolo");
  const tFine = tasto("Fine", "primario fine-modifica");
  const azioni = el("div", "gruppo-modifica");
  azioni.append(tOriginale, tFine);
  pannello.append(guida, gSpartito, azioni);

  function scriviGuida() {
    guida.textContent = spostaDa
      ? `Tocca la parola della stessa riga dove spostare «${spostaDa.accordo}» (tocca di nuovo la stessa per annullare)`
      : "Tocca una parola o un accordo per cambiarlo";
    guida.classList.toggle("attesa", !!spostaDa);
  }

  function aggiornaPannello() {
    tOriginale.disabled = !modificata || occupato;
    const pronte = !!impostazioni && !occupato;
    for (const b of [tQuarto, tOttavo, tSedicesimo, tGiu, tSu, tAuto]) b.disabled = !pronte;
    if (impostazioni) {
      premuto(tQuarto, impostazioni.griglia === 4);
      premuto(tOttavo, impostazioni.griglia === 8);
      premuto(tSedicesimo, impostazioni.griglia === 16);
      valoreOttava.textContent = testoOttava(impostazioni.ottava) + (impostazioni.automatica ? " (auto)" : "");
      premuto(tAuto, impostazioni.automatica);
      tGiu.disabled = !pronte || impostazioni.ottava <= -2;
      tSu.disabled = !pronte || impostazioni.ottava >= 2;
    }
  }

  async function caricaImpostazioni() {
    const n = ++richiestaImpostazioni;
    try {
      const v = await api.impostazioniSpartito(id, opzioni.strumentoSpartito());
      if (n !== richiestaImpostazioni) return;
      impostazioni = v;
    } catch (e) {
      if (n === richiestaImpostazioni) { impostazioni = null; opzioni.mostraErrore(e); }
    }
    aggiornaPannello();
  }

  // Manda una modifica al PC e ricarica la vista. Ritorna true se è andata.
  async function invia(richiesta, { spartito = true } = {}) {
    if (occupato) return false;
    occupato = true;
    aggiornaPannello();
    if (finestra) finestra.classList.add("occupata");
    try {
      await api.modifica(id, { strumento: opzioni.strumento(), ...richiesta });
      modificata = true;
      await opzioni.dopo({ spartito });
      return true;
    } catch (e) {
      opzioni.mostraErrore(e);
      return false;
    } finally {
      occupato = false;
      if (finestra) finestra.classList.remove("occupata");
      aggiornaPannello();
    }
  }

  // --- finestre (sopra la pagina)

  function chiudiFinestra() {
    if (!finestra) return;
    finestra.remove();
    finestra = null;
  }

  function apriFinestra(titolo) {
    chiudiFinestra();
    const fondo = el("div", "finestra");
    fondo.setAttribute("role", "dialog");
    fondo.setAttribute("aria-modal", "true");
    fondo.setAttribute("aria-label", titolo);
    const box = el("div", "finestra-box");
    box.append(el("h2", null, titolo));
    fondo.append(box);
    fondo.addEventListener("click", (e) => { if (e.target === fondo && !occupato) chiudiFinestra(); });
    opzioni.radice.append(fondo);
    finestra = fondo;
    return box;
  }

  // Griglia radice + tipo. `attuale` è il simbolo mostrato; suScelta(simbolo).
  function grigliaAccordi(box, attuale, suScelta) {
    const doremi = opzioni.doremi();
    const scelto = scomponiSimbolo(attuale) || { radice: null, tipo: null };
    let radice = scelto.radice;
    let tipo = scelto.tipo ?? "";
    const anteprima = el("p", "anteprima-accordo");
    const gRadici = el("div", "griglia-accordi radici");
    const gTipi = el("div", "griglia-accordi tipi");
    const tasti = [];
    const salva = tasto("Salva", "primario");
    function aggiorna() {
      for (const [b, k, quale] of tasti) premuto(b, quale === "radice" ? k === radice : k === tipo);
      anteprima.textContent = radice
        ? `Nuovo: ${etichettaRadice(radice, doremi)}${tipo}`
        : "Scegli la nota";
      salva.disabled = !radice;
    }
    for (const r of RADICI) {
      const b = tasto(etichettaRadice(r, doremi));
      b.addEventListener("click", () => { radice = r; aggiorna(); });
      gRadici.append(b);
      tasti.push([b, r, "radice"]);
    }
    for (const [k, nome] of TIPI) {
      const b = tasto(nome);
      b.addEventListener("click", () => { tipo = k; aggiorna(); });
      gTipi.append(b);
      tasti.push([b, k, "tipo"]);
    }
    salva.addEventListener("click", () => { if (radice) suScelta(componiSimbolo(radice, tipo)); });
    box.append(gRadici, gTipi, anteprima);
    aggiorna();
    return salva;
  }

  function apriParola(r, p) {
    const riga = opzioni.vista().righe[r];
    const parola = riga && riga.parole[p];
    if (!parola) return;
    const accordo = parola.accordo || "";
    const box = apriFinestra(`Accordo su «${parola.testo}»`);
    box.append(el("p", "attuale", accordo ? `Adesso: ${accordo}` : "Adesso: nessun accordo"));
    const salva = grigliaAccordi(box, accordo, async (simbolo) => {
      if (await invia({ op: "accordo", riga: r, parola: p, simbolo })) chiudiFinestra();
    });
    const piede = el("div", "piede-finestra");
    piede.append(salva);
    if (accordo) {
      const togli = tasto("Togli accordo", "pericolo");
      togli.addEventListener("click", async () => {
        if (await invia({ op: "accordo", riga: r, parola: p, simbolo: null })) chiudiFinestra();
      });
      const sposta = tasto("Sposta");
      sposta.addEventListener("click", () => {
        spostaDa = { riga: r, parola: p, accordo };
        chiudiFinestra();
        scriviGuida();
      });
      piede.append(togli, sposta);
    }
    const testo = tasto("Modifica il testo della riga");
    testo.addEventListener("click", () => apriTesto(r));
    const annulla = tasto("Annulla");
    annulla.addEventListener("click", chiudiFinestra);
    piede.append(testo, annulla);
    box.append(piede);
  }

  function apriBattuta(r, k) {
    const riga = opzioni.vista().righe[r];
    const accordo = riga && riga.strumentale[k];
    if (!accordo) return;
    const box = apriFinestra(`Battuta ${k + 1} della riga strumentale`);
    box.append(el("p", "attuale", `Adesso: ${accordo}`));
    const salva = grigliaAccordi(box, accordo, async (simbolo) => {
      if (await invia({ op: "strumentale", riga: r, indice: k, simbolo })) chiudiFinestra();
    });
    const annulla = tasto("Annulla");
    annulla.addEventListener("click", chiudiFinestra);
    const piede = el("div", "piede-finestra");
    piede.append(salva, annulla);
    box.append(piede);
  }

  function apriTesto(r) {
    const riga = opzioni.vista().righe[r];
    if (!riga || !riga.parole.length) return;
    const box = apriFinestra("Testo della riga");
    const casella = el("textarea", "casella-testo");
    casella.rows = 3;
    casella.value = testoRiga(riga);
    box.append(casella, el("p", "nota-finestra",
      "Con lo stesso numero di parole i tempi restano quelli di prima. Se cambi il numero di parole, il tempo della riga si divide fra le parole nuove."));
    const salva = tasto("Salva", "primario");
    salva.addEventListener("click", async () => {
      if (!casella.value.trim()) { opzioni.mostraErrore(new Error("La riga non può restare vuota")); return; }
      // il testo non cambia lo spartito: niente ricarica dello spartito
      if (await invia({ op: "testo", riga: r, testo: casella.value }, { spartito: false })) chiudiFinestra();
    });
    const annulla = tasto("Annulla");
    annulla.addEventListener("click", chiudiFinestra);
    const piede = el("div", "piede-finestra");
    piede.append(salva, annulla);
    box.append(piede);
    casella.focus();
  }

  function apriOriginale() {
    const box = apriFinestra("Torna all'originale");
    box.append(el("p", null, "Tutte le modifiche di questa canzone (accordi, testo, spartito) si perdono e torna com'era dopo l'elaborazione."));
    const si = tasto("Sì, torna all'originale", "pericolo");
    si.addEventListener("click", async () => {
      if (occupato) return;
      occupato = true;
      finestra.classList.add("occupata");
      try {
        await api.ripristina(id);
        modificata = false;
        await opzioni.dopo({ spartito: true });
        await caricaImpostazioni();
        chiudiFinestra();
      } catch (e) {
        opzioni.mostraErrore(e);
      } finally {
        occupato = false;
        if (finestra) finestra.classList.remove("occupata");
        aggiornaPannello();
      }
    });
    const no = tasto("Annulla");
    no.addEventListener("click", chiudiFinestra);
    const piede = el("div", "piede-finestra");
    piede.append(si, no);
    box.append(piede);
  }

  // --- pannello

  async function cambiaSpartito(richiesta) {
    if (await invia({ op: "spartito", ...richiesta })) await caricaImpostazioni();
  }
  tQuarto.addEventListener("click", () => { if (impostazioni && impostazioni.griglia !== 4) cambiaSpartito({ griglia: 4 }); });
  tOttavo.addEventListener("click", () => { if (impostazioni && impostazioni.griglia !== 8) cambiaSpartito({ griglia: 8 }); });
  tSedicesimo.addEventListener("click", () => { if (impostazioni && impostazioni.griglia !== 16) cambiaSpartito({ griglia: 16 }); });
  tGiu.addEventListener("click", () => impostazioni && cambiaSpartito({ ottava: impostazioni.ottava - 1 }));
  tSu.addEventListener("click", () => impostazioni && cambiaSpartito({ ottava: impostazioni.ottava + 1 }));
  tAuto.addEventListener("click", () => impostazioni && !impostazioni.automatica && cambiaSpartito({ ottava_automatica: true }));
  tOriginale.addEventListener("click", apriOriginale);
  tFine.addEventListener("click", () => imposta(false));

  function suTasto(e) {
    if (e.key === "Escape") {
      if (finestra && !occupato) { e.preventDefault(); chiudiFinestra(); }
      else if (spostaDa) { e.preventDefault(); spostaDa = null; scriviGuida(); }
    }
  }
  document.addEventListener("keydown", suTasto);

  function imposta(si) {
    si = !!si;
    if (si === attiva) return;
    attiva = si;
    spostaDa = null;
    chiudiFinestra();
    pannello.hidden = !si;
    scriviGuida();
    if (si) caricaImpostazioni();
    if (opzioni.suCambio) opzioni.suCambio(si);
  }

  // Tocco su testo o righe strumentali (delegato dalla vista). True se gestito.
  async function tocca(bersaglio) {
    if (!attiva || occupato || !(bersaglio instanceof Element)) return false;
    const parola = bersaglio.closest(".parola[data-riga]");
    if (parola) {
      const r = Number(parola.dataset.riga), p = Number(parola.dataset.parola);
      if (spostaDa) {
        const da = spostaDa;
        if (r === da.riga && p === da.parola) { spostaDa = null; scriviGuida(); return true; }
        if (r !== da.riga) {
          opzioni.mostraErrore(new Error("Scegli una parola della stessa riga"));
          return true;
        }
        spostaDa = null;
        scriviGuida();
        await invia({ op: "sposta", riga: r, da: da.parola, a: p });
        return true;
      }
      apriParola(r, p);
      return true;
    }
    const battuta = bersaglio.closest(".battuta[data-riga]");
    if (battuta && !spostaDa) {
      apriBattuta(Number(battuta.dataset.riga), Number(battuta.dataset.indice));
      return true;
    }
    return false;
  }

  scriviGuida();
  aggiornaPannello();

  return {
    pannello,
    get attiva() { return attiva; },
    get modificata() { return modificata; },
    imposta,
    tocca,
    // lo strumento è cambiato: l'ottava dello spartito è un'altra
    cambiaStrumento() { if (attiva) caricaImpostazioni(); },
    chiudi() {
      document.removeEventListener("keydown", suTasto);
      chiudiFinestra();
    },
  };
}
