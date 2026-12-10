// Pagina di stampa: spartito (Concert, Si♭, Mi♭) o canzoniere testo+accordi (con i
// diagrammi dell'ukulele). Si stampa dal browser, e dalla finestra di stampa si sceglie
// «Salva come PDF»: niente programmi in più sul PC.
//
// Il foglio è bianco con l'inchiostro nero (anche a video), come uscirà dalla stampante.
import * as api from "./api.js";
import { htmlRiga, strumentoSpartito } from "./suona.js";
import { caricaOsmd } from "./spartito.js";
import { diagrammaUkulele } from "./ukulele-svg.js";

const TIPI = [["spartito", "Spartito"], ["canzoniere", "Canzoniere"]];
const STRUMENTI = [["concert", "Concert"], ["sib", "Si♭"], ["mib", "Mi♭"], ["ukulele", "Ukulele"]];
const NOMI_STRUMENTO = Object.fromEntries(STRUMENTI);
const ZOOM_STAMPA = 0.85;

// --- funzioni pure

// Accordi della vista nell'ordine in cui compaiono la prima volta (righe con parole
// e righe strumentali), senza ripetizioni e senza N.
export function accordiUsati(vista) {
  const visti = new Set();
  for (const riga of (vista && vista.righe) || []) {
    const r = htmlRiga(riga);
    const simboli = r.strumentale
      ? (riga.strumentale || [])
      : r.blocchi.map((b) => b.accordo);
    for (const s of simboli) if (s && s !== "N") visti.add(s);
  }
  return [...visti];
}

// Intestazione del foglio: "Tonalità Do · Mi♭" ecc.
export function sottotitolo(vista, strumento, tipo) {
  const parti = [];
  if (vista && vista.tonalita) parti.push(`Tonalità ${vista.tonalita}`);
  const nome = NOMI_STRUMENTO[tipo === "spartito" ? strumentoSpartito(strumento) : strumento];
  if (nome) parti.push(nome);
  return parti.join(" · ");
}

// Nome del file suggerito per il PDF (il browser usa il titolo della pagina).
export function nomeFile(titolo, tipo, strumento) {
  const pulito = String(titolo || "canzone").replace(/[\\/:*?"<>|]+/g, " ").trim() || "canzone";
  const s = NOMI_STRUMENTO[tipo === "spartito" ? strumentoSpartito(strumento) : strumento] || "";
  return `${pulito} - ${tipo === "spartito" ? "spartito" : "canzoniere"}${s ? ` ${s}` : ""}`;
}

// Dentro l'app Android la pagina non ha window.print(): c'è LeggioAndroid.stampa().
function inApp() {
  return typeof window !== "undefined" && !!window.LeggioAndroid && typeof window.LeggioAndroid.stampa === "function";
}

function stampa(titolo) {
  if (inApp()) window.LeggioAndroid.stampa(titolo);
  else print();
}

// --- vista

function el(tag, classe, testo) {
  const e = document.createElement(tag);
  if (classe) e.className = classe;
  if (testo !== undefined) e.textContent = testo;
  return e;
}

function tasto(testo, classe) {
  const b = el("button", `tasto ${classe || ""}`.trim(), testo);
  b.type = "button";
  return b;
}

const premuto = (b, si) => b.setAttribute("aria-pressed", String(!!si));

function leggi(chiave, predefinito) {
  try { return localStorage.getItem(chiave) ?? predefinito; } catch { return predefinito; }
}
function ricorda(chiave, valore) {
  try { localStorage.setItem(chiave, valore); } catch { /* memoria non disponibile */ }
}

// parametri (dall'indirizzo, es. #/stampa/id?tipo=spartito&strumento=sib): scelgono
// tipo e strumento senza toccare quelli ricordati; li usa la stampa automatica in PDF
export function mostraStampa(contenitore, id, parametri = {}) {
  let vivo = true;
  let song = null;
  let tipo = parametri.tipo || leggi("leggio.stampa.tipo", "spartito");
  if (!TIPI.some(([k]) => k === tipo)) tipo = "spartito";
  let strumento = parametri.strumento || leggi("leggio.strumento", "concert");
  if (!STRUMENTI.some(([k]) => k === strumento)) strumento = "concert";
  let doremi = leggi("leggio.doremi", "0") === "1";
  let richiesta = 0;
  let osmd = null;

  contenitore.innerHTML = "";
  contenitore.classList.add("vista-stampa");

  const barra = el("header", "barra barra-stampa");
  const indietro = el("a", "tasto indietro", "‹");
  indietro.href = `#/suona/${encodeURIComponent(id)}`;
  indietro.setAttribute("aria-label", "Torna alla canzone");
  const titoloBarra = el("h1", "titolo", "Stampa");
  const sceltaTipo = el("div", "scelta");
  const tastiTipo = TIPI.map(([k, nome]) => {
    const b = tasto(nome);
    premuto(b, k === tipo);
    b.addEventListener("click", () => {
      if (tipo === k) return;
      tipo = k;
      ricorda("leggio.stampa.tipo", k);
      for (const x of tastiTipo) premuto(x, x === b);
      disegna();
    });
    sceltaTipo.append(b);
    return b;
  });
  const sceltaStrumento = el("div", "scelta");
  const tastiStrumento = STRUMENTI.map(([k, nome]) => {
    const b = tasto(nome);
    premuto(b, k === strumento);
    b.addEventListener("click", () => {
      if (strumento === k) return;
      strumento = k;
      for (const x of tastiStrumento) premuto(x, x === b);
      disegna();
    });
    sceltaStrumento.append(b);
    return b;
  });
  const tDoremi = tasto("Do-Re-Mi", "doremi");
  premuto(tDoremi, doremi);
  tDoremi.addEventListener("click", () => {
    doremi = !doremi;
    premuto(tDoremi, doremi);
    disegna();
  });
  const tStampa = tasto("Stampa / Salva PDF", "primario");
  tStampa.disabled = true;
  tStampa.addEventListener("click", () => stampa(document.title));
  barra.append(indietro, titoloBarra, sceltaTipo, sceltaStrumento, tDoremi, tStampa);

  const nota = el("p", "nota-stampa", inApp()
    ? "Nella stampa di Android scegli «Salva come PDF» come stampante per avere il file. Il foglio è come uscirà dalla stampante."
    : "Nella finestra di stampa scegli «Salva come PDF» per avere il file. Il foglio è come uscirà dalla stampante.");
  const avviso = el("p", "avviso");
  avviso.hidden = true;
  const foglio = el("article", "foglio");
  contenitore.append(barra, nota, avviso, foglio);

  function intestazione(vista) {
    const testa = el("header", "testa-foglio");
    testa.append(el("h1", null, song.titolo || "Senza titolo"));
    if (song.artista) testa.append(el("p", "artista", song.artista));
    testa.append(el("p", "dettagli", sottotitolo(vista, strumento, tipo)));
    return testa;
  }

  function canzoniere(vista) {
    const corpo = el("section", "canzoniere");
    if (strumento === "ukulele") {
      const forme = vista.ukulele || {};
      const fila = el("div", "diagrammi-stampa");
      for (const s of accordiUsati(vista)) fila.append(diagrammaUkulele(s, forme[s]));
      if (fila.childNodes.length) corpo.append(fila);
    }
    for (const riga of vista.righe) {
      const r = htmlRiga(riga);
      const d = el("div", "riga-stampa");
      if (r.strumentale) {
        d.classList.add("strumentale");
        d.append(el("span", "giro", r.testo));
      } else {
        for (const b of r.blocchi) {
          const w = el("span", "parola");
          w.append(el("span", "accordo", b.accordo || " "));
          w.append(el("span", "sillaba", b.testo));
          d.append(w);
        }
      }
      corpo.append(d);
    }
    if (!vista.righe.length) corpo.append(el("p", null, "Nessun testo per questa canzone"));
    return corpo;
  }

  async function spartito(vista, n) {
    const zona = el("section", "spartito-stampa");
    foglio.append(zona);
    const s = strumentoSpartito(strumento);
    const { battute } = await api.battute(id);
    if (!vivo || n !== richiesta) return;
    if (!battute || !battute.length) {
      zona.append(el("p", null, "Spartito non disponibile per questa canzone"));
      return;
    }
    const [xml, libreria] = await Promise.all([api.spartito(id, s), caricaOsmd()]);
    if (!vivo || n !== richiesta) return;
    osmd = new libreria.OpenSheetMusicDisplay(zona, {
      backend: "svg", autoResize: false, drawTitle: false, drawSubtitle: false,
      drawComposer: false, drawLyricist: false, drawCredits: false, drawPartNames: false,
      drawLyrics: true, drawMeasureNumbers: true, drawMeasureNumbersOnlyAtSystemStart: true,
    });
    await osmd.load(xml);
    if (!vivo || n !== richiesta) return;
    osmd.Zoom = ZOOM_STAMPA;
    osmd.render();
  }

  async function disegna() {
    if (!song) return;
    const n = ++richiesta;
    delete contenitore.dataset.pronta;
    avviso.hidden = true;
    tStampa.disabled = true;
    sceltaStrumento.classList.toggle("senza-ukulele", tipo === "spartito");
    tDoremi.hidden = tipo === "spartito"; // sopra lo spartito gli accordi restano in lettere
    document.title = nomeFile(song.titolo, tipo, strumento);
    try {
      const vista = await api.vista(id, strumento, tipo === "canzoniere" && doremi);
      if (!vivo || n !== richiesta) return;
      foglio.textContent = "";
      osmd = null;
      foglio.append(intestazione(vista));
      if (tipo === "canzoniere") foglio.append(canzoniere(vista));
      else await spartito(vista, n);
      if (!vivo || n !== richiesta) return;
      tStampa.disabled = false;
      contenitore.dataset.pronta = `${tipo}:${strumento}`; // per la stampa automatica in PDF
    } catch (e) {
      if (!vivo || n !== richiesta) return;
      avviso.textContent = e.message;
      avviso.hidden = false;
    }
  }

  (async () => {
    try {
      song = await api.canzone(id);
      if (!vivo) return;
      titoloBarra.textContent = `Stampa · ${song.titolo || "Senza titolo"}`;
      disegna();
    } catch (e) {
      if (!vivo) return;
      avviso.textContent = e.message;
      avviso.hidden = false;
    }
  })();

  return () => {
    vivo = false;
    contenitore.classList.remove("vista-stampa");
    delete contenitore.dataset.pronta;
    document.title = "Leggio";
  };
}
