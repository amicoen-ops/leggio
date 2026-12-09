// Spartito della melodia con OpenSheetMusicDisplay (OSMD) e un cursore che segue l'audio.
//
// Il MusicXML arriva dal server già trasportato; i tempi delle misure (in secondi,
// nello stesso ordine delle misure del MusicXML, levare compreso) da
// GET /api/canzoni/{id}/spartito/battute. Il cursore si muove solo quando cambia la
// fermata (la nota o la pausa sotto il cursore): a ogni fotogramma `aggiorna(t)` fa
// una ricerca binaria e un confronto, niente DOM.
//
// OSMD è un file UMD (www/vendor/opensheetmusicdisplay/): non si può importare come
// modulo ES, quindi si carica una volta con un <script> classico, che definisce
// window.opensheetmusicdisplay.

const URL_OSMD = new URL("../vendor/opensheetmusicdisplay/opensheetmusicdisplay.min.js", import.meta.url);

const COLORE_MUSICA = "#e8edf3";
const COLORE_ACCORDI = "#ffd21e";
const COLORE_CURSORE = "#33e1ff";
const ZOOM_PREDEFINITO = 1.4; // grande: leggibile a un metro sul tablet
const ZOOM_MIN = 0.5;
const ZOOM_MAX = 3;
const ALTO = 0.12;       // il sistema corrente sta a questa frazione dell'altezza visibile
const EPS = 1e-6;        // in quarti: una nota che comincia ora è già cominciata
const ATTESA_RIDIMENSIONA = 250; // ms: tanti ridimensionamenti di fila danno un solo disegno

// --- funzioni pure

// Misura al tempo t (secondi): { indice, frazione } con inizio ≤ t < fine e la
// frazione trascorsa della misura (0..1). Prima della prima misura { 0, 0 }, dopo
// l'ultima l'ultima misura con frazione 1. Nessuna misura: null.
export function posizioneBattuta(battute, t) {
  if (!battute || !battute.length) return null;
  if (t < battute[0].inizio) return { indice: 0, frazione: 0 };
  const ultima = battute.length - 1;
  if (t >= battute[ultima].fine) return { indice: ultima, frazione: 1 };
  let lo = 0, hi = ultima; // ultima misura con inizio ≤ t
  while (lo < hi) {
    const m = (lo + hi + 1) >> 1;
    if (battute[m].inizio <= t) lo = m; else hi = m - 1;
  }
  const b = battute[lo];
  const durata = b.fine - b.inizio;
  const frazione = durata > 0 ? Math.min(1, Math.max(0, (t - b.inizio) / durata)) : 0;
  return { indice: lo, frazione };
}

// Indice dell'ultima nota della misura che è già cominciata: tempiNote in quarti
// dall'inizio della misura, in ordine. Nessuna nota cominciata (o nessuna nota): 0.
export function indiceNotaInBattuta(tempiNote, frazione, quarti) {
  const ora = frazione * quarti + EPS;
  let k = 0;
  for (let i = 0; i < tempiNote.length; i++) {
    if (tempiNote[i] <= ora) k = i; else break;
  }
  return k;
}

// Quante fermate ci sono prima di ogni misura: prefissi[m] = somma delle fermate
// delle misure 0..m-1. Si calcola una volta al caricamento.
export function prefissiFermate(fermate) {
  const prefissi = [];
  let somma = 0;
  for (const f of fermate) {
    prefissi.push(somma);
    somma += f.length;
  }
  return prefissi;
}

// Fermata del cursore (contando dall'inizio dello spartito) al tempo t.
// `fermate[m]` sono i tempi in quarti delle fermate della misura m, nell'ordine in
// cui il cursore le visita; m è l'indice nella lista delle battute (il levare è 0).
// `prefissi` (facoltativo) = prefissiFermate(fermate), per non risommare a ogni fotogramma.
// Una misura senza fermate tiene l'ultima fermata prima. Nessuna misura: null.
export function indiceFermata(fermate, battute, t, prefissi = null) {
  const pos = posizioneBattuta(battute, t);
  if (!pos) return null;
  let prima = 0;
  if (prefissi && pos.indice < prefissi.length) {
    prima = prefissi[pos.indice];
  } else {
    for (let m = 0; m < pos.indice && m < fermate.length; m++) prima += fermate[m].length;
  }
  const qui = fermate[pos.indice] || [];
  if (!qui.length) return Math.max(0, prima - 1);
  return prima + indiceNotaInBattuta(qui, pos.frazione, battute[pos.indice].quarti);
}

// Il foglio va ridisegnato? Solo se la larghezza è cambiata davvero rispetto
// all'ultimo disegno (o non c'è ancora un disegno). Larghezza 0 = fuori dalla pagina.
export function serveRidisegno(larghezza, larghezzaDisegno) {
  if (!(larghezza > 0)) return false;
  return larghezzaDisegno === null || Math.abs(larghezza - larghezzaDisegno) >= 1;
}

// --- OSMD

let promessaOsmd = null;

export function caricaOsmd() {
  if (globalThis.opensheetmusicdisplay) return Promise.resolve(globalThis.opensheetmusicdisplay);
  if (!promessaOsmd) {
    promessaOsmd = new Promise((risolvi, rifiuta) => {
      const s = document.createElement("script");
      s.src = URL_OSMD.href;
      s.onload = () => risolvi(globalThis.opensheetmusicdisplay);
      s.onerror = () => {
        promessaOsmd = null;
        s.remove();
        rifiuta(new Error("Impossibile caricare il disegno dello spartito"));
      };
      document.head.append(s);
    });
  }
  return promessaOsmd;
}

// Ogni disegno di OSMD blocca il thread principale (da mezzo secondo a qualche
// secondo su un tablet), e sul tablet in HTTP lì lavora anche il correttore
// d'intonazione: si ridisegna solo quando si vede e quando serve davvero.
// Niente autoResize di OSMD: la larghezza la guarda un ResizeObserver nostro,
// che aspetta la fine dei ridimensionamenti e non fa niente se il foglio è nascosto.
export class Spartito {
  // `orologio` (facoltativo): () => tempo del lettore, per rimettere il cursore
  // al tempo giusto subito dopo un disegno (che può durare anche un secondo).
  constructor(contenitore, { orologio = null } = {}) {
    this.contenitore = contenitore; // l'elemento che scorre
    this.foglio = document.createElement("div");
    this.foglio.className = "spartito-foglio";
    contenitore.append(this.foglio);
    this.osmd = null;
    this.battute = [];
    this.fermate = [];        // tempi in quarti delle fermate, per misura
    this.prefissi = [];       // fermate prima di ogni misura (prefissiFermate)
    this.corrente = -1;       // fermata sotto il cursore
    this.ultimoT = null;
    this.alto = null;         // posizione del cursore dell'ultimo scorrimento
    this.subito = false;      // il prossimo scorrimento senza animazione
    this.livello = ZOOM_PREDEFINITO;
    this.parole = true;       // sillabe sotto le note (drawLyrics di OSMD)
    this.chiuso = false;
    this.generazione = 0;     // un carica() più nuovo annulla quelli prima
    this.orologio = orologio;
    this.visibile = true;     // con «Testo» il foglio è nascosto: niente disegni
    this.sporco = false;      // zoom o parole cambiati mentre era nascosto
    this.larghezzaDisegno = null;
    this.timerDisegno = 0;
    this.inArrivo = false;    // sta arrivando un altro MusicXML: il foglio di ora non si ridisegna
    this.osservatore = null;
    if (typeof ResizeObserver === "function") {
      this.osservatore = new ResizeObserver(() => this.suRidimensiona());
      this.osservatore.observe(contenitore);
    }
  }

  get pronto() {
    return !!this.osmd && this.fermate.length > 0;
  }

  // Disegna il MusicXML (testo) con i tempi delle misure. Si può richiamare per
  // cambiare strumento: il cursore torna al tempo dell'ultimo aggiorna().
  async carica(xml, battute) {
    const gen = ++this.generazione;
    const libreria = await caricaOsmd();
    if (this.chiuso || gen !== this.generazione) return;
    this.distruggiOsmd();
    this.inArrivo = false;
    this.battute = battute || [];
    const osmd = new libreria.OpenSheetMusicDisplay(this.foglio, {
      backend: "svg",
      autoResize: false, // vedi suRidimensiona
      followCursor: false,
      drawTitle: false,
      drawSubtitle: false,
      drawComposer: false,
      drawLyricist: false,
      drawCredits: false,
      drawPartNames: false,
      drawLyrics: this.parole,
      drawMeasureNumbers: true,
      drawMeasureNumbersOnlyAtSystemStart: true,
      defaultColorMusic: COLORE_MUSICA,
      defaultColorLabel: COLORE_MUSICA,
      defaultColorTitle: COLORE_MUSICA,
      cursorsOptions: [{ type: 0, color: COLORE_CURSORE, alpha: 0.5, follow: false }],
      onRender: () => this.dopoDisegno(),
    });
    osmd.EngravingRules.DefaultColorChordSymbol = COLORE_ACCORDI; // prima di load: i simboli si creano lì
    this.osmd = osmd;
    try {
      await osmd.load(xml);
    } catch (e) {
      // annullato da chiudi() o da un carica() più nuovo: l'istanza l'hanno già distrutta loro
      if (this.chiuso || gen !== this.generazione) return;
      this.distruggiOsmd(); // niente OSMD a metà
      throw e;
    }
    if (this.chiuso || gen !== this.generazione) return;
    osmd.Zoom = this.livello;
    osmd.EngravingRules.RenderLyrics = this.parole; // mostraParole() durante il caricamento
    this.disegna();
    this.fermate = this.leggiFermate();
    this.prefissi = prefissiFermate(this.fermate);
    osmd.cursor.show();
    this.corrente = 0;
    this.foglio.dataset.fermata = "0";
    this.foglio.dataset.misura = "0";
    this.alto = null;
    this.subito = true; // dopo un caricamento si va subito al cursore, senza scorrere
    const t = this.orologio ? this.orologio() : this.ultimoT;
    if (t !== null) this.aggiorna(t);
    this.scorri(); // anche se il cursore resta sulla prima fermata
  }

  // Tempi (in quarti dall'inizio misura) di ogni fermata del cursore, per misura.
  leggiFermate() {
    const cursore = this.osmd.cursor;
    const fermate = this.battute.map(() => []);
    cursore.resetIterator();
    const it = cursore.Iterator;
    while (!it.EndReached) {
      const m = it.CurrentMeasureIndex;
      if (fermate[m]) fermate[m].push(it.CurrentRelativeInMeasureTimestamp.RealValue * 4);
      it.moveToNextVisibleVoiceEntry(false);
    }
    cursore.resetIterator();
    return fermate;
  }

  // Muove il cursore al tempo t (secondi); tocca il DOM solo se cambia la fermata.
  aggiorna(t) {
    this.ultimoT = t;
    if (!this.pronto) return;
    const k = indiceFermata(this.fermate, this.battute, t, this.prefissi);
    if (k === null || k === this.corrente) return;
    const cursore = this.osmd.cursor;
    let passi = k - this.corrente;
    if (passi < 0) { // indietro: si riparte dall'inizio
      cursore.resetIterator();
      passi = k;
    }
    const it = cursore.Iterator;
    for (let i = 0; i < passi && !it.EndReached; i++) it.moveToNextVisibleVoiceEntry(false);
    this.corrente = k;
    this.foglio.dataset.fermata = String(k); // per le prove nel browser
    this.foglio.dataset.misura = String(posizioneBattuta(this.battute, t).indice);
    cursore.update();
    this.scorri();
  }

  // Porta il sistema del cursore nella parte alta, solo se il cursore ha cambiato riga.
  scorri() {
    const el = this.osmd && this.osmd.cursor && this.osmd.cursor.cursorElement;
    if (!el || el.style.display === "none") return;
    const c = this.contenitore;
    const y = el.getBoundingClientRect().top - c.getBoundingClientRect().top + c.scrollTop;
    if (this.alto !== null && Math.abs(y - this.alto) < 1) return;
    this.alto = y;
    c.scrollTo({ top: Math.max(0, y - c.clientHeight * ALTO), behavior: this.subito ? "auto" : "smooth" });
    this.subito = false;
  }

  dopoDisegno() {
    // dopo un nuovo disegno (zoom, larghezza cambiata) il cursore va rimesso a posto,
    // al tempo di adesso: il disegno può aver tenuto fermo tutto per un po'
    if (!this.pronto) return;
    this.osmd.cursor.update();
    this.alto = null;
    if (this.orologio) this.aggiorna(this.orologio());
    this.scorri();
  }

  larghezza() {
    return this.foglio.clientWidth || 0;
  }

  // L'unico posto dove si chiama osmd.render().
  disegna() {
    clearTimeout(this.timerDisegno);
    this.timerDisegno = 0;
    this.sporco = false;
    this.larghezzaDisegno = this.larghezza();
    if (this.foglio.dataset) this.foglio.dataset.disegni = String(Number(this.foglio.dataset.disegni || 0) + 1);
    this.osmd.render(); // onRender -> dopoDisegno
  }

  // Disegna fra `attesa` ms se serve ancora: un'altra richiesta prima rimanda.
  pianificaDisegno(attesa) {
    clearTimeout(this.timerDisegno);
    this.timerDisegno = setTimeout(() => {
      this.timerDisegno = 0;
      if (this.chiuso || !this.visibile || this.inArrivo || !this.pronto) return;
      if (this.sporco || serveRidisegno(this.larghezza(), this.larghezzaDisegno)) this.disegna();
    }, attesa);
  }

  // Dal ResizeObserver: se il foglio si vede e la larghezza è cambiata davvero,
  // un solo disegno alla fine dei ridimensionamenti. Nascosto: si vedrà a mostra(true).
  suRidimensiona() {
    if (this.chiuso || !this.visibile || !this.pronto) return;
    if (!serveRidisegno(this.larghezza(), this.larghezzaDisegno)) return;
    this.pianificaDisegno(ATTESA_RIDIMENSIONA);
  }

  // Il foglio si vede (Spartito, Entrambi) o no (Testo). Quando torna a vedersi
  // si ridisegna una volta, e solo se nel frattempo è cambiato qualcosa.
  mostra(si) {
    this.visibile = !!si;
    if (!this.visibile) {
      clearTimeout(this.timerDisegno);
      this.timerDisegno = 0;
      return;
    }
    this.pianificaDisegno(0);
  }

  // Ridisegna ora se si vede, altrimenti quando si vedrà (o lo farà il prossimo carica()).
  ridisegna() {
    if (this.visibile && !this.inArrivo) this.disegna();
    else this.sporco = true;
  }

  // Imposta lo zoom (1 = grandezza normale di OSMD) e ridisegna; restituisce quello usato.
  zoom(fattore) {
    const z = Number(fattore);
    if (!Number.isFinite(z)) return this.livello;
    this.livello = Math.min(ZOOM_MAX, Math.max(ZOOM_MIN, z));
    if (this.osmd && this.pronto && this.osmd.IsReadyToRender()) {
      this.osmd.Zoom = this.livello;
      this.ridisegna();
    }
    return this.livello;
  }

  // Sillabe sotto le note sì o no; se lo spartito c'è già si ridisegna (senza ricaricarlo).
  mostraParole(si) {
    si = !!si;
    if (si === this.parole) return;
    this.parole = si;
    if (this.osmd && this.pronto && this.osmd.IsReadyToRender()) {
      this.osmd.EngravingRules.RenderLyrics = si;
      this.ridisegna();
    }
  }

  distruggiOsmd() {
    clearTimeout(this.timerDisegno);
    this.timerDisegno = 0;
    if (this.osmd) this.osmd.destroy();
    this.osmd = null;
    this.fermate = [];
    this.prefissi = [];
    this.corrente = -1;
  }

  // Sta per arrivare un carica() (strumento cambiato): fino ad allora niente
  // disegni del foglio vecchio, il nuovo si disegna comunque.
  attendiCarica() {
    this.inArrivo = true;
    clearTimeout(this.timerDisegno);
    this.timerDisegno = 0;
  }

  // Toglie il foglio disegnato (per esempio se il nuovo strumento non si carica):
  // meglio niente che lo spartito di un altro strumento.
  svuota() {
    this.generazione++; // annulla un carica() in corso
    this.distruggiOsmd();
    this.larghezzaDisegno = null;
    this.sporco = false;
    this.inArrivo = false;
    delete this.foglio.dataset.fermata;
    delete this.foglio.dataset.misura;
  }

  chiudi() {
    this.chiuso = true;
    if (this.osservatore) this.osservatore.disconnect();
    this.distruggiOsmd();
    this.foglio.remove();
  }
}
