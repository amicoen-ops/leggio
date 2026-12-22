// Passa i campioni del microfono al lavoratore, a blocchi di 2048.
class Microfono extends AudioWorkletProcessor {
  constructor() {
    super();
    this.blocco = new Float32Array(2048); this.n = 0;
    this.port.onmessage = (e) => { this.uscita = e.data; }; // porta diretta verso il lavoratore
  }
  process([ingresso]) {
    const canale = ingresso && ingresso[0];
    if (canale && this.uscita) for (let i = 0; i < canale.length; i++) {
      this.blocco[this.n++] = canale[i];
      if (this.n === this.blocco.length) { this.uscita.postMessage(this.blocco); this.n = 0; }
    }
    return true;
  }
}
registerProcessor("microfono", Microfono);
