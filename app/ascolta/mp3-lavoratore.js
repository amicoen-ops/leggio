// Da campioni a file MP3 o WAV, fuori dalla pagina. Riceve {sinistra, destra, sr, tipo}.
import { Mp3Encoder } from "../vendor/lamejs/lamejs.js";
import { wav } from "./file-audio.js";

const interi = (x, da, a) => Int16Array.from(x.subarray(da, a), (v) => Math.round(Math.max(-1, Math.min(1, v)) * 32767));

self.onmessage = ({ data: { sinistra: s, destra: d, sr, tipo } }) => {
  try {
    if (tipo === "audio/wav") { const b = wav([s, d], sr); self.postMessage({ dati: b }, [b]); return; }
    const m = new Mp3Encoder(2, sr, 192), pezzi = [], BLOCCO = 1152;
    for (let i = 0; i < s.length; i += BLOCCO) {
      const p = m.encodeBuffer(interi(s, i, i + BLOCCO), interi(d, i, i + BLOCCO));
      if (p.length) pezzi.push(Uint8Array.from(p));
      if (i % (BLOCCO * 400) === 0) self.postMessage({ fatto: i / s.length });
    }
    pezzi.push(Uint8Array.from(m.flush()));
    const o = new Uint8Array(pezzi.reduce((t, p) => t + p.length, 0));
    let k = 0;
    for (const p of pezzi) { o.set(p, k); k += p.length; }
    self.postMessage({ dati: o.buffer }, [o.buffer]);
  } catch (e) { self.postMessage({ errore: e.message }); }
};
