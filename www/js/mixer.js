// Pannello del mixer: un cursore verticale per traccia, muto e percentuale.
// I cambi si sentono subito; il salvataggio parte dopo 1 s senza cambi.

const timerPredefinito = {
  setTimeout: (f, ms) => setTimeout(f, ms),
  clearTimeout: (id) => clearTimeout(id),
};

// fn chiamata una volta, `ms` dopo l'ultima chiamata, con gli ultimi argomenti.
// .esegui() la chiama subito se c'è qualcosa in sospeso; .annulla() la scarta.
export function rimanda(fn, ms, timer = timerPredefinito) {
  let id = null, argomenti = null;
  const r = (...a) => {
    argomenti = a;
    if (id !== null) timer.clearTimeout(id);
    id = timer.setTimeout(r.esegui, ms);
  };
  r.esegui = () => {
    if (id !== null) timer.clearTimeout(id);
    id = null;
    if (!argomenti) return;
    const a = argomenti;
    argomenti = null;
    fn(...a);
  };
  r.annulla = () => {
    if (id !== null) timer.clearTimeout(id);
    id = null;
    argomenti = null;
  };
  return r;
}

function el(tag, classe, testo) {
  const e = document.createElement(tag);
  if (classe) e.className = classe;
  if (testo !== undefined) e.textContent = testo;
  return e;
}

// tracce: [{ id, nome, volume }]. salva(volumi) riceve { id: 0..1 } di tutte le tracce.
// Ritorna { elemento, chiudi } (chiudi salva subito un cambio in sospeso).
export function creaMixer(lettore, tracce, salva) {
  const volumi = Object.fromEntries(tracce.map((t) => [t.id, t.volume]));
  const salvaPoi = rimanda(() => salva({ ...volumi }), 1000);
  const pannello = el("aside", "mixer");
  pannello.append(el("h2", null, "Mixer"));
  const righe = el("div", "canali");
  for (const t of tracce) {
    const canale = el("div", "canale");
    const nome = el("div", "nome", t.nome);
    const perc = el("div", "percentuale");
    const cursore = el("input");
    cursore.type = "range";
    cursore.min = "0";
    cursore.max = "100";
    cursore.step = "1";
    cursore.value = String(Math.round(t.volume * 100));
    cursore.setAttribute("aria-label", `Volume ${t.nome}`);
    const muto = el("button", "tasto muto", "Muto");
    muto.type = "button";
    muto.setAttribute("aria-pressed", "false");
    const mostra = () => { perc.textContent = `${cursore.value}%`; };
    cursore.addEventListener("input", () => {
      const v = Number(cursore.value) / 100;
      volumi[t.id] = v;
      lettore.volume(t.id, v);
      mostra();
      salvaPoi();
    });
    muto.addEventListener("click", () => {
      const si = muto.getAttribute("aria-pressed") !== "true";
      muto.setAttribute("aria-pressed", String(si));
      canale.classList.toggle("zitto", si);
      lettore.muto(t.id, si);
    });
    mostra();
    canale.append(perc, cursore, nome, muto);
    righe.append(canale);
  }
  pannello.append(righe);
  return { elemento: pannello, chiudi: () => salvaPoi.esegui() };
}
