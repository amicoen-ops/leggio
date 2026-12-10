// Guida con tour iniziale: alla prima apertura di una vista un fumetto alla volta
// indica le parti importanti («Avanti», «Indietro», «Salta»). Si rivede dal tasto Guida.
// Che la guida sia già stata vista si ricorda nel browser (leggio.guida.<nome>).

const PREFISSO = "leggio.guida.";
const MARGINE = 12;

// --- funzioni pure

// Posizione del fumetto (larghezza w, altezza h) vicino al rettangolo `r` dell'elemento,
// dentro la finestra larga W e alta H: sotto se c'è posto, altrimenti sopra, altrimenti
// al centro. Senza rettangolo: al centro. -> { top, left, dove: "sotto"|"sopra"|"centro" }
export function posizioneFumetto(r, w, h, W, H) {
  const centro = { top: Math.max(MARGINE, (H - h) / 2), left: Math.max(MARGINE, (W - w) / 2), dove: "centro" };
  if (!r) return centro;
  const left = Math.min(Math.max(MARGINE, r.left + r.width / 2 - w / 2), Math.max(MARGINE, W - w - MARGINE));
  if (r.bottom + MARGINE + h <= H - MARGINE) return { top: r.bottom + MARGINE, left, dove: "sotto" };
  if (r.top - MARGINE - h >= MARGINE) return { top: r.top - MARGINE - h, left, dove: "sopra" };
  return centro;
}

// Solo i passi con un elemento visibile nella pagina (o senza elemento: fumetto al centro).
export function passiVisibili(passi) {
  return passi.filter((p) => !p.elemento || (p.elemento.isConnected !== false && !p.elemento.closest?.("[hidden]")));
}

// --- passi delle viste

export function guidaVista(radice) {
  const q = (s) => radice.querySelector(s);
  return {
    nome: "suona",
    passi: [
      { titolo: "Benvenuto in Leggio", testo: "Due minuti per vedere com'è fatta la pagina per suonare. Puoi saltare la guida quando vuoi e rivederla dal tasto ⋯ › Guida." },
      { elemento: q(".barra .scelta:not(.modo)"), titolo: "Strumento", testo: "Concert, Si♭, Mi♭ o Ukulele. Accordi e spartito si scrivono per lo strumento scelto; l'audio non cambia." },
      { elemento: q(".scelta.modo"), titolo: "Cosa vedere", testo: "Solo il testo con gli accordi, solo lo spartito, o tutti e due." },
      { elemento: q(".testo"), titolo: "Testo e accordi", testo: "Il testo scorre da solo: gli accordi sono in giallo sopra le parole, la parola cantata si accende in ciano." },
      { elemento: q(".tasti"), titolo: "Comandi", testo: "Suona e pausa, ±5 secondi, velocità (l'intonazione resta), loop A–B e conteggio d'attacco. Con tastiera o pedale: spazio e frecce." },
      { elemento: q(".apri-mixer"), titolo: "Mixer", testo: "Alza o abbassa base, sax, voce e cori. I volumi restano salvati per ogni canzone." },
      { elemento: q(".apri-altro"), titolo: "Altro", testo: "Modifica: correggi accordi, testo, griglia e ottava dello spartito. Stampa / PDF: spartito o canzoniere da stampare o salvare. E questa guida." },
    ],
  };
}

export function guidaLibreria(radice) {
  const q = (s) => radice.querySelector(s);
  return {
    nome: "libreria",
    passi: [
      { titolo: "Benvenuto in Leggio", testo: "Qui ci sono le tue canzoni. Il PC separa la voce, scrive testo, accordi e spartito; tu suoni dal tablet o dal telefono." },
      { elemento: q(".carica .tasto.primario"), titolo: "Carica una canzone", testo: "Scegli un file audio: il PC lo elabora (qualche minuto). In «Altre opzioni» puoi incollare il testo giusto." },
      { elemento: q(".riga-link"), titolo: "Oppure da YouTube", testo: "Incolla il link di un video (dall'app YouTube: Condividi › Copia link) e tocca «Elabora link»: l'audio lo scarica il PC, tu non scarichi niente. Le opzioni sono le stesse del caricamento." },
      { elemento: q(".elenco"), titolo: "Le tue canzoni", testo: "Tocca una canzone per suonarla. Quando è aperta, il tasto ⋯ porta a Modifica, Stampa / PDF e alla guida." },
    ],
  };
}

// --- interfaccia

let attuale = null; // { chiudi() } della guida aperta

function leggi(chiave) {
  try { return localStorage.getItem(chiave); } catch { return null; }
}
function ricorda(chiave) {
  try { localStorage.setItem(chiave, "1"); } catch { /* memoria non disponibile */ }
}

export function chiudiGuida() {
  if (attuale) attuale.chiudi();
}

// Mostra la guida. Senza `forza` solo se non è già stata vista.
export function avviaGuida(guida, forza = false) {
  if (typeof document === "undefined" || !guida) return;
  const chiave = PREFISSO + guida.nome;
  if (!forza && leggi(chiave)) return;
  chiudiGuida();
  const passi = passiVisibili(guida.passi);
  if (!passi.length) return;
  let i = 0;
  let evidenziato = null;

  const fondo = document.createElement("div");
  fondo.className = "guida";
  const fumetto = document.createElement("div");
  fumetto.className = "fumetto";
  fumetto.setAttribute("role", "dialog");
  fumetto.setAttribute("aria-live", "polite");
  const titolo = document.createElement("h2");
  const testo = document.createElement("p");
  const conta = document.createElement("span");
  conta.className = "conta";
  const piede = document.createElement("div");
  piede.className = "piede-finestra";
  const bottone = (t, c) => { const b = document.createElement("button"); b.type = "button"; b.className = `tasto ${c || ""}`.trim(); b.textContent = t; return b; };
  const salta = bottone("Salta");
  const indietro = bottone("Indietro");
  const avanti = bottone("Avanti", "primario");
  piede.append(conta, salta, indietro, avanti);
  fumetto.append(titolo, testo, piede);
  fondo.append(fumetto);
  document.body.append(fondo);

  function posiziona() {
    const p = passi[i];
    const r = p.elemento ? p.elemento.getBoundingClientRect() : null;
    const visibile = r && r.width > 0 && r.height > 0;
    const pos = posizioneFumetto(visibile ? r : null, fumetto.offsetWidth, fumetto.offsetHeight,
      innerWidth, innerHeight);
    fumetto.style.top = `${pos.top}px`;
    fumetto.style.left = `${pos.left}px`;
  }

  function mostra() {
    const p = passi[i];
    if (evidenziato) evidenziato.classList.remove("evidenziato-guida");
    evidenziato = p.elemento || null;
    if (evidenziato) evidenziato.classList.add("evidenziato-guida");
    titolo.textContent = p.titolo;
    testo.textContent = p.testo;
    conta.textContent = `${i + 1} di ${passi.length}`;
    indietro.disabled = i === 0;
    avanti.textContent = i === passi.length - 1 ? "Fine" : "Avanti";
    posiziona();
    avanti.focus();
  }

  function chiudi() {
    ricorda(chiave);
    if (evidenziato) evidenziato.classList.remove("evidenziato-guida");
    fondo.remove();
    removeEventListener("resize", posiziona);
    document.removeEventListener("keydown", suTasto, true);
    attuale = null;
  }

  function suTasto(e) {
    if (e.key === "Escape") { e.preventDefault(); e.stopPropagation(); chiudi(); }
    else if (e.key === "ArrowRight") { e.preventDefault(); e.stopPropagation(); avanti.click(); }
    else if (e.key === "ArrowLeft") { e.preventDefault(); e.stopPropagation(); if (i > 0) { i--; mostra(); } }
  }

  salta.addEventListener("click", chiudi);
  indietro.addEventListener("click", () => { if (i > 0) { i--; mostra(); } });
  avanti.addEventListener("click", () => { if (i < passi.length - 1) { i++; mostra(); } else chiudi(); });
  addEventListener("resize", posiziona);
  document.addEventListener("keydown", suTasto, true);
  attuale = { chiudi };
  mostra();
}
