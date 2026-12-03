// Router a viste: l'hash sceglie cosa mostrare. Ogni vista ritorna la funzione che la
// chiude (audio, timer, fotogrammi, schermo acceso), chiamata al cambio di hash.
import { mostraLibreria } from "./libreria.js";
import { mostraSuona } from "./suona.js";

const radice = document.getElementById("app");
let chiudi = null;

function vai() {
  if (chiudi) chiudi();
  radice.innerHTML = "";
  const m = location.hash.match(/^#\/suona\/([^/]+)$/);
  let id = null;
  if (m) { try { id = decodeURIComponent(m[1]); } catch { id = null; } }
  chiudi = id !== null ? mostraSuona(radice, id) : mostraLibreria(radice);
}

addEventListener("hashchange", vai);
vai();
