// Lavoratore: audio del microfono -> spettro -> rete BTC -> accordi e giro.
// Tutto sul telefono: niente rete, l'audio non viene registrato né inviato.
import * as ort from "../vendor/onnxruntime/ort.js";
import { BANDE, RIGHE, Spettro } from "./spettro.js";
import { Ritmo } from "./ritmo.js";
import { Giri, LineaDelTempo, trovaGiro } from "./giro.js";

const OGNI = 0.5;          // secondi fra due analisi
const OGNI_GIRO = 4;       // il giro si cerca ogni 4 analisi (2 s)
const SILENZIO = 0.0012;   // valore efficace sotto cui non sta suonando niente

let rete = null, spettro = null, linea = new LineaDelTempo(), giri = new Giri();
let ritmo = null, velocita = null;
let porta = null, frequenza = 48000, ultimaAnalisi = 0, conta = 0, occupato = false, corsa = 0;

const byte = async (url) => {
  const r = await fetch(new URL(url, import.meta.url));
  if (!r.ok) throw new Error(`manca ${url}`);
  return r.arrayBuffer();
};

async function carica() {
  ort.env.wasm.numThreads = 1;
  const [wasm, modello] = await Promise.all([byte("../vendor/onnxruntime/ort.wasm"), byte("./accordi.onnx")]);
  ort.env.wasm.wasmBinary = wasm;
  rete = await ort.InferenceSession.create(new Uint8Array(modello), { executionProviders: ["wasm"] });
}

function azzera() {
  corsa++; spettro = new Spettro(frequenza); ritmo = new Ritmo(frequenza); velocita = null; linea = new LineaDelTempo(); giri = new Giri();
  ultimaAnalisi = 0; conta = 0;
}

async function analizza() {
  if (occupato || !rete || !spettro || spettro.secondi - ultimaAnalisi < OGNI) return;
  occupato = true;
  const mia = corsa;
  try {
    ultimaAnalisi = spettro.secondi;
    const f = spettro.finestra(), silenzio = spettro.volume < SILENZIO, t = spettro.secondi, volume = spettro.volume;
    if (!f) return;
    const uscita = await rete.run({ cqt: new ort.Tensor("float32", f.dati, [1, RIGHE, BANDE]) });
    if (mia !== corsa) return; // nel frattempo si è ricominciato da capo
    linea.aggiungi(uscita.prob.data, f.ultima, f.piene, silenzio);
    if (conta++ % OGNI_GIRO === 0 && !silenzio) giri.aggiungi(trovaGiro(linea));
    if (conta % OGNI_GIRO === 0) velocita = ritmo.aggiorna();
    postMessage({
      tipo: "accordi", t, volume, velocita, ora: linea.ora, tonalita: linea.tonalita,
      storia: linea.accordi().filter((a) => a.accordo >= 0).slice(-8).map((a) => a.accordo),
      giri: giri.lista, attuale: giri.attuale,
    });
  } catch (e) {
    postMessage({ tipo: "errore", testo: String(e && e.message || e) });
  } finally { occupato = false; }
}

onmessage = async ({ data }) => {
  if (data.tipo === "carica") {
    try { await carica(); postMessage({ tipo: "pronto" }); } catch (e) { postMessage({ tipo: "errore", testo: String(e && e.message || e) }); }
  } else if (data.tipo === "ascolta") {
    // si riparte da zero solo se richiesto: «Ferma» e di nuovo «Ascolta» tengono i giri
    if (porta) porta.close();
    porta = data.porta;
    const vecchi = giri; frequenza = data.frequenza; azzera(); giri = vecchi;
    porta.onmessage = (e) => { spettro.aggiungi(e.data); ritmo.aggiungi(e.data); analizza(); };
  } else if (data.tipo === "azzera") azzera();
};
