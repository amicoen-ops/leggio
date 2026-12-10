// Leggio ponte: mette Leggio (e solo Leggio) nella tua rete Tailscale, senza installare
// Tailscale sul PC, senza amministratore e senza driver di rete (tsnet, in userspace).
//
// Il ponte entra nella rete Tailscale come dispositivo a sé (es. «leggio-officina» o
// «leggio-chiavetta») e inoltra a Leggio sullo stesso PC (127.0.0.1:<porta>):
//
//	https://<nome>.<tua-rete>.ts.net   (se nella console Tailscale sono attivi MagicDNS e HTTPS)
//	http://<nome>:8000                 (sempre, anche senza HTTPS)
//
// La prima volta stampa il link per aggiungere il dispositivo al tuo account; l'identità
// resta nella cartella -stato (trattala come una chiave: si revoca dalla console Tailscale).
// Documentazione: docs/funzioni/ponte-tailscale.md
package main

import (
	"context"
	"crypto/tls"
	"errors"
	"flag"
	"fmt"
	"log"
	"net"
	"net/http"
	"net/http/httputil"
	"net/url"
	"os"
	"os/signal"
	"path/filepath"
	"strings"
	"time"

	"tailscale.com/tsnet"
)

var versione = "sviluppo" // impostata alla compilazione (-ldflags "-X main.versione=...")

func cartellaPredefinita() string {
	if d, err := os.UserConfigDir(); err == nil {
		return filepath.Join(d, "Leggio", "tailscale")
	}
	return "tailscale-stato"
}

// proxy verso Leggio sul PC: solo 127.0.0.1, niente altro
func proxyVerso(porta int) http.Handler {
	dest := &url.URL{Scheme: "http", Host: fmt.Sprintf("127.0.0.1:%d", porta)}
	p := httputil.NewSingleHostReverseProxy(dest)
	p.FlushInterval = 100 * time.Millisecond // l'audio arriva a pezzi, subito
	p.ErrorHandler = func(w http.ResponseWriter, r *http.Request, err error) {
		w.Header().Set("Content-Type", "text/plain; charset=utf-8")
		w.WriteHeader(http.StatusBadGateway)
		fmt.Fprintln(w, "Leggio non risponde su questo PC: il programma Leggio è acceso?")
	}
	return p
}

func main() {
	nome := flag.String("nome", "leggio", "nome del dispositivo nella rete Tailscale")
	porta := flag.Int("porta", 8000, "porta di Leggio su questo PC (127.0.0.1)")
	portaRete := flag.Int("porta-rete", 8000, "porta in chiaro nella rete Tailscale (0 = nessuna)")
	stato := flag.String("stato", cartellaPredefinita(), "cartella dell'identità Tailscale")
	senzaHTTPS := flag.Bool("senza-https", false, "non offrire HTTPS (443)")
	flag.Parse()
	log.SetFlags(0)
	log.Printf("Leggio ponte %s: dispositivo «%s», inoltra a 127.0.0.1:%d", versione, *nome, *porta)

	if err := os.MkdirAll(*stato, 0o700); err != nil {
		log.Fatalf("Errore: non posso creare la cartella %s: %v", *stato, err)
	}
	srv := &tsnet.Server{
		Hostname: *nome,
		Dir:      *stato,
		Logf:     func(string, ...any) {}, // i dettagli interni di Tailscale non servono
		UserLogf: func(f string, a ...any) {
			m := fmt.Sprintf(f, a...)
			if strings.Contains(m, "https://login.tailscale.com") {
				log.Printf("PRIMA VOLTA: apri questo link e aggiungi il dispositivo al tuo account Tailscale:\n  %s",
					strings.TrimSpace(m[strings.Index(m, "https://"):]))
				return
			}
			log.Print(m)
		},
	}
	defer srv.Close()

	ctx, stop := signal.NotifyContext(context.Background(), os.Interrupt)
	defer stop()
	stato2, err := srv.Up(ctx)
	if err != nil {
		log.Fatalf("Errore: non riesco a entrare nella rete Tailscale: %v", err)
	}
	dns := strings.TrimSuffix(stato2.Self.DNSName, ".")
	gestore := proxyVerso(*porta)
	errori := make(chan error, 2)

	if *portaRete > 0 {
		ln, err := srv.Listen("tcp", fmt.Sprintf(":%d", *portaRete))
		if err != nil {
			log.Fatalf("Errore: porta %d nella rete Tailscale: %v", *portaRete, err)
		}
		go func() { errori <- http.Serve(ln, gestore) }()
		log.Printf("Dal telefono (con l'app Tailscale accesa): http://%s:%d", strings.Split(dns, ".")[0], *portaRete)
	}
	if !*senzaHTTPS {
		ln, err := srv.ListenTLS("tcp", ":443")
		if err == nil {
			go func() {
				s := &http.Server{Handler: gestore, TLSConfig: &tls.Config{MinVersion: tls.VersionTLS12}}
				errori <- s.Serve(ln)
			}()
			log.Printf("Con HTTPS (consigliato): https://%s", dns)
		} else {
			log.Printf("HTTPS non disponibile (%v): nella console Tailscale attiva MagicDNS e «HTTPS Certificates».", err)
		}
	}
	log.Print("Ponte acceso. Per spegnerlo chiudi questa finestra (o Ctrl+C).")

	select {
	case <-ctx.Done():
	case err := <-errori:
		if err != nil && !errors.Is(err, net.ErrClosed) {
			log.Printf("Errore del ponte: %v", err)
		}
	}
}
