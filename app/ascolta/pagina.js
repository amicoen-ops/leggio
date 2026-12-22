// Schermata «Ascolta e suona»: microfono, accordo di adesso, giro.
import { NESSUNO, nomeAccordo } from "./armonia.js";
import { disegno, STRUMENTI } from "./disegni.js";
import { posizioneNelGiro } from "./giro.js";

const leggi = (k, d) => { try { return localStorage.getItem(k) ?? d; } catch { return d; } };
const ricorda = (k, v) => { try { localStorage.setItem(k, v); } catch { /* niente memoria */ } };
const $ = (id) => document.getElementById(id);

let strumento = leggi("leggio.ascolta.strumento", "ukulele");
if (!STRUMENTI[strumento]) strumento = "ukulele";
let doremi = leggi("leggio.ascolta.doremi", "0") === "1";
let stato = vuoto();
let fissato = -1;       // giro scelto a mano (-1: segue la musica)
let lavoratore = null, pronto = null, audio = null, flusso = null, richiesta = 0;

function vuoto() { return { ora: NESSUNO, t: 0, tonalita: null, storia: [], giri: [], attuale: -1 }; }

function el(tag, classe, testo) {
  const e = document.createElement(tag);
  if (classe) e.className = classe;
  if (testo !== undefined) e.textContent = testo;
  return e;
}
const nome = (a) => nomeAccordo(a, stato.tonalita, doremi);

// --- disegno della pagina: ogni parte si rifà solo se è cambiata

const firme = new Map();
function seCambia(id, firma, disegna) {
  if (firme.get(id) === firma) return;
  firme.set(id, firma);
  disegna($(id));
}

function mostra() {
  const comune = `${strumento}|${doremi}|${JSON.stringify(stato.tonalita)}`;
  const quale = fissato >= 0 && stato.giri[fissato] ? fissato : stato.attuale, giro = stato.giri[quale] || null;
  const pos = giro ? posizioneNelGiro(giro, stato.t, stato.ora) : -1;
  const poi = pos >= 0 ? giro.accordi[(pos + 1) % giro.accordi.length].accordo : NESSUNO;

  seCambia("ora", `${stato.ora}|${comune}`, (n) => {
    n.replaceChildren(el("div", "nome", nome(stato.ora)));
    if (stato.ora !== NESSUNO) n.append(disegno(strumento, stato.ora, nome(stato.ora)));
  });
  seCambia("poi", `${poi}|${comune}`, (n) => {
    n.replaceChildren();
    if (poi !== NESSUNO) n.append(el("span", "piccolo", "poi"), el("strong", "", nome(poi)));
  });
  seCambia("giro", `${JSON.stringify(giro && giro.accordi)}|${comune}`, (n) => {
    n.replaceChildren();
    if (!giro) return;
    const breve = Math.min(...giro.accordi.map((s) => s.durata));
    n.style.setProperty("--colonne", String(giro.accordi.length <= 4 ? giro.accordi.length : Math.ceil(giro.accordi.length / 2)));
    for (const s of giro.accordi) {
      const c = el("div", "casella");
      c.append(el("div", "nome", nome(s.accordo)), disegno(strumento, s.accordo, nome(s.accordo)));
      const quanto = Math.min(8, Math.round(s.durata / breve)), d = el("div", "durata");
      d.setAttribute("aria-label", `dura ${quanto}`);
      for (let i = 0; i < quanto; i++) d.append(el("i"));
      c.append(d); n.append(c);
    }
  });
  [...$("giro").children].forEach((c, i) => c.classList.toggle("adesso", i === pos));
  $("titolo-giro").textContent = giro ? (stato.giri.length > 1 ? `Giro ${quale + 1}` : "Il giro") : "Il giro";
  $("attesa").hidden = !!giro;
  $("attesa").textContent = !audio ? "Tocca «Ascolta» e fai suonare la musica vicino al telefono."
    : stato.storia.length ? "Cerco il giro: compare quando l'ho sentito almeno due volte." : "In ascolto…";
  seCambia("giri", `${quale}|${fissato}|${JSON.stringify(stato.giri.map((g) => g.accordi.map((s) => s.accordo)))}|${comune}`, (n) => {
    n.replaceChildren();
    if (stato.giri.length < 2) return;
    const auto = el("button", "", "Segue la musica");
    auto.type = "button"; auto.setAttribute("aria-pressed", String(fissato < 0));
    auto.onclick = () => { fissato = -1; mostra(); };
    n.append(auto);
    stato.giri.forEach((g, i) => {
      const b = el("button", i === quale ? "scelto" : "", `${i + 1} · ${g.accordi.map((s) => nome(s.accordo)).join(" ")}`);
      b.type = "button"; b.setAttribute("aria-pressed", String(fissato === i));
      b.onclick = () => { fissato = i; mostra(); };
      n.append(b);
    });
  });
  $("storia").textContent = stato.storia.map(nome).join("  ·  ");
  $("tonalita").textContent = stato.tonalita ? `Tonalità: ${nome(stato.tonalita.tonica + (stato.tonalita.minore ? 12 : 0))}` : "";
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
        // la lista dei giri può perdere il primo: quello fissato resta quello scelto
        const scelto = fissato >= 0 ? stato.giri[fissato] : null;
        stato = data;
        if (scelto && stato.giri.length === 6) {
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
  $("tasto").textContent = audio ? "Ferma" : "Ascolta";
  $("tasto").classList.toggle("attivo", !!audio);
}

export function avvia() {
  const scelta = $("strumenti");
  for (const [id, testo] of Object.entries(STRUMENTI)) {
    const b = el("button", "", testo);
    b.type = "button"; b.dataset.strumento = id;
    b.onclick = () => { strumento = id; ricorda("leggio.ascolta.strumento", id); premi(); mostra(); };
    scelta.append(b);
  }
  const premi = () => {
    for (const b of scelta.children) b.setAttribute("aria-pressed", String(b.dataset.strumento === strumento));
    $("doremi").setAttribute("aria-pressed", String(doremi));
  };
  $("doremi").onclick = () => { doremi = !doremi; ricorda("leggio.ascolta.doremi", doremi ? "1" : "0"); premi(); mostra(); };
  $("tasto").onclick = () => (audio ? ferma() : ascolta());
  $("nuova").onclick = () => { lavoratore?.postMessage({ tipo: "azzera" }); stato = vuoto(); fissato = -1; mostra(); };
  // con l'app in secondo piano il microfono si spegne (non mentre si avvia: la domanda
  // di Android sul permesso può far sembrare nascosta la pagina)
  document.addEventListener("visibilitychange", () => { if (document.hidden && audio) ferma(); });
  premi(); tasto(); mostra();
}
