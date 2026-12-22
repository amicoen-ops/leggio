// Menu «Suoni e loop»: si sfoglia il catalogo, si ascolta, si scarica sul telefono, si usa.
// Anche i loop propri, presi dai file del telefono.
import { catalogo, file, metti, scarica, togli, tutte } from "./magazzino.js";
import { nomeAccordo } from "./armonia.js";
import { capisci, tonalitaDalNome } from "./tempo.js";

const $ = (id) => document.getElementById(id);
const PESO_MAX = 40e6, DURATA_MAX = 90;
let elenco = { voci: [], vecchio: false }, mie = [], scheda = "loop", ctx = null, suona = null, turno = 0, occupate = new Set();
let casa = null; // {inUso(v), usa(v), puoiUsare(v), cambiate(), zitto()}: la pagina

function el(tag, classe, testo) {
  const e = document.createElement(tag);
  if (classe) e.className = classe;
  if (testo !== undefined) e.textContent = testo;
  return e;
}
function bottone(testo, classe, fatto, nome) {
  const b = el("button", classe, testo);
  b.type = "button"; b.onclick = fatto;
  if (nome) b.setAttribute("aria-label", nome);
  return b;
}
const peso = (n) => (n >= 1e6 ? `${(n / 1e6).toFixed(1).replace(".", ",")} MB` : `${Math.max(1, Math.round(n / 1000))} KB`);
function dico(testo, errore = false) { const n = $("stato-suoni"); n.textContent = testo || ""; n.classList.toggle("errore", errore); }

export async function apriMenu(pagina) {
  casa = pagina;
  $("suoni").showModal();
  dico("Carico l'elenco…");
  try { mie = await tutte(); } catch (e) { mie = []; dico(e.message, true); }
  disegna();
  elenco = await catalogo();
  if (!$("suoni").open) return;
  dico(elenco.vecchio ? (elenco.voci.length ? "Senza rete: puoi usare quello che hai già scaricato." : "Non riesco a leggere l'elenco: controlla la connessione.") : "", elenco.vecchio);
  disegna();
}

export function silenzio() {
  turno++;
  if (!suona) return;
  try { suona.s?.stop(); } catch { /* già finita */ }
  suona = null;
  if ($("suoni").open) disegna();
}

async function anteprima(v) {
  const era = suona?.id;
  silenzio();
  if (era === v.id) return;
  casa.zitto();
  const mio = ++turno;
  ctx ??= new AudioContext();
  suona = { id: v.id }; disegna();
  try {
    await ctx.resume();
    const mia = mie.find((m) => m.id === v.id), loop = v.tipo === "loop";
    const dati = loop && mia ? mia.dati.slice(0) : await file(loop ? v.file : v.anteprima);
    const buffer = await ctx.decodeAudioData(dati);
    if (mio !== turno) return;
    const s = new AudioBufferSourceNode(ctx, { buffer, loop, loopEnd: loop ? Math.min(buffer.duration, v.durata || v.battiti * 60 / v.bpm) : 0 });
    s.connect(ctx.destination); s.start();
    s.onended = () => { if (mio === turno) silenzio(); };
    suona.s = s;
  } catch (e) { if (mio === turno) { silenzio(); dico(e.message || "Non riesco a suonarlo.", true); } }
}

async function lavora(v, azione, detto) {
  if (occupate.has(v.id)) return;
  occupate.add(v.id); dico(""); disegna();
  try { await azione(); dico(detto); } catch (e) { dico(e.message, true); }
  occupate.delete(v.id);
  try { mie = await tutte(); } catch { /* resta l'elenco di prima */ }
  casa.cambiate(mie);
  disegna();
}

function riga(v) {
  const mia = mie.find((m) => m.id === v.id), r = el("li", "suono"), testi = el("div", "testi"), tasti = el("div", "comandi");
  testi.append(el("strong", "", v.nome));
  const dati = [v.descrizione, v.tipo === "loop" ? `${Math.round(v.bpm)} bpm, ${v.battiti} battiti` : "", peso(v.byte ?? v.dati.byteLength)].filter(Boolean);
  testi.append(el("span", "piccolo", dati.join(" · ")), el("span", "piccolo fonte", v.fonte));
  const ascolta = v.tipo === "loop" || v.anteprima;
  if (ascolta) tasti.append(bottone(suona?.id === v.id ? "■ Ferma" : "▶ Ascolta", "", () => anteprima(mia && v.tipo === "loop" ? mia : v), `${suona?.id === v.id ? "Ferma" : "Ascolta"} ${v.nome}`));
  if (!mia) {
    const b = bottone(occupate.has(v.id) ? "Scarico…" : "Scarica", "primario", () => lavora(v, () => scarica(v), `«${v.nome}» è sul telefono.`), `Scarica ${v.nome}`);
    b.disabled = occupate.has(v.id); tasti.append(b);
  } else {
    if (casa.puoiUsare(mia)) {
      const in_ = casa.inUso(mia), b = bottone(in_ ? "In uso" : "Usa", in_ ? "" : "primario", () => { casa.usa(in_ ? null : mia, mia); disegna(); }, `${in_ ? "Smetti di usare" : "Usa"} ${v.nome}`);
      b.setAttribute("aria-pressed", String(in_)); tasti.append(b);
    }
    tasti.append(bottone("Togli", "pericolo", () => {
      if (mia.id.startsWith("mio-") && !confirm(`Togliere «${mia.nome}» dal telefono?`)) return;
      if (suona?.id === v.id) silenzio();
      lavora(v, () => togli(v.id), `«${v.nome}» tolto dal telefono.`);
    }, `Togli ${v.nome}`));
  }
  r.append(testi, tasti);
  if (mia && mia.id.startsWith("mio-")) r.append(regola(mia));
  return r;
}

// Solo i loop propri: il conto dei battiti può essere sbagliato, il tono può non essere quello del giro.
function regola(m) {
  const cambia = (altro) => lavora(m, () => metti({ ...m, ...altro }), ""), g = el("div", "comandi regola"), tono = el("div", "velocita"), n = m.semitoni || 0;
  const meta = bottone("Battiti ÷2", "", () => cambia({ battiti: m.battiti / 2, bpm: m.bpm / 2 })), doppio = bottone("Battiti ×2", "", () => cambia({ battiti: m.battiti * 2, bpm: m.bpm * 2 }));
  meta.disabled = m.battiti % 2 !== 0 || m.bpm / 2 < 30; doppio.disabled = m.battiti > 128 || m.bpm * 2 > 300;
  const giu = bottone("−", "", () => cambia({ semitoni: n - 1 }), "Loop giù di un semitono"), su = bottone("+", "", () => cambia({ semitoni: n + 1 }), "Loop su di un semitono");
  giu.disabled = n <= -6; su.disabled = n >= 6;
  tono.append(giu, el("span", "", `Tono ${n > 0 ? "+" : n < 0 ? "−" : ""}${Math.abs(n)}`), su);
  g.append(meta, doppio, tono);
  return g;
}

function disegna() {
  for (const b of $("schede").children) b.setAttribute("aria-pressed", String(b.dataset.scheda === scheda));
  $("carica-loop").hidden = scheda !== "loop";
  const noti = new Set(elenco.voci.map((v) => v.id));
  const voci = [...mie.filter((m) => !noti.has(m.id)).sort((a, b) => b.quando - a.quando), ...elenco.voci].filter((v) => v.tipo === scheda);
  $("lista-suoni").replaceChildren(...voci.map(riga));
}

async function caricaMio(f) {
  dico("Leggo il file…");
  try {
    if (f.size > PESO_MAX) throw new Error("Il file è troppo grande (massimo 40 MB).");
    const dati = await f.arrayBuffer();
    let b;
    try { b = await new OfflineAudioContext(1, 1, 44100).decodeAudioData(dati.slice(0)); } catch { throw new Error("Questo file non è un audio che il telefono sa leggere."); }
    if (b.duration > DURATA_MAX) throw new Error("È troppo lungo per un loop (massimo un minuto e mezzo).");
    if (b.duration < 0.4) throw new Error("È troppo corto per un loop.");
    const c = capisci(f.name, b.duration);
    await metti({ id: `mio-${Date.now()}`, tipo: "loop", descrizione: "", fonte: "Dal telefono", semitoni: 0, quando: Date.now(), dati, ...c, tonalita: tonalitaDalNome(f.name) });
    mie = await tutte(); casa.cambiate(mie);
    const t = tonalitaDalNome(f.name);
    dico(`${t === null ? "" : `Tonalità ${nomeAccordo(t)} o ${nomeAccordo((t + 9) % 12 + 12)}: segue quella del giro. `}«${c.nome}»: ${Math.round(c.bpm)} bpm, ${c.battiti} battiti. Se non torna, usa «Battiti ÷2» o «×2».`);
  } catch (e) { dico(e.message, true); }
  disegna();
}

export function preparaMenu() {
  for (const b of $("schede").children) b.onclick = () => { silenzio(); scheda = b.dataset.scheda; disegna(); };
  $("chiudi-suoni").onclick = () => $("suoni").close();
  $("suoni").addEventListener("close", silenzio);
  $("scegli-file").onclick = () => $("file-loop").click();
  $("file-loop").onchange = (e) => { const f = e.target.files[0]; e.target.value = ""; if (f) caricaMio(f); };
}
