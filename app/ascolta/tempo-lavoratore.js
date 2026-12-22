import { adatta } from "./tempo.js";

self.onmessage = ({ data }) => {
  try {
    const canali = adatta(data.canali, data.frame, data.semitoni);
    self.postMessage({ id: data.id, canali }, canali.map((c) => c.buffer));
  } catch (e) { self.postMessage({ id: data.id, errore: e.message }); }
};
