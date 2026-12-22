// Schermata iniziale dell'app Android: indirizzo del PC con il programma Leggio.
//
// L'app non elabora canzoni: apre la pagina servita dal PC (stessa rete Wi-Fi), che è
// la stessa interfaccia del browser. Qui si scrive l'indirizzo che il programma
// stampa all'avvio (es. 192.168.1.20:8000), si controlla che risponda e lo si ricorda.

const CHIAVE = "leggio.app.indirizzo";
const CHIAVE_GUIDA = "leggio.app.guida";
const PORTA_PREDEFINITA = 8000;
const ATTESA = 5000; // ms per il controllo

// --- funzioni pure

// "192.168.1.20" -> "http://192.168.1.20:8000"; "http://pc:8770/qualcosa" -> "http://pc:8770".
// Indirizzo non valido: null. Solo http (il PC non ha HTTPS).
export function normalizzaIndirizzo(testo) {
  let s = String(testo ?? "").trim();
  if (!s || /\s/.test(s)) return null;
  if (/^https:\/\//i.test(s)) s = "http://" + s.slice(8);
  if (!/^http:\/\//i.test(s)) s = "http://" + s;
  let u;
  try { u = new URL(s); } catch { return null; }
  if (!u.hostname || !/^[a-z0-9.\-[\]:]+$/i.test(u.hostname)) return null;
  const porta = u.port || String(PORTA_PREDEFINITA);
  if (!/^\d+$/.test(porta) || Number(porta) < 1 || Number(porta) > 65535) return null;
  return `http://${u.hostname}:${porta}`;
}

// Testo da mostrare nella casella: senza "http://".
export const indirizzoBreve = (url) => String(url || "").replace(/^http:\/\//, "");

// --- pagina

function leggi(k) { try { return localStorage.getItem(k); } catch { return null; } }
function ricorda(k, v) { try { localStorage.setItem(k, v); } catch { /* niente memoria */ } }

// Il PC risponde? Il server non manda intestazioni CORS: con no-cors la risposta è
// opaca, ma se arriva vuol dire che all'indirizzo c'è qualcuno.
async function risponde(base) {
  const ctrl = new AbortController();
  const timer = setTimeout(() => ctrl.abort(), ATTESA);
  try {
    await fetch(`${base}/api/canzoni`, { mode: "no-cors", cache: "no-store", signal: ctrl.signal });
    return true;
  } catch {
    return false;
  } finally {
    clearTimeout(timer);
  }
}

const PASSI = [
  ["Benvenuto in Leggio", "Le canzoni le prepara il programma Leggio sul PC: separa la voce, scrive testo, accordi e spartito. Questa app le apre sul telefono per suonare."],
  ["1 · Accendi Leggio sul PC", "Sul PC avvia il programma Leggio. Nella finestra compare l'indirizzo, per esempio 192.168.1.20:8000, e un QR code."],
  ["2 · Stessa rete Wi-Fi", "Il telefono deve essere sulla stessa rete Wi-Fi del PC. La prima volta, su Windows, consenti l'accesso per le reti private quando lo chiede il firewall."],
  ["3 · Scrivi l'indirizzo", "Scrivi qui l'indirizzo che vedi sul PC e tocca «Collegati». L'app lo ricorda: le volte dopo basta toccare «Collegati»."],
  ["Senza PC: Ascolta e suona", "Con «Ascolta e suona» il telefono sente la musica che c'è intorno e ti mostra gli accordi e il giro. Non servono né il PC né internet."],
];

function avviaGuida(forza) {
  if (!forza && leggi(CHIAVE_GUIDA)) return;
  const fondo = document.getElementById("guida");
  const titolo = fondo.querySelector("h2");
  const testo = fondo.querySelector("p.testo");
  const conta = fondo.querySelector(".conta");
  const indietro = fondo.querySelector(".indietro");
  const avanti = fondo.querySelector(".avanti");
  let i = 0;
  const mostra = () => {
    titolo.textContent = PASSI[i][0];
    testo.textContent = PASSI[i][1];
    conta.textContent = `${i + 1} di ${PASSI.length}`;
    indietro.disabled = i === 0;
    avanti.textContent = i === PASSI.length - 1 ? "Inizia" : "Avanti";
  };
  const chiudi = () => { fondo.hidden = true; ricorda(CHIAVE_GUIDA, "1"); document.getElementById("indirizzo").focus(); };
  indietro.onclick = () => { if (i > 0) { i--; mostra(); } };
  avanti.onclick = () => { if (i < PASSI.length - 1) { i++; mostra(); } else chiudi(); };
  fondo.querySelector(".salta").onclick = chiudi;
  fondo.hidden = false;
  mostra();
}

export function avvia() {
  const form = document.getElementById("collega");
  const casella = document.getElementById("indirizzo");
  const tasto = document.getElementById("tasto");
  const stato = document.getElementById("stato");
  const salvato = leggi(CHIAVE);
  if (salvato) casella.value = indirizzoBreve(salvato);

  form.addEventListener("submit", async (e) => {
    e.preventDefault();
    const base = normalizzaIndirizzo(casella.value);
    stato.className = "stato";
    if (!base) {
      stato.textContent = "Indirizzo non valido. Scrivilo come lo vedi sul PC, per esempio 192.168.1.20:8000";
      stato.classList.add("errore");
      return;
    }
    tasto.disabled = true;
    stato.textContent = `Cerco Leggio su ${indirizzoBreve(base)}…`;
    const ok = await risponde(base);
    tasto.disabled = false;
    if (!ok) {
      stato.textContent = "Non trovo Leggio a questo indirizzo. Controlla che il programma sia acceso sul PC, che il telefono sia sulla stessa rete Wi-Fi e che il firewall di Windows lo permetta.";
      stato.classList.add("errore");
      return;
    }
    ricorda(CHIAVE, base);
    stato.textContent = "Collegato: apro Leggio…";
    location.href = `${base}/`;
  });
  document.getElementById("rivedi").addEventListener("click", () => avviaGuida(true));
  avviaGuida(false);
}
