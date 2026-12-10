// Router a viste: l'hash sceglie cosa mostrare. Ogni vista ritorna la funzione che la
// chiude (audio, timer, fotogrammi, schermo acceso), chiamata al cambio di hash.
import { mostraLibreria } from "./libreria.js";
import { mostraSuona } from "./suona.js";
import { mostraStampa } from "./stampa.js";
import { chiudiGuida } from "./guida.js";

const radice = document.getElementById("app");
let chiudi = null;

function vai() {
  if (chiudi) chiudi();
  chiudiGuida();
  radice.innerHTML = "";
  const m = location.hash.match(/^#\/(suona|stampa)\/([^/?]+)(?:\?(.*))?$/);
  let id = null;
  if (m) { try { id = decodeURIComponent(m[2]); } catch { id = null; } }
  if (id === null) chiudi = mostraLibreria(radice);
  else chiudi = m[1] === "stampa"
    ? mostraStampa(radice, id, Object.fromEntries(new URLSearchParams(m[3] || "")))
    : mostraSuona(radice, id);
}

addEventListener("hashchange", vai);
vai();
