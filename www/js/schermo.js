// Schermo sempre acceso mentre la vista Suona è aperta.
// Wake Lock se il browser lo offre (HTTPS o app); altrimenti un video nero muto
// in loop, che i browser dei tablet trattano come "sto guardando un video".
// attiva() va chiamata da un gesto (il primo ▶︎): senza, il video non parte.

export function creaSchermoAcceso() {
  let blocco = null;
  let video = null;
  let attivo = false;

  async function chiediBlocco() {
    try {
      const b = await navigator.wakeLock.request("screen");
      if (!attivo) { b.release().catch(() => {}); return true; } // vista già chiusa
      blocco = b;
      b.addEventListener("release", () => { if (blocco === b) blocco = null; });
      return true;
    } catch {
      return false;
    }
  }

  // Il Wake Lock si perde quando la pagina va in secondo piano: si richiede al ritorno.
  function suVisibilita() {
    if (attivo && document.visibilityState === "visible" && !blocco && !video) chiediBlocco();
  }

  function avviaVideo() {
    if (!video) {
      video = document.createElement("video");
      video.className = "schermo-acceso";
      video.muted = true;
      video.loop = true;
      video.playsInline = true;
      video.setAttribute("muted", "");
      video.setAttribute("playsinline", "");
      video.setAttribute("aria-hidden", "true");
      video.src = new URL("../media/acceso.mp4", import.meta.url).href;
      document.body.append(video);
    }
    const p = video.play();
    if (p && p.catch) p.catch(() => { /* senza gesto: si riprova al prossimo ▶︎ */ });
  }

  return {
    async attiva() {
      if (!attivo) {
        attivo = true;
        document.addEventListener("visibilitychange", suVisibilita);
      }
      if (blocco) return;
      if ("wakeLock" in navigator && !video && await chiediBlocco()) return;
      if (attivo) avviaVideo();
    },
    disattiva() {
      attivo = false;
      document.removeEventListener("visibilitychange", suVisibilita);
      if (blocco) { blocco.release().catch(() => {}); blocco = null; }
      if (video) {
        video.pause();
        video.removeAttribute("src");
        video.load();
        video.remove();
        video = null;
      }
    },
  };
}
