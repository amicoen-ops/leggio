// AudioWorklet del correttore d'intonazione (solo in contesto sicuro: localhost
// o HTTPS; su HTTP in rete locale il lettore usa un ScriptProcessor).
// Messaggi: {pitch} dal lettore; {ritardo} (campioni) al lettore.
import { Correttore } from "./intonazione.js";

class ProcessoreIntonazione extends AudioWorkletProcessor {
  constructor() {
    super();
    this.correttore = new Correttore(sampleRate);
    this.inviato = null;
    this.port.onmessage = (e) => {
      if (e.data && e.data.pitch > 0) { this.correttore.imposta(e.data.pitch); this.inviato = null; }
    };
  }

  process(inputs, outputs) {
    const uscita = outputs[0];
    if (!uscita || !uscita[0]) return true;
    this.correttore.processa(inputs[0], uscita);
    const r = this.correttore.ritardo;
    if (this.correttore.innescato && r !== this.inviato) {
      this.inviato = r;
      this.port.postMessage({ ritardo: r });
    }
    return true;
  }
}

registerProcessor("leggio-intonazione", ProcessoreIntonazione);
