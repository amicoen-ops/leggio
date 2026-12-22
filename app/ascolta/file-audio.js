// File audio: formato WAV e salvataggio (nell'app: Musica/Leggio; nel browser: download).

export function wav(canali, sr) {
  const n = canali[0].length, c = canali.length, v = new DataView(new ArrayBuffer(44 + n * c * 2));
  const scritta = (da, t) => [...t].forEach((x, i) => v.setUint8(da + i, x.charCodeAt(0)));
  scritta(0, "RIFF"); v.setUint32(4, 36 + n * c * 2, true); scritta(8, "WAVEfmt "); v.setUint32(16, 16, true); v.setUint16(20, 1, true);
  v.setUint16(22, c, true); v.setUint32(24, sr, true); v.setUint32(28, sr * c * 2, true); v.setUint16(32, c * 2, true); v.setUint16(34, 16, true);
  scritta(36, "data"); v.setUint32(40, n * c * 2, true);
  for (let i = 0, k = 44; i < n; i++) for (let q = 0; q < c; q++, k += 2) v.setInt16(k, Math.round(Math.max(-1, Math.min(1, canali[q][i])) * 32767), true);
  return v.buffer;
}

export function codifica(buffer, tipo, avanza) {
  const l = new Worker(new URL("./mp3-lavoratore.js", import.meta.url), { type: "module" });
  return new Promise((ok, no) => {
    l.onmessage = ({ data }) => { if (data.fatto !== undefined) avanza(data.fatto); else if (data.errore) no(new Error(data.errore)); else ok(data.dati); };
    l.onerror = (e) => no(new Error(e.message || "la conversione non parte"));
    const s = buffer.getChannelData(0).slice(), d = buffer.getChannelData(1).slice();
    l.postMessage({ sinistra: s, destra: d, sr: buffer.sampleRate, tipo }, [s.buffer, d.buffer]);
  }).finally(() => l.terminate());
}

const nativo = () => (globalThis.Capacitor?.isNativePlatform?.() ? (metodo, o = {}) => globalThis.Capacitor.nativePromise("Salvataggio", metodo, o) : null);
const inBase64 = (b) => new Promise((ok, no) => {
  const r = new FileReader();
  r.onload = () => ok(r.result.slice(r.result.indexOf(",") + 1)); r.onerror = () => no(new Error("lettura non riuscita"));
  r.readAsDataURL(new Blob([b]));
});

// Dà {dove, condividi}: `condividi` è null dove non si può.
export async function salvaFile(nome, tipo, dati) {
  const n = nativo();
  if (n) {
    await n("inizia", { nome, tipo });
    const PEZZO = 768 * 1024; // il ponte con Android passa testo: a pezzi non si riempie la memoria
    for (let i = 0; i < dati.byteLength; i += PEZZO) await n("scrivi", { dati: await inBase64(dati.slice(i, i + PEZZO)) });
    const { dove } = await n("finisci");
    return { dove, condividi: () => n("condividi") };
  }
  const file = `${nome.replace(/[\\/:*?"<>|\s]+/g, " ").trim() || "Accompagnamento"}.${tipo === "audio/wav" ? "wav" : "mp3"}`, a = document.createElement("a");
  a.href = URL.createObjectURL(new Blob([dati], { type: tipo })); a.download = file; a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 60000);
  return { dove: `Download/${file}`, condividi: null };
}
