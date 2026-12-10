// Vista libreria: elenco canzoni, caricamento, lavori in elaborazione.
import * as api from "./api.js";
import { avviaGuida, guidaLibreria } from "./guida.js";
import { passoPolling, continuaDopoErrore } from "./lavori.js";

export function formattaDurata(s) {
  const t = Math.max(0, Math.round(s || 0));
  return `${Math.floor(t / 60)}:${String(t % 60).padStart(2, "0")}`;
}

function el(tag, classe, testo) {
  const e = document.createElement(tag);
  if (classe) e.className = classe;
  if (testo !== undefined) e.textContent = testo;
  return e;
}

function casella(testo) {
  const l = el("label", "casella");
  const i = el("input");
  i.type = "checkbox";
  l.append(i, el("span", null, testo));
  return [l, i];
}

// Mostra la libreria in `contenitore`. Ritorna la funzione che la chiude (ferma il polling).
export function mostraLibreria(contenitore) {
  let vivo = true;
  let timer = null;
  let giaAttivi = new Set();
  let viste = new Set();

  contenitore.innerHTML = "";
  const testa = el("div", "testa-libreria");
  const titolo = el("h1", null, "Leggio");
  const tGuida = el("button", "tasto", "Guida");
  tGuida.type = "button";
  tGuida.addEventListener("click", () => avviaGuida(guidaLibreria(contenitore), true));
  testa.append(titolo, tGuida);
  const avviso = el("p", "avviso");
  avviso.hidden = true;
  const mostraErrore = (e) => { avviso.textContent = e.message; avviso.hidden = false; };

  // Caricamento
  const form = el("section", "carica");
  const scelta = el("input");
  scelta.type = "file";
  scelta.accept = "audio/*,.mp3,.wav,.m4a,.flac,.ogg";
  scelta.hidden = true;
  const tasto = el("button", "tasto primario", "Carica canzone");
  tasto.type = "button";
  tasto.addEventListener("click", () => scelta.click());
  const [lSax, iSax] = casella("Togli il sax");
  const altre = el("details", "altre");
  altre.append(el("summary", null, "Altre opzioni"));
  const [lVeloce, iVeloce] = casella("Veloce (qualità più bassa)");
  const [lNet, iNet] = casella("Senza internet (testo dalla voce)");
  const testo = el("textarea");
  testo.rows = 5;
  testo.placeholder = "Incolla il testo (facoltativo)";
  altre.append(lVeloce, lNet, testo);
  const invio = el("div", "invio");
  invio.hidden = true;
  const barraInvio = el("progress");
  barraInvio.max = 1;
  const testoInvio = el("span");
  invio.append(testoInvio, barraInvio);
  // Oppure da un link YouTube: scarica officina, niente file sul telefono
  const rigaLink = el("div", "riga-link");
  const link = el("input");
  link.type = "url";
  link.inputMode = "url";
  link.autocomplete = "off";
  link.placeholder = "Link YouTube";
  link.setAttribute("aria-label", "Link YouTube");
  const tLink = el("button", "tasto", "Elabora link");
  tLink.type = "button";
  tLink.disabled = true;
  link.addEventListener("input", () => { tLink.disabled = !api.sembraLinkYoutube(link.value); });
  const inviaLink = async () => {
    if (!api.sembraLinkYoutube(link.value)) {
      mostraErrore(new Error("Il link non è di YouTube. Incolla l'indirizzo di un video (youtube.com o youtu.be)."));
      return;
    }
    avviso.hidden = true;
    tLink.disabled = true;
    try {
      await api.caricaLink(link.value, {
        togliSax: iSax.checked, veloce: iVeloce.checked,
        senzaInternet: iNet.checked, testo: testo.value,
      });
      link.value = "";
      testo.value = "";
      aggiornaLavori();
    } catch (e) {
      mostraErrore(e);
    } finally {
      tLink.disabled = !api.sembraLinkYoutube(link.value);
    }
  };
  tLink.addEventListener("click", inviaLink);
  link.addEventListener("keydown", (e) => { if (e.key === "Enter") inviaLink(); });
  rigaLink.append(link, tLink);
  form.append(tasto, lSax, rigaLink, altre, invio, scelta);

  scelta.addEventListener("change", async () => {
    const file = scelta.files[0];
    if (!file) return;
    avviso.hidden = true;
    tasto.disabled = true;
    invio.hidden = false;
    barraInvio.value = 0;
    testoInvio.textContent = `Invio di ${file.name}…`;
    try {
      await api.carica(file, {
        togliSax: iSax.checked, veloce: iVeloce.checked,
        senzaInternet: iNet.checked, testo: testo.value,
      }, (f) => { barraInvio.value = f; });
      testo.value = "";
      aggiornaLavori();
    } catch (e) {
      mostraErrore(e);
    } finally {
      tasto.disabled = false;
      invio.hidden = true;
      scelta.value = "";
    }
  });

  const sezLavori = el("section", "lavori");
  sezLavori.hidden = true;
  const elenco = el("section", "elenco");
  contenitore.append(testa, avviso, form, sezLavori, elenco);
  avviaGuida(guidaLibreria(contenitore)); // solo la prima volta

  function disegnaCanzoni(canzoni) {
    elenco.innerHTML = "";
    if (!canzoni.length) {
      elenco.append(el("p", "vuoto", "Nessuna canzone. Carica la prima."));
      return;
    }
    for (const c of canzoni) {
      const riga = el("div", "canzone");
      const apri = el("a", "apri");
      apri.href = `#/suona/${encodeURIComponent(c.id)}`;
      apri.append(el("span", "titolo", c.titolo), el("span", "artista", c.artista || ""),
        el("span", "durata", formattaDurata(c.durata)));
      const togli = el("button", "tasto pericolo", "Elimina");
      togli.type = "button";
      togli.addEventListener("click", async () => {
        if (!confirm(`Eliminare ${c.titolo}?`)) return;
        try { await api.elimina(c.id); aggiornaCanzoni(); } catch (e) { mostraErrore(e); }
      });
      riga.append(apri, togli);
      elenco.append(riga);
    }
  }

  function disegnaLavori(lista) {
    sezLavori.innerHTML = "";
    sezLavori.hidden = lista.length === 0;
    if (!lista.length) return;
    sezLavori.append(el("h2", null, "In elaborazione"));
    for (const l of lista) {
      const riga = el("div", "lavoro" + (l.stato === "errore" ? " errore" : ""));
      riga.append(el("strong", null, l.titolo));
      if (l.stato === "errore") {
        riga.append(el("span", "messaggio", l.messaggio || "Errore"));
        const togli = el("button", "tasto", "Togli");
        togli.type = "button";
        togli.addEventListener("click", async () => {
          try { await api.eliminaLavoro(l.id); aggiornaLavori(); } catch (e) { mostraErrore(e); }
        });
        riga.append(togli);
      } else {
        const pc = Math.round((l.avanzamento || 0) * 100);
        const passo = l.stato === "in_coda" ? "In coda" : (l.passo || "In corso");
        const barra = el("progress");
        barra.max = 1;
        barra.value = l.avanzamento || 0;
        riga.append(el("span", "passo", `${passo} ${pc}%`), barra);
      }
      sezLavori.append(riga);
    }
  }

  async function aggiornaCanzoni() {
    try { const c = await api.elencoCanzoni(); if (vivo) disegnaCanzoni(c); } catch (e) { if (vivo) mostraErrore(e); }
  }

  function pianifica() {
    clearTimeout(timer); // dopo l'await: resta una sola catena di polling
    timer = vivo ? setTimeout(aggiornaLavori, 2000) : null;
  }

  async function aggiornaLavori() {
    let lista;
    try { lista = await api.lavori(); } catch (e) {
      if (!vivo) return;
      mostraErrore(e);
      if (continuaDopoErrore(giaAttivi)) pianifica();
      return;
    }
    if (!vivo) return;
    const passo = passoPolling(viste, lista);
    viste = passo.viste;
    giaAttivi = passo.attivi;
    disegnaLavori(lista.filter((l) => l.stato !== "pronta"));
    if (passo.aggiornaCanzoni) aggiornaCanzoni();
    if (passo.continua) pianifica(); else clearTimeout(timer);
  }

  aggiornaCanzoni();
  aggiornaLavori();

  return () => { vivo = false; clearTimeout(timer); };
}
