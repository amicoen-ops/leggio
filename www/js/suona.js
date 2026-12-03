// Vista Suona: testo con gli accordi, strumento, ukulele, mixer e comandi.
//
// Un solo orologio: ogni fotogramma legge `lettore.tempo` e cambia solo classi
// quando cambiano la riga o la parola correnti (il correttore d'intonazione del
// tablet lavora sul thread principale, quindi niente lavoro pesante per fotogramma).
import * as api from "./api.js";
import { Lettore, tracceDaCanzone } from "./lettore.js";
import { indiceRiga, indiceParola, passoVelocita, prossimoDownbeat } from "./tempo.js";
import { creaMixer } from "./mixer.js";
import { diagrammaUkulele } from "./ukulele-svg.js";
import { creaSchermoAcceso } from "./schermo.js";

const STRUMENTI = [
  ["concert", "Concert"], ["sib", "Si♭"], ["mib", "Mi♭"], ["ukulele", "Ukulele"],
];
const NOMI_VECCHI = { base: "Base", voce: "Voce" };
const ANTICIPO_CONTEGGIO = 0.1; // s tra il tocco e il primo click
const SALTO = 5;

// --- funzioni pure

const senzaN = (s) => (s && s !== "N" ? String(s) : "");

// Riga della vista -> struttura senza DOM, da mettere nella pagina con textContent.
// { strumentale: true, testo: "| C | G |", blocchi: [] } per le righe di soli accordi,
// altrimenti { strumentale: false, blocchi: [{ accordo, testo }] } (accordo "" se manca).
export function htmlRiga(riga) {
  const simboli = ((riga && riga.strumentale) || []).map(senzaN).filter(Boolean);
  if (simboli.length) return { strumentale: true, testo: `| ${simboli.join(" | ")} |`, blocchi: [] };
  const parole = (riga && riga.parole) || [];
  return {
    strumentale: false,
    blocchi: parole.map((p) => ({ accordo: senzaN(p.accordo), testo: String(p.testo ?? "") })),
  };
}

// Simbolo dell'accordo che suona a t (null nei buchi) e del prossimo accordo diverso.
export function accordoCorrenteESuccessivo(accordi, t) {
  let lo = 0, hi = accordi.length - 1, k = -1;
  while (lo <= hi) {
    const m = (lo + hi) >> 1;
    if (accordi[m].inizio <= t) { k = m; lo = m + 1; } else hi = m - 1;
  }
  const corrente = k >= 0 && t < accordi[k].fine ? accordi[k].simbolo : null;
  let successivo = null;
  for (let i = k + 1; i < accordi.length; i++) {
    if (accordi[i].simbolo !== corrente) { successivo = accordi[i].simbolo; break; }
  }
  return { corrente, successivo };
}

// 65.4 -> "1:05"
export function testoTempo(s) {
  const n = Number.isFinite(s) && s > 0 ? Math.floor(s) : 0;
  return `${Math.floor(n / 60)}:${String(n % 60).padStart(2, "0")}`;
}

// Punto di partenza del conteggio: il primo downbeat da t. Con il loop A–B attivo
// la partenza resta dentro A–B: se il downbeat cade fuori, il primo da A; se dentro
// A–B non c'è nessun downbeat, A stesso.
function partenzaConteggio(downbeats, t, loop) {
  const d = prossimoDownbeat(downbeats, t);
  if (!loop || (t >= loop.a && d < loop.b)) return d;
  const da = prossimoDownbeat(downbeats, loop.a);
  return da < loop.b ? da : loop.a;
}

// Conteggio d'attacco in tempo del contesto audio. `ora` = ctx.currentTime,
// v = velocità, latenza = ritardo dell'uscita (i click si sentono insieme all'audio),
// loop = { a, b } o null. I click sono `metro` tempi, l'ultimo 60/bpm prima della partenza.
// -> { partenza (s della canzone), clic: [{ quando, forte }], avvio (istante del contesto) } o null.
export function pianoConteggio(ritmo, t, v, ora, latenza = 0, loop = null) {
  const bpm = ritmo && ritmo.bpm;
  if (!(bpm > 0)) return null;
  const n = ritmo.metro > 0 ? ritmo.metro : 4;
  const passo = 60 / bpm;
  const partenza = partenzaConteggio(ritmo.downbeats, t, loop);
  const battute = [];
  for (let i = n; i >= 1; i--) battute.push(partenza - i * passo);
  const t0 = ora + ANTICIPO_CONTEGGIO, c0 = battute[0];
  return {
    partenza,
    clic: battute.map((c, i) => ({ quando: t0 + (c - c0) / v + latenza, forte: i === 0 })),
    avvio: t0 + (partenza - c0) / v,
  };
}

// --- vista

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

function leggi(chiave, predefinito) {
  try { return localStorage.getItem(chiave) ?? predefinito; } catch { return predefinito; }
}
function ricorda(chiave, valore) {
  try { localStorage.setItem(chiave, valore); } catch { /* memoria non disponibile */ }
}

// Mostra la canzone `id`. Ritorna la funzione che chiude la vista.
export function mostraSuona(contenitore, id) {
  let vivo = true;
  let song = null, vista = null, pronto = false;
  let strumento = leggi("leggio.strumento", "concert");
  if (!STRUMENTI.some(([k]) => k === strumento)) strumento = "concert";
  let doremi = leggi("leggio.doremi", "0") === "1";
  let conteggio = leggi("leggio.conteggio", "0") === "1";
  let richiestaVista = 0;
  let mixer = null;
  let puntoA = null;
  let raf = 0;
  let erroreAudio = false;

  const lettore = new Lettore();
  const schermo = creaSchermoAcceso();

  contenitore.innerHTML = "";
  contenitore.classList.add("vista-suona");
  const radice = el("div", "suona");

  // Barra in alto
  const barra = el("header", "barra");
  const indietro = el("a", "tasto indietro", "‹");
  indietro.href = "#/";
  indietro.setAttribute("aria-label", "Torna alla libreria");
  const titolo = el("h1", "titolo", "…");
  const scelta = el("div", "scelta");
  const tastiStrumento = STRUMENTI.map(([k, nome]) => {
    const b = tasto(nome);
    b.dataset.strumento = k;
    premuto(b, k === strumento);
    b.addEventListener("click", () => {
      if (strumento === k) return;
      strumento = k;
      ricorda("leggio.strumento", k);
      for (const x of tastiStrumento) premuto(x, x === b);
      caricaVista();
    });
    scelta.append(b);
    return b;
  });
  const tDoremi = tasto("Do-Re-Mi", "doremi");
  premuto(tDoremi, doremi);
  tDoremi.addEventListener("click", () => {
    doremi = !doremi;
    ricorda("leggio.doremi", doremi ? "1" : "0");
    premuto(tDoremi, doremi);
    caricaVista();
  });
  const tMixer = tasto("Mixer", "apri-mixer");
  premuto(tMixer, false);
  tMixer.disabled = true;
  barra.append(indietro, titolo, scelta, tDoremi, tMixer);

  // Testo e riquadri
  const corpo = el("div", "corpo");
  const testo = el("div", "testo");
  const righeBox = el("div", "righe");
  const stato = el("p", "stato", "Caricamento…");
  righeBox.append(stato);
  testo.append(righeBox);
  const ukulele = el("aside", "ukulele");
  ukulele.hidden = true;
  corpo.append(testo, ukulele);

  // Comandi in basso
  const comandi = el("footer", "comandi");
  const avviso = el("p", "avviso");
  avviso.hidden = true;
  const riga1 = el("div", "avanzamento");
  const posizione = el("span", "posizione", "0:00 / 0:00");
  const barraTempo = el("div", "barra-tempo");
  barraTempo.setAttribute("role", "slider");
  barraTempo.setAttribute("aria-label", "Posizione nella canzone");
  const zonaLoop = el("div", "zona-loop");
  zonaLoop.hidden = true;
  const riempimento = el("div", "riempimento");
  barraTempo.append(zonaLoop, riempimento);
  const notaIntonazione = el("span", "nota", "A velocità ridotta l'intonazione può cambiare");
  notaIntonazione.hidden = true;
  riga1.append(posizione, barraTempo);

  const tasti = el("div", "tasti");
  const tIndietro = tasto("−5 s", "", "Indietro di 5 secondi");
  const tPlay = tasto("▶︎", "primario play", "Suona");
  const tAvanti = tasto("+5 s", "", "Avanti di 5 secondi");
  const tPiano = tasto("−", "", "Più lento");
  const velocita = el("span", "velocita", "100%");
  const tVeloce = tasto("+", "", "Più veloce");
  const tA = tasto("A", "", "Inizio del loop");
  const tB = tasto("B", "", "Fine del loop");
  const tX = tasto("✕", "", "Togli il loop");
  const tConteggio = tasto("Conteggio", "conteggio", "Conteggio d'attacco");
  premuto(tConteggio, conteggio);
  const gruppo = (...x) => { const g = el("div", "gruppo"); g.append(...x); return g; };
  tasti.append(
    gruppo(tIndietro, tPlay, tAvanti),
    gruppo(tPiano, velocita, tVeloce),
    gruppo(tA, tB, tX),
    gruppo(tConteggio),
  );
  for (const b of [tIndietro, tPlay, tAvanti, tA, tB, tX]) b.disabled = true;
  comandi.append(riga1, tasti, notaIntonazione);

  radice.append(barra, avviso, corpo, comandi);
  contenitore.append(radice);

  const mostraErrore = (e) => { avviso.textContent = e.message; avviso.hidden = false; };

  // --- testo

  let righeEl = [], paroleEl = [];
  let iRiga = -1, iParola = -1, centraSubito = true;
  let ukMostrato = null;

  function disegnaTesto() {
    righeBox.textContent = "";
    righeEl = [];
    paroleEl = [];
    for (const riga of vista.righe) {
      const r = htmlRiga(riga);
      const d = el("div", "riga");
      const parole = [];
      if (r.strumentale) {
        d.classList.add("strumentale");
        d.append(el("span", "giro", r.testo));
      } else {
        // parole allineate in basso: una parola senza accordo non ha la riga
        // dell'accordo, così una riga andata a capo senza accordi non lascia buchi
        for (const b of r.blocchi) {
          const w = el("span", "parola");
          if (b.accordo) w.append(el("span", "accordo", b.accordo));
          w.append(el("span", "sillaba", b.testo));
          d.append(w);
          parole.push(w);
        }
      }
      righeBox.append(d);
      righeEl.push(d);
      paroleEl.push(parole);
    }
    if (!vista.righe.length) righeBox.append(el("p", "stato", "Nessun testo per questa canzone"));
    iRiga = -1;
    iParola = -1;
    centraSubito = true;
    ukMostrato = null;
    ukulele.hidden = vista.strumento !== "ukulele";
    corpo.classList.toggle("con-ukulele", !ukulele.hidden);
  }

  function centra(riga, subito) {
    const top = riga.offsetTop - (testo.clientHeight - riga.offsetHeight) / 2;
    testo.scrollTo({ top: Math.max(0, top), behavior: subito ? "auto" : "smooth" });
  }

  // le righe vicine alla corrente: con poca altezza si vedono solo queste tre
  function segnaVicine(i, si) {
    if (righeEl[i - 1]) righeEl[i - 1].classList.toggle("prima", si);
    if (righeEl[i + 1]) righeEl[i + 1].classList.toggle("dopo", si);
  }

  // karaoke: le parole già cantate e quella corrente si accendono
  function segnaParole(parole, j) {
    for (let k = 0; k < parole.length; k++) {
      parole[k].classList.toggle("cantata", k < j);
      parole[k].classList.toggle("corrente", k === j);
    }
  }

  function aggiornaTesto(t) {
    const i = indiceRiga(vista.righe, t);
    if (i !== iRiga) {
      if (righeEl[iRiga]) righeEl[iRiga].classList.remove("corrente");
      segnaParole(paroleEl[iRiga] || [], -1);
      segnaVicine(iRiga, false);
      iRiga = i;
      iParola = -1;
      segnaVicine(i, true);
      if (righeEl[i]) {
        righeEl[i].classList.add("corrente");
        centra(righeEl[i], centraSubito);
      } else {
        testo.scrollTo({ top: 0, behavior: centraSubito ? "auto" : "smooth" });
      }
      centraSubito = false;
    }
    const j = i >= 0 ? indiceParola(vista.righe[i], t) : -1;
    if (j !== iParola) {
      iParola = j;
      segnaParole(paroleEl[iRiga] || [], j);
    }
  }

  function aggiornaUkulele(t) {
    if (ukulele.hidden) return;
    const { corrente, successivo } = accordoCorrenteESuccessivo(vista.accordi, t);
    const chiave = `${corrente}\u0000${successivo}`;
    if (chiave === ukMostrato) return;
    ukMostrato = chiave;
    const forme = vista.ukulele || {};
    const ora = diagrammaUkulele(corrente, forme[corrente], "Ora");
    const poi = diagrammaUkulele(successivo, forme[successivo], "Poi");
    poi.classList.add("poi");
    ukulele.replaceChildren(ora, poi);
  }

  async function caricaVista() {
    const n = ++richiestaVista;
    try {
      const v = await api.vista(id, strumento, doremi);
      if (!vivo || n !== richiestaVista) return;
      vista = v;
      if (!erroreAudio) avviso.hidden = true; // l'errore dell'audio resta visibile
      disegnaTesto();
    } catch (e) {
      if (vivo && n === richiestaVista) {
        mostraErrore(e);
        if (!vista) stato.textContent = "";
      }
    }
  }

  // --- comandi

  let secondoMostrato = -1, durataMostrata = -1, fracMostrata = -1, suonaMostrato = null;
  let anteprima = null; // frazione mentre si trascina sulla barra

  const durata = () => lettore.durata || (song && song.durata) || 0;

  function aggiornaComandi(t) {
    const d = durata();
    const s = Math.floor(t);
    if (s !== secondoMostrato || d !== durataMostrata) {
      secondoMostrato = s;
      durataMostrata = d;
      posizione.textContent = `${testoTempo(t)} / ${testoTempo(d)}`;
    }
    const frac = anteprima ?? (d > 0 ? Math.min(1, t / d) : 0);
    if (Math.abs(frac - fracMostrata) > 0.0005) {
      fracMostrata = frac;
      riempimento.style.transform = `scaleX(${frac})`;
    }
    const suona = lettore.inRiproduzione;
    if (suona !== suonaMostrato) {
      suonaMostrato = suona;
      tPlay.textContent = suona ? "⏸" : "▶︎";
      tPlay.setAttribute("aria-label", suona ? "Pausa" : "Suona");
    }
  }

  function aggiornaLoop() {
    const lp = lettore.loopAttuale;
    tA.classList.toggle("attivo", puntoA !== null);
    tB.classList.toggle("attivo", !!lp);
    const d = durata();
    const a = lp ? lp.a : puntoA;
    zonaLoop.hidden = a === null || !(d > 0);
    if (!zonaLoop.hidden) {
      zonaLoop.style.left = `${(a / d) * 100}%`;
      zonaLoop.style.width = lp ? `${((lp.b - lp.a) / d) * 100}%` : "3px";
    }
  }

  function aggiornaVelocita() {
    const v = lettore.velocitaAttuale;
    velocita.textContent = `${Math.round(v * 100)}%`;
    tPiano.disabled = v <= 0.5;
    tVeloce.disabled = v >= 1;
    notaIntonazione.hidden = !(pronto && v < 1 && !lettore.intonazioneCorretta);
  }

  async function premiPlay() {
    if (!pronto) return;
    schermo.attiva(); // nel gesto: serve al video muto
    if (lettore.inRiproduzione) {
      lettore.pausa();
      lettore.annullaClic();
      return;
    }
    const ctx = lettore.ctx;
    if (conteggio && song && song.ritmo) {
      if (ctx.state === "suspended") { try { await ctx.resume(); } catch { /* si prova lo stesso */ } }
      if (!vivo || lettore.inRiproduzione) return;
      let t = lettore.tempo;
      if (t >= durata() - 0.05) t = 0;
      const piano = pianoConteggio(song.ritmo, t, lettore.velocitaAttuale, ctx.currentTime,
        lettore.latenzaUscita, lettore.loopAttuale);
      if (piano && piano.partenza < durata()) {
        lettore.vaiA(piano.partenza);
        for (const c of piano.clic) lettore.clic(c.quando, c.forte);
        lettore.play(piano.avvio);
        return;
      }
    }
    lettore.play();
  }

  function vaiA(t) {
    lettore.annullaClic();
    lettore.vaiA(t);
  }

  tPlay.addEventListener("click", premiPlay);
  tIndietro.addEventListener("click", () => { lettore.annullaClic(); lettore.salta(-SALTO); });
  tAvanti.addEventListener("click", () => { lettore.annullaClic(); lettore.salta(SALTO); });
  const cambiaVelocita = (delta) => {
    lettore.annullaClic();
    lettore.velocita(passoVelocita(lettore.velocitaAttuale, delta));
    aggiornaVelocita();
  };
  tPiano.addEventListener("click", () => cambiaVelocita(-1));
  tVeloce.addEventListener("click", () => cambiaVelocita(1));
  tA.addEventListener("click", () => {
    if (lettore.loopAttuale) { lettore.annullaClic(); lettore.togliLoop(); }
    puntoA = lettore.tempo;
    aggiornaLoop();
  });
  tB.addEventListener("click", () => {
    const t = lettore.tempo;
    if (puntoA === null || t <= puntoA + 0.5) return;
    lettore.annullaClic();
    lettore.loop(puntoA, t);
    aggiornaLoop();
  });
  tX.addEventListener("click", () => {
    lettore.annullaClic();
    lettore.togliLoop();
    puntoA = null;
    aggiornaLoop();
  });
  tConteggio.addEventListener("click", () => {
    conteggio = !conteggio;
    ricorda("leggio.conteggio", conteggio ? "1" : "0");
    premuto(tConteggio, conteggio);
  });

  // barra di avanzamento: si tocca o si trascina, si salta quando si alza il dito
  const frazione = (e) => {
    const r = barraTempo.getBoundingClientRect();
    return Math.min(1, Math.max(0, (e.clientX - r.left) / r.width));
  };
  barraTempo.addEventListener("pointerdown", (e) => {
    if (!pronto) return;
    barraTempo.setPointerCapture(e.pointerId);
    anteprima = frazione(e);
  });
  barraTempo.addEventListener("pointermove", (e) => { if (anteprima !== null) anteprima = frazione(e); });
  barraTempo.addEventListener("pointerup", (e) => {
    if (anteprima === null) return;
    anteprima = null;
    vaiA(frazione(e) * durata());
  });
  barraTempo.addEventListener("pointercancel", () => { anteprima = null; });

  // pedale o tastiera: spazio = suona/pausa, frecce = ±5 s
  function suTasto(e) {
    if (e.target instanceof HTMLInputElement || e.target instanceof HTMLTextAreaElement) return;
    if (e.key === " " || e.key === "PageDown") { e.preventDefault(); premiPlay(); }
    else if (e.key === "ArrowLeft") { e.preventDefault(); lettore.annullaClic(); lettore.salta(-SALTO); }
    else if (e.key === "ArrowRight") { e.preventDefault(); lettore.annullaClic(); lettore.salta(SALTO); }
  }
  // lo spazio su un tasto con il fuoco lo premerebbe una seconda volta (al rilascio)
  const suRilascio = (e) => { if (e.key === " " && e.target instanceof HTMLButtonElement) e.preventDefault(); };
  document.addEventListener("keydown", suTasto);
  document.addEventListener("keyup", suRilascio);

  // il mixer sta accanto al testo (sul telefono sopra): le righe vanno a capo
  // in un altro modo, quindi la riga corrente va centrata di nuovo
  function mostraMixer(si) {
    if (!mixer) return;
    mixer.elemento.hidden = !si;
    premuto(tMixer, si);
    corpo.classList.toggle("con-mixer", si);
    requestAnimationFrame(() => { if (vivo && righeEl[iRiga]) centra(righeEl[iRiga], true); });
  }
  tMixer.addEventListener("click", () => { if (mixer) mostraMixer(mixer.elemento.hidden); });

  function preparaMixer() {
    const nomi = Object.fromEntries((song.tracce || []).map((t) => [t.id, t.nome]));
    const tracce = tracceDaCanzone(song).map((t) => ({
      id: t.id, volume: t.volume, nome: nomi[t.id] || NOMI_VECCHI[t.id] || t.id,
    }));
    mixer = creaMixer(lettore, tracce, (volumi) => {
      api.salvaMixer(id, volumi).catch((e) => { if (vivo) mostraErrore(e); });
    });
    mixer.elemento.hidden = true;
    const titoloMixer = mixer.elemento.querySelector("h2");
    const testa = el("div", "testa-mixer");
    const chiudiMixer = tasto("✕", "chiudi-mixer", "Chiudi il mixer");
    chiudiMixer.addEventListener("click", () => mostraMixer(false));
    titoloMixer.replaceWith(testa);
    testa.append(titoloMixer, chiudiMixer);
    corpo.append(mixer.elemento);
    tMixer.disabled = false;
  }

  // --- avvio

  function fotogramma() {
    raf = requestAnimationFrame(fotogramma);
    const t = lettore.tempo;
    if (vista) {
      aggiornaTesto(t);
      aggiornaUkulele(t);
    }
    aggiornaComandi(t);
  }

  (async () => {
    try {
      song = await api.canzone(id);
      if (!vivo) return;
      titolo.textContent = song.titolo || "Senza titolo";
      document.title = `${song.titolo || "Leggio"} · Leggio`;
      caricaVista();
      await lettore.carica(tracceDaCanzone(song));
      if (!vivo) return;
      pronto = true;
      preparaMixer();
      for (const b of [tIndietro, tPlay, tAvanti, tA, tB, tX]) b.disabled = false;
      aggiornaVelocita();
    } catch (e) {
      if (vivo) {
        erroreAudio = true;
        mostraErrore(e);
        if (!vista) stato.textContent = "";
      }
    }
  })();
  aggiornaVelocita();
  raf = requestAnimationFrame(fotogramma);

  return () => {
    vivo = false;
    cancelAnimationFrame(raf);
    document.removeEventListener("keydown", suTasto);
    document.removeEventListener("keyup", suRilascio);
    if (mixer) mixer.chiudi(); // salva subito un cambio in sospeso
    lettore.chiudi();
    schermo.disattiva();
    contenitore.classList.remove("vista-suona");
    document.title = "Leggio";
  };
}
