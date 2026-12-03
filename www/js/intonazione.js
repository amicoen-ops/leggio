// Correttore d'intonazione: SoundTouch usato come filtro a flusso continuo.
// Le sorgenti suonano con playbackRate = v (più lente e più gravi); qui l'audio
// del mixer viene alzato di 1/v, senza cambiarne la durata. Funziona a blocchi
// (128 campioni nel worklet, 4096 nel ScriptProcessor): entra un blocco, esce un
// blocco. All'inizio esce silenzio finché SoundTouch non ha una riserva pronta;
// `ritardo` dice di quanti campioni l'uscita è in ritardo sull'entrata.
import { SoundTouch } from "../vendor/soundtouch/soundtouch.js";

export class Correttore {
  constructor(sampleRate, riserva = 2048) {
    this.sampleRate = sampleRate;
    this.riserva = riserva;
    this._appoggio = new Float32Array(0);
    this.imposta(1);
  }

  // Nuovo pitch: ricomincia da capo (la coda vecchia si butta).
  imposta(pitch) {
    const st = new SoundTouch();
    st.pitch = pitch;
    st.stretch.setParameters(this.sampleRate, 0, 0, 8);
    this._st = st;
    this._entrati = 0;
    this._innescato = false;
    this._ritardo = null;
  }

  // Vero quando dall'uscita esce già il suono (finita la riserva iniziale).
  get innescato() {
    return this._innescato;
  }

  // Campioni di ritardo dell'uscita; finché non esce suono, quelli entrati finora.
  get ritardo() {
    return this._ritardo === null ? this._entrati : this._ritardo;
  }

  // ingressi, uscite: [sinistra, destra] (Float32Array della stessa lunghezza).
  processa(ingressi, uscite) {
    const n = uscite[0].length;
    const oL = uscite[0], oR = uscite[1] || uscite[0];
    if (this._appoggio.length < 2 * n) this._appoggio = new Float32Array(2 * n);
    const buf = this._appoggio;
    const L = ingressi && ingressi[0];
    if (L && L.length >= n) {
      const R = ingressi[1] || L;
      for (let i = 0; i < n; i++) { buf[2 * i] = L[i]; buf[2 * i + 1] = R[i]; }
    } else {
      buf.fill(0, 0, 2 * n); // nessun ingresso collegato: silenzio
    }
    const st = this._st;
    st.inputBuffer.putSamples(buf, 0, n);
    st.process();
    const prima = this._entrati;
    this._entrati += n;

    const pronti = st.outputBuffer.frameCount;
    if (!this._innescato) {
      if (pronti < n + this.riserva) { oL.fill(0); if (oR !== oL) oR.fill(0); return; }
      this._innescato = true;
      this._ritardo = prima;
    }
    const m = Math.min(n, pronti);
    st.outputBuffer.receiveSamples(buf, m);
    for (let i = 0; i < m; i++) { oL[i] = buf[2 * i]; if (oR !== oL) oR[i] = buf[2 * i + 1]; }
    if (m < n) {
      // mancano campioni: silenzio, e da qui in poi l'uscita è più in ritardo
      oL.fill(0, m); if (oR !== oL) oR.fill(0, m);
      this._ritardo += n - m;
    }
  }
}
