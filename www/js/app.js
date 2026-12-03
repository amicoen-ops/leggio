// Router a viste: l'hash sceglie cosa mostrare. Task 7 sostituisce il segnaposto di Suona.
import { mostraLibreria } from "./libreria.js";

const radice = document.getElementById("app");
let chiudi = null;

function mostraSuona(contenitore, id) {
  contenitore.innerHTML = "";
  const p = document.createElement("p");
  p.className = "segnaposto";
  p.textContent = "Vista Suona in arrivo";
  const a = document.createElement("a");
  a.className = "tasto";
  a.href = "#/";
  a.textContent = "Torna alla libreria";
  contenitore.append(p, a);
  return () => {};
}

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
