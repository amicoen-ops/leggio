// Schermata «Ascolta e suona»: microfono, accordo di adesso, giro, giri salvati.
import { NESSUNO, nomeAccordo, TRASPO_MAX, trasporta, trasportaTonalita, trasportoFacile } from "./armonia.js";
import { STILE_BASE, STILI } from "./banda.js";
import { apriCrea, preparaCrea, stileAdatto } from "./crea.js";
import { disegno, STRUMENTI } from "./disegni.js";
import { posizioneNelGiro } from "./giro.js";
import { tutte } from "./magazzino.js";
import { apriMenu, preparaMenu, silenzio } from "./menu-suoni.js";
import { inBattiti, limitaBpm, NOME_MAX, pallini, Salvati } from "./salvati.js";
import { semitoniVerso } from "./tempo.js";
import { codifica, salvaFile } from "./file-audio.js";
import { preparaLoop, suFile, Suonatore, unaVolta } from "./suonatore.js";

const leggi = (k, d) => { try { return localStorage.getItem(k) ?? d; } catch { return d; } };
const ricorda = (k, v) => { try { localStorage.setItem(k, v); } catch { /* niente memoria */ } };
const $ = (id) => document.getElementById(id);

let strumento = leggi("leggio.ascolta.strumento", "ukulele");
if (!STRUMENTI[strumento]) strumento = "ukulele";
let doremi = leggi("leggio.ascolta.doremi", "0") === "1";
let stato = vuoto();
let fissato = -1;       // giro scelto a mano (-1: segue la musica)
let traspo = 0;         // semitoni su (+) o giù (−) rispetto a quello che si sente
let brano = null;       // giro salvato aperto (null: si ascolta dal microfono)
let sentito = null;     // quello che si stava ascoltando prima di «Accompagnami»
let alterna = leggi("leggio.ascolta.alterna", "1") === "1";
let suonatore = null;   // quando il brano aperto sta suonando
const PARTI = ["batteria", "basso", "chitarra"];
let banda = { parti: { batteria: true, basso: true, chitarra: true }, battito: false, volumi: { batteria: 0.8, basso: 0.8, chitarra: 0.8, loop: 0.7 }, strumenti: {} };
try {
  const b = JSON.parse(leggi("leggio.ascolta.banda", "{}"));
  for (const x of PARTI) { if (typeof b.parti?.[x] === "boolean") banda.parti[x] = b.parti[x]; if (typeof b.strumenti?.[x] === "string") banda.strumenti[x] = b.strumenti[x]; }
  for (const x of Object.keys(banda.volumi)) if (b.volumi?.[x] >= 0 && b.volumi[x] <= 1) banda.volumi[x] = b.volumi[x];
  if (typeof b.battito === "boolean") banda.battito = b.battito;
} catch { /* impostazioni rovinate: quelle base */ }
let magazzino = [];     // loop e strumenti scaricati
const salvati = new Salvati();
let lavoratore = null, pronto = null, audio = null, flusso = null, richiesta = 0;

function vuoto() { return { ora: NESSUNO, t: 0, tonalita: null, storia: [], giri: [], attuale: -1, velocita: null }; }

function el(tag, classe, testo) {
  const e = document.createElement(tag);
  if (classe) e.className = classe;
  if (testo !== undefined) e.textContent = testo;
  return e;
}
// accordi e tonalità in `stato` restano quelli sentiti: il trasporto si applica solo qui
const nome = (a) => nomeAccordo(trasporta(a, traspo), trasportaTonalita(stato.tonalita, traspo), doremi);
const figura = (a) => disegno(strumento, trasporta(a, traspo), nome(a));

// --- disegno della pagina: ogni parte si rifà solo se è cambiata

const firme = new Map();
function seCambia(id, firma, disegna) {
  if (firme.get(id) === firma) return;
  firme.set(id, firma);
  disegna($(id));
}

function mostra() {
  const comune = `${strumento}|${doremi}|${traspo}|${JSON.stringify(stato.tonalita)}`;
  const quale = fissato >= 0 && stato.giri[fissato] ? fissato : stato.attuale, giro = stato.giri[quale] || null;
  const pos = brano ? stato.pos : giro ? posizioneNelGiro(giro, stato.t, stato.ora) : -1;
  const poi = pos >= 0 ? giro.accordi[(pos + 1) % giro.accordi.length].accordo : NESSUNO;

  seCambia("ora", `${stato.ora}|${stato.conto || 0}|${comune}`, (n) => {
    n.replaceChildren(el("div", "nome", stato.conto ? String(stato.conto) : nome(stato.ora)));
    if (stato.ora !== NESSUNO) n.append(figura(stato.ora));
  });
  seCambia("poi", `${poi}|${comune}`, (n) => {
    n.replaceChildren();
    if (poi !== NESSUNO) n.append(el("span", "piccolo", "poi"), el("strong", "", nome(poi)));
  });
  seCambia("giro", `${brano ? 0 : Math.round(stato.velocita || 0)}|${JSON.stringify(giro && giro.accordi)}|${comune}`, (n) => {
    n.replaceChildren();
    if (!giro) return;
    const durate = brano ? giro.accordi.map((s) => s.battiti) : pallini(giro, stato.velocita);
    n.style.setProperty("--colonne", String(giro.accordi.length <= 4 ? giro.accordi.length : Math.ceil(giro.accordi.length / 2)));
    for (const [i, s] of giro.accordi.entries()) {
      const c = el("div", "casella");
      c.append(el("div", "nome", nome(s.accordo)), figura(s.accordo));
      const quanto = Math.min(8, durate[i]), d = el("div", "durata");
      d.setAttribute("aria-label", `dura ${durate[i]}`);
      for (let k = 0; k < quanto; k++) d.append(el("i"));
      c.append(d); n.append(c);
    }
  });
  [...$("giro").children].forEach((c, i) => c.classList.toggle("adesso", i === pos));
  $("titolo-giro").textContent = brano ? brano.nome : giro ? (stato.giri.length > 1 ? `Giro ${quale + 1}` : "Il giro") : "Il giro";
  $("attesa").hidden = !!giro;
  $("attesa").textContent = !audio ? "Tocca «Ascolta» e fai suonare la musica vicino al telefono."
    : stato.storia.length ? "Cerco il giro: compare quando l'ho sentito almeno due volte." : "In ascolto…";
  seCambia("giri", `${alterna}|${!!brano}|${quale}|${fissato}|${JSON.stringify(stato.giri.map((g) => g.accordi.map((s) => s.accordo)))}|${comune}`, (n) => {
    n.replaceChildren();
    if (stato.giri.length < 2) return;
    if (!brano) {
      const auto = el("button", "", "Segue la musica");
      auto.type = "button"; auto.setAttribute("aria-pressed", String(fissato < 0));
      auto.onclick = () => { fissato = -1; mostra(); };
      n.append(auto);
    }
    else {
      const b = el("button", "", "Alterna");
      b.type = "button"; b.setAttribute("aria-pressed", String(alterna));
      b.onclick = () => { alterna = !alterna; ricorda("leggio.ascolta.alterna", alterna ? "1" : "0"); if (suonatore) suonatore.percorso.alterna = alterna; mostra(); };
      n.append(b);
    }
    stato.giri.forEach((g, i) => {
      const b = el("button", i === quale ? "scelto" : "", `${i + 1} · ${g.accordi.map((s) => nome(s.accordo)).join(" ")}`);
      b.type = "button"; b.setAttribute("aria-pressed", String(brano ? i === quale : fissato === i));
      b.onclick = () => {
        // mentre suona il cambio arriva alla fine del giro in corso
        if (suonatore) { suonatore.percorso.scegli(i); $("cambio").textContent = `Alla fine di questo giro passa al ${i + 1}`; }
        else if (brano) { stato = { ...stato, attuale: i }; mostra(); }
        else { fissato = i; mostra(); }
      };
      n.append(b);
    });
  });
  $("trasporto").hidden = !giro;
  $("semitoni").textContent = traspo ? `${traspo > 0 ? "+" : "−"}${Math.abs(traspo)}` : "0";
  $("semitoni").setAttribute("aria-label", `trasporto ${traspo} semitoni`);
  $("giu").disabled = traspo <= -TRASPO_MAX; $("su").disabled = traspo >= TRASPO_MAX;
  $("nota-traspo").textContent = !giro || !traspo ? ""
    : traspo < 0 && strumento === "ukulele" ? `Per suonare sopra il brano originale metti il capotasto al tasto ${-traspo}.`
      : "Tonalità diversa dal brano originale: per suonare da solo.";
  $("accompagna").hidden = !!brano || !giro;
  $("salva").hidden = brano ? !brano.bozza : !giro;
  for (const id of ["comandi", "band", "riga-loop", "volumi", "esporta", "gestione"]) $(id).hidden = !brano;
  if (brano?.bozza) $("gestione").hidden = true;
  $("apri-suoni").hidden = !brano && !!(giro || audio);
  $("apri-crea").hidden = !!(brano || giro || audio);
  if (brano) {
    $("bpm").textContent = `${brano.bpm} bpm`;
    $("bpm").setAttribute("aria-label", `${brano.bpm} battiti al minuto: tocca per ${meta() ? "dimezzare" : "raddoppiare"}`);
    $("stile").value = STILI[brano.stile] ? brano.stile : STILE_BASE;
    const loop = magazzino.filter((v) => v.tipo === "loop");
    seCambia("loop", JSON.stringify(loop.map((v) => [v.id, v.nome])), (n) => {
      n.replaceChildren(new Option("Nessuno", ""), ...loop.map((v) => new Option(v.nome, v.id)), new Option("Scarica altri…", "altri"));
    });
    $("loop").value = loop.some((v) => v.id === brano.loop) ? brano.loop : "";
    const io = strumento === "basso";
    for (const b of $("band").querySelectorAll("[data-parte]")) {
      const mio = io && b.dataset.parte === "basso";
      b.disabled = mio; b.textContent = mio ? "Basso: tu" : { batteria: "Batteria", basso: "Basso", chitarra: "Chitarra" }[b.dataset.parte];
      b.setAttribute("aria-pressed", String(!mio && banda.parti[b.dataset.parte]));
    }
    $("battito").setAttribute("aria-pressed", String(banda.battito));
  }
  mostraSalvati(!brano && !giro && !audio);
  $("storia").textContent = stato.storia.map(nome).join("  ·  ");
  $("tonalita").textContent = stato.tonalita ? `${!brano && stato.velocita && giro ? `${Math.round(stato.velocita)} bpm · ` : ""}Tonalità: ${nome(stato.tonalita.tonica + (stato.tonalita.minore ? 12 : 0))}` : "";
}

function mostraSalvati(si) {
  const lista = si ? salvati.elenco() : [];
  $("salvati").hidden = !lista.length;
  seCambia("elenco", `${JSON.stringify(lista)}|${doremi}`, (n) => {
    n.replaceChildren(...lista.map((b) => {
      const v = el("button", "voce");
      v.type = "button";
      v.append(el("strong", "", b.nome), el("span", "piccolo", b.giri[0].map((s) => nomeAccordo(trasporta(s.accordo, b.traspo || 0), trasportaTonalita(b.tonalita, b.traspo || 0), doremi)).join(" ")));
      v.onclick = () => apri(b);
      return v;
    }));
  });
}

// --- giri salvati

function apri(b, quale = 0) {
  if (audio || $("tasto").disabled) ferma();
  avviso("");
  brano = b; fissato = -1; traspo = b.traspo || 0;
  stato = { ...vuoto(), tonalita: b.tonalita, giri: b.giri.map((g) => ({ accordi: g })), attuale: Math.min(quale, b.giri.length - 1), pos: -1 };
  tasto(); mostra();
  document.querySelector("main").scrollTop = 0;
}

// Da una bozza si torna a quello che si era sentito.
function chiudi() {
  fermaSuono();
  const prima = brano?.bozza ? sentito : null;
  brano = null; sentito = null; traspo = prima?.traspo ?? 0; fissato = prima?.fissato ?? -1; stato = prima?.stato ?? vuoto();
  tasto(); mostra();
}

// Le bozze (accompagnamento appena montato, giro creato) si salvano solo con un nome.
function memorizza() {
  if (brano.bozza) return;
  try { salvati.salva(brano); } catch (e) { avviso(e.message); }
}

// Dal giro sentito all'accompagnamento: battiti e velocità dai colpi, stile dalla velocità.
function accompagna() {
  const { giri, tonalita, velocita: sentita } = stato, visto = fissato >= 0 && giri[fissato] ? fissato : stato.attuale;
  if (!giri[visto]) return;
  if (audio || $("tasto").disabled) ferma();
  sentito = { stato, fissato, traspo };
  const pronti = giri.map((g) => inBattiti(g, sentita)), { bpm, accordi } = pronti[visto];
  monta({ tonalita, traspo, bpm, stile: stileAdatto(bpm, accordi, tonalita), loop: null, giri: pronti.map((p) => p.accordi) }, visto);
}
function monta(b, quale = 0) {
  const prima = sentito;
  apri({ nome: "Accompagnamento", bozza: true, quando: 0, traspo: 0, ...b }, quale);
  sentito = prima;
  suona();
}
const perCrea = { doremi: () => doremi, fatto({ giro, ...b }) { sentito = null; monta({ ...b, giri: [giro] }); } };

async function suona() {
  avviso("");
  const s = new Suonatore(brano.giri, stato.attuale, { bpm: brano.bpm, traspo, stile: brano.stile, battito: banda.battito, volumi: banda.volumi, parti: partiMie(), strumenti: strumentiMiei(), loop: null, alterna });
  suonatore = s;
  tasto();
  try { await rifaiLoop(); await s.avvia(); } catch (e) { if (suonatore === s) { fermaSuono(); avviso(`Il suono non parte: ${e.message}`); } return; }
  let prima = null;
  const segui = () => {
    if (suonatore !== s) return;
    const p = s.posizione();
    if (p && p !== prima) {
      prima = p;
      if (p.giro !== stato.attuale) $("cambio").textContent = "";
      stato = { ...stato, attuale: p.giro, pos: p.indice, ora: p.indice < 0 ? NESSUNO : p.accordo, conto: p.indice < 0 ? p.battito + 1 : 0 };
      mostra();
    }
    requestAnimationFrame(segui);
  };
  requestAnimationFrame(segui);
}

// --- la band

const partiMie = () => ({ ...banda.parti, basso: banda.parti.basso && strumento !== "basso" });
const strumentiMiei = () => Object.fromEntries(["basso", "chitarra"].map((p) => [p, magazzino.find((v) => v.id === banda.strumenti[p])]));

function cambiaBanda(nuovo) {
  banda = { ...banda, ...nuovo };
  ricorda("leggio.ascolta.banda", JSON.stringify(banda));
  if (suonatore) { Object.assign(suonatore.opzioni, { battito: banda.battito, volumi: banda.volumi, parti: partiMie() }); suonatore.mescola(); }
  mostra();
}

function cambiaBrano(nuovo) {
  brano = { ...brano, ...nuovo };
  memorizza();
  mostra();
}

// Il loop del brano alla velocità del brano; se intanto cambia ancora, vince l'ultima richiesta.
let giroLoop = 0;
async function rifaiLoop() {
  const s = suonatore, mio = ++giroLoop;
  if (!s || !brano) return;
  const v = brano.loop && magazzino.find((x) => x.id === brano.loop);
  if (!v) { s.opzioni.loop = null; return; }
  try {
    const l = await loopDelBrano(v);
    if (mio === giroLoop && s === suonatore) s.opzioni.loop = l;
  } catch (e) { if (mio === giroLoop) avviso(`Il loop non parte: ${e.message}`); }
}

// Un loop con una tonalità si porta in quella del giro, trasporto compreso.
function loopDelBrano(v) {
  const verso = Number.isInteger(v.tonalita) && brano.tonalita ? semitoniVerso(v.tonalita, brano.tonalita.relativa + traspo) : 0;
  return preparaLoop(v, brano.bpm, verso + (v.semitoni || 0));
}

// --- accompagnamento su file: suona come adesso (stile, parti accese, volumi, loop, trasporto)

const lungo = () => (perFile.esatto ? 120 : 240); // secondi: di più riempie la memoria del telefono
let perFile = { esatto: false, volte: 4, tipo: "audio/mpeg" }, inCorso = false, condividi = null;
const durata = (volte) => unaVolta(brano.giri, stato.attuale, alterna) * volte * 60 / brano.bpm;

function apriFile() {
  fermaSuono();
  $("nome-file").value = brano.bozza ? "Accompagnamento" : brano.nome;
  $("file-stato").textContent = ""; $("file-stato").classList.remove("errore"); condividi = null;
  mostraFile();
  $("file-audio").showModal();
}
function mostraFile() {
  while (perFile.volte > 1 && durata(perFile.volte) > lungo()) perFile.volte /= 2;
  for (const b of $("file-tipo").children) b.setAttribute("aria-pressed", String((b.dataset.esatto === "1") === perFile.esatto));
  for (const b of $("file-formato").children) b.setAttribute("aria-pressed", String(b.dataset.tipo === perFile.tipo));
  for (const b of $("file-volte").children) { const n = Number(b.textContent); b.setAttribute("aria-pressed", String(n === perFile.volte)); b.disabled = n > 1 && durata(n) > lungo(); }
  const s = Math.round(durata(perFile.volte)), parti = Object.entries(partiMie()).filter(([, x]) => x).map(([n]) => n);
  if (brano.loop && magazzino.some((v) => v.id === brano.loop)) parti.push("loop");
  $("file-dice").textContent = `Dura ${Math.floor(s / 60)}:${String(s % 60).padStart(2, "0")}. Dentro: ${parti.join(", ") || "niente, accendi almeno uno strumento"}. ${perFile.esatto ? perFile.tipo === "audio/wav" ? "Si ripete senza stacchi." : "In MP3 può restare un piccolo stacco fra una ripetizione e l'altra: per un loop è meglio WAV." : "Chiude con un accordo finale."}`;
  $("file-crea").disabled = inCorso || !parti.length; $("file-crea").textContent = inCorso ? "Un momento…" : "Crea";
  $("file-condividi").hidden = !condividi || inCorso; $("file-chiudi").disabled = inCorso;
}
async function creaFile() {
  const b = brano, { esatto, volte, tipo } = perFile, nomeFile = $("nome-file").value.trim() || "Accompagnamento", dico = (t, errore = false) => { $("file-stato").textContent = t; $("file-stato").classList.toggle("errore", errore); };
  const quale = stato.attuale, come = { bpm: b.bpm, traspo, stile: b.stile, battito: banda.battito, volumi: { ...banda.volumi }, parti: { ...partiMie() }, strumenti: strumentiMiei(), alterna };
  inCorso = true; condividi = null; mostraFile(); dico("Suono l'accompagnamento…");
  try {
    const v = b.loop && magazzino.find((x) => x.id === b.loop), loop = v ? await loopDelBrano(v) : null;
    const audioFatto = await suFile(b.giri, quale, { ...come, loop }, volte, esatto);
    const dati = await codifica(audioFatto, tipo, (q) => dico(`Preparo il file… ${Math.round(q * 100)}%`));
    const fatto = await salvaFile(nomeFile, tipo, dati);
    condividi = fatto.condividi;
    dico(`Salvato (${(dati.byteLength / 1e6).toFixed(1).replace(".", ",")} MB): ${fatto.dove}`);
  } catch (e) { dico(`Non riuscito: ${e.message}`, true); }
  inCorso = false; if (brano) mostraFile();
}
function preparaFile() {
  $("esporta").onclick = apriFile;
  $("file-volte").replaceChildren(...[1, 2, 4, 8, 16].map((n) => { const b = el("button", "", String(n)); b.type = "button"; b.onclick = () => { perFile.volte = n; mostraFile(); }; return b; }));
  for (const b of $("file-tipo").children) b.onclick = () => { perFile.esatto = b.dataset.esatto === "1"; perFile.tipo = perFile.esatto ? "audio/wav" : "audio/mpeg"; mostraFile(); };
  for (const b of $("file-formato").children) b.onclick = () => { perFile.tipo = b.dataset.tipo; mostraFile(); };
  $("file-crea").onclick = creaFile;
  $("file-audio").addEventListener("cancel", (e) => { if (inCorso) e.preventDefault(); });
  $("file-chiudi").onclick = () => $("file-audio").close();
  $("file-condividi").onclick = () => condividi?.().catch((e) => { $("file-stato").textContent = e.message; });
}

const perMenu = {
  puoiUsare: () => true,
  inUso: (v) => (v.tipo === "loop" ? brano?.loop === v.id : banda.strumenti[v.parte] === v.id),
  usa(scelta, v) {
    // senza un giro aperto se ne costruisce uno alla velocità del loop
    if (v.tipo === "loop" && !brano) { $("suoni").close(); apriCrea(perCrea, v); } else if (v.tipo === "loop") { cambiaBrano({ loop: scelta ? v.id : null }); rifaiLoop(); } else cambiaBanda({ strumenti: { ...banda.strumenti, [v.parte]: scelta ? v.id : undefined } });
  },
  cambiate(tutti) { magazzino = tutti; mostra(); },
  zitto: () => { fermaSuono(); if (audio) ferma(); },
};
async function leggiMagazzino() { try { magazzino = await tutte(); mostra(); } catch { /* niente magazzino: resta la band di base */ } }

function fermaSuono() {
  if (!suonatore) return;
  suonatore.ferma(); suonatore = null;
  $("cambio").textContent = "";
  stato = { ...stato, ora: NESSUNO, pos: -1, conto: 0 };
  tasto(); mostra();
}

function trasponi(semitoni) {
  const nuovo = Math.max(-TRASPO_MAX, Math.min(TRASPO_MAX, semitoni));
  avviso("");
  if (nuovo === traspo) return;
  traspo = nuovo;
  if (suonatore) suonatore.opzioni.traspo = traspo;
  if (brano) {
    brano = { ...brano, traspo };
    memorizza();
    if (suonatore) rifaiLoop();
  }
  mostra();
}

// Conta tutti i giri del brano: la tonalità è una sola.
function facile() { trasponi(trasportoFacile(stato.giri.flatMap((g) => g.accordi.map((s) => s.accordo)), strumento)); }

// Il ritmo si può leggere al doppio o alla metà: si corregge velocità e battiti insieme,
// così gli accordi durano uguale.
const meta = () => brano.bpm > 100 && brano.giri.every((g) => g.every((s) => s.battiti % 2 === 0));
function dimezza() {
  const k = meta() ? 0.5 : 2, bpm = Math.round(brano.bpm * k);
  if (limitaBpm(bpm) !== bpm) return;
  const suonava = !!suonatore, b = { ...brano, bpm, giri: brano.giri.map((g) => g.map((s) => ({ ...s, battiti: s.battiti * k }))) }, prima = sentito, quale = stato.attuale;
  fermaSuono(); apri(b, quale); sentito = prima; memorizza();
  if (suonava) suona();
}
let attesaLoop = 0;
function velocita(d) {
  const nuovo = limitaBpm(brano.bpm + d);
  if (nuovo === brano.bpm) return;
  brano = { ...brano, bpm: nuovo };
  if (suonatore) { suonatore.opzioni.bpm = nuovo; clearTimeout(attesaLoop); attesaLoop = setTimeout(rifaiLoop, 400); }
  memorizza();
  mostra();
}

// Finestra col nome. `fatto(nome, scelti)` può lanciare un errore da mostrare.
function chiediNome({ titolo, nome: iniziale, giri = [], esiste, fatto }) {
  const d = $("finestra"), casella = $("nome-giro"), errore = $("errore-nome");
  $("titolo-finestra").textContent = titolo;
  casella.value = iniziale; casella.maxLength = NOME_MAX; errore.textContent = "";
  let conferma = "";
  $("quali").replaceChildren(...(giri.length > 1 ? giri : []).map((g) => {
    const l = el("label", "quale"), c = el("input");
    c.type = "checkbox"; c.checked = true;
    l.append(c, el("span", "", g.accordi.map((s) => nome(s.accordo)).join(" ")));
    return l;
  }));
  d.querySelector("form").onsubmit = (e) => {
    e.preventDefault();
    const testo = casella.value.trim(), caselle = [...$("quali").querySelectorAll("input")];
    const scelti = caselle.length ? caselle.flatMap((c, i) => (c.checked ? [i] : [])) : giri.map((_, i) => i);
    if (giri.length && !scelti.length) { errore.textContent = "Scegli almeno un giro."; return; }
    if (testo && esiste?.(testo) && conferma !== testo) {
      conferma = testo;
      errore.textContent = "C'è già un giro con questo nome: tocca ancora «Salva» per sostituirlo.";
      return;
    }
    try { fatto(testo, scelti); d.close(); } catch (x) { errore.textContent = x.message; }
  };
  d.showModal();
  casella.focus(); casella.select();
}

function salva() {
  // si salva quello che si vedeva al tocco, anche se intanto la musica va avanti
  if (brano) {
    chiediNome({ titolo: "Salva il giro", nome: "", esiste: (n) => !!salvati.trova(n), fatto: (testo) => { const { bozza: _, ...puro } = brano;
      brano = salvati.salva({ ...puro, traspo, nome: testo, quando: Date.now() }); sentito = null; mostra(); } });
    return;
  }
  const { giri, tonalita, attuale, velocita: sentita } = stato, visto = fissato >= 0 ? fissato : attuale;
  chiediNome({
    titolo: "Salva il giro", nome: "", giri, esiste: (n) => !!salvati.trova(n),
    fatto: (testo, scelti) => {
      const pronti = scelti.map((i) => inBattiti(giri[i], sentita));
      const primo = Math.max(0, scelti.indexOf(visto));
      const b = salvati.salva({ nome: testo, quando: Date.now(), tonalita, traspo, bpm: pronti[primo].bpm, stile: stileAdatto(pronti[primo].bpm, pronti[primo].accordi, tonalita), giri: pronti.map((p) => p.accordi) });
      apri(b, primo);
    },
  });
}

function avviso(testo) { $("avviso").textContent = testo || ""; $("avviso").hidden = !testo; }

// --- microfono

function carica() {
  if (pronto) return pronto;
  lavoratore = new Worker(new URL("./lavoratore.js", import.meta.url), { type: "module" });
  pronto = new Promise((ok, no) => {
    lavoratore.onerror = (e) => no(new Error(e.message || "il riconoscimento non parte"));
    lavoratore.onmessage = ({ data }) => {
      if (data.tipo === "pronto") ok();
      else if (data.tipo === "errore") { no(new Error(data.testo)); avviso(`Errore nel riconoscimento: ${data.testo}`); }
      else if (data.tipo === "accordi" && audio) {
        // la lista dei giri può accorciarsi: quello fissato resta quello scelto
        const scelto = fissato >= 0 ? stato.giri[fissato] : null;
        stato = data;
        if (scelto) {
          const f = JSON.stringify(scelto.accordi.map((s) => s.accordo));
          fissato = stato.giri.findIndex((g) => JSON.stringify(g.accordi.map((s) => s.accordo)) === f);
        }
        $("livello").style.transform = `scaleX(${Math.min(1, Math.sqrt(data.volume) * 2.2).toFixed(3)})`;
        mostra();
      }
    };
  });
  pronto.catch(() => { lavoratore.terminate(); pronto = null; });
  lavoratore.postMessage({ tipo: "carica" });
  return pronto;
}

const MESSAGGI = {
  NotAllowedError: "Il microfono non è permesso. Su Android: Impostazioni › App › Leggio › Autorizzazioni › Microfono.",
  NotFoundError: "Non trovo un microfono.",
  NotReadableError: "Il microfono è occupato da un'altra app: chiudila e riprova.",
};

async function ascolta() {
  const mia = ++richiesta;
  avviso("");
  $("tasto").disabled = true; $("tasto").textContent = "Un momento…";
  let nuovo = null, ctx = null;
  try {
    if (!navigator.mediaDevices?.getUserMedia) throw new Error("Qui il microfono non si può usare: serve l'app Leggio.");
    // il telefono «pulisce» l'audio per le telefonate: per la musica va spento tutto
    nuovo = await navigator.mediaDevices.getUserMedia({ audio: { echoCancellation: false, noiseSuppression: false, autoGainControl: false, channelCount: 1 } });
    await carica();
    ctx = new AudioContext();
    await ctx.audioWorklet.addModule(new URL("./microfono-worklet.js", import.meta.url));
    await ctx.resume();
    if (mia !== richiesta) throw null; // fermato nel frattempo
    const nodo = new AudioWorkletNode(ctx, "microfono", { numberOfInputs: 1, numberOfOutputs: 1 });
    const canale = new MessageChannel();
    nodo.port.postMessage(canale.port1, [canale.port1]);
    lavoratore.postMessage({ tipo: "ascolta", porta: canale.port2, frequenza: ctx.sampleRate }, [canale.port2]);
    ctx.createMediaStreamSource(nuovo).connect(nodo);
    nodo.connect(ctx.destination); // uscita muta: serve solo a far girare il nodo
    nuovo.getAudioTracks()[0].onended = () => { ferma(); avviso("Il microfono si è interrotto."); };
    audio = ctx; flusso = nuovo;
  } catch (e) {
    nuovo?.getTracks().forEach((t) => t.stop());
    ctx?.close();
    if (e && mia === richiesta) avviso(MESSAGGI[e.name] || e.message);
  }
  if (mia !== richiesta) return;
  tasto(); mostra();
}

// Il giro e gli accordi restano sullo schermo anche da fermi.
function ferma() {
  richiesta++;
  if (flusso) { flusso.getAudioTracks()[0].onended = null; flusso.getTracks().forEach((t) => t.stop()); }
  audio?.close();
  audio = flusso = null;
  stato = { ...stato, ora: NESSUNO };
  $("livello").style.transform = "scaleX(0)";
  tasto(); mostra();
}

function tasto() {
  $("tasto").disabled = false;
  $("tasto").textContent = audio || suonatore ? "Ferma" : brano ? "Suona" : "Ascolta";
  $("tasto").classList.toggle("attivo", !!(audio || suonatore));
  $("nuova").textContent = brano ? "Chiudi" : "Nuovo brano";
}

export function avvia() {
  const scelta = $("strumenti");
  for (const [id, testo] of Object.entries(STRUMENTI)) {
    const b = el("button", "", testo);
    b.type = "button"; b.dataset.strumento = id;
    b.onclick = () => {
      strumento = id; ricorda("leggio.ascolta.strumento", id);
      if (suonatore) { suonatore.opzioni.parti = partiMie(); suonatore.mescola(); }
      premi(); mostra();
    };
    scelta.append(b);
  }
  const premi = () => {
    for (const b of scelta.children) b.setAttribute("aria-pressed", String(b.dataset.strumento === strumento));
    $("doremi").setAttribute("aria-pressed", String(doremi));
  };
  $("doremi").onclick = () => { doremi = !doremi; ricorda("leggio.ascolta.doremi", doremi ? "1" : "0"); premi(); mostra(); };
  $("stile").append(...Object.entries(STILI).map(([id, x]) => new Option(x.nome, id)));
  $("stile").onchange = (e) => { cambiaBrano({ stile: e.target.value }); if (suonatore) suonatore.opzioni.stile = e.target.value; };
  $("loop").onchange = (e) => {
    if (e.target.value === "altri") { mostra(); apriMenu(perMenu); return; }
    cambiaBrano({ loop: e.target.value || null }); rifaiLoop();
  };
  for (const b of $("band").querySelectorAll("[data-parte]")) b.onclick = () => cambiaBanda({ parti: { ...banda.parti, [b.dataset.parte]: !banda.parti[b.dataset.parte] } });
  $("battito").onclick = () => cambiaBanda({ battito: !banda.battito });
  for (const v of $("volumi").querySelectorAll("input")) {
    v.value = banda.volumi[v.dataset.volume];
    v.oninput = () => cambiaBanda({ volumi: { ...banda.volumi, [v.dataset.volume]: Number(v.value) } });
  }
  preparaMenu(); preparaCrea(); preparaFile();
  $("accompagna").onclick = accompagna;
  $("apri-crea").onclick = () => apriCrea(perCrea);
  $("apri-suoni").onclick = () => apriMenu(perMenu);
  leggiMagazzino();
  $("giu").onclick = () => trasponi(traspo - 1);
  $("su").onclick = () => trasponi(traspo + 1);
  $("facile").onclick = facile;
  $("originale").onclick = () => trasponi(0);
  $("bpm").onclick = dimezza;
  $("piano").onclick = () => velocita(-4);
  $("veloce").onclick = () => velocita(4);
  $("salva").onclick = salva;
  $("annulla").onclick = () => $("finestra").close();
  $("rinomina").onclick = () => chiediNome({ titolo: "Cambia nome", nome: brano.nome, fatto: (n) => { brano = salvati.rinomina(brano.nome, n); mostra(); } });
  $("elimina").onclick = () => { $("domanda").textContent = `Eliminare «${brano.nome}»?`; $("conferma").showModal(); };
  $("tieni").onclick = () => $("conferma").close();
  $("elimina-si").onclick = () => {
    $("conferma").close();
    try { salvati.elimina(brano.nome); chiudi(); } catch (e) { avviso(e.message); }
  };
  $("tasto").onclick = () => (suonatore ? fermaSuono() : brano ? suona() : audio ? ferma() : ascolta());
  $("nuova").onclick = () => { if (brano) { chiudi(); return; } lavoratore?.postMessage({ tipo: "azzera" }); stato = vuoto(); fissato = -1; traspo = 0; mostra(); };
  // con l'app in secondo piano il microfono si spegne (non mentre si avvia: la domanda
  // di Android sul permesso può far sembrare nascosta la pagina)
  document.addEventListener("visibilitychange", () => { if (!document.hidden) return; if (audio) ferma(); fermaSuono(); silenzio(); });
  premi(); tasto(); mostra();
}
