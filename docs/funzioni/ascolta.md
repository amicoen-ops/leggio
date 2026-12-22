# Ascolta e suona

## Cosa fa

Nell'app Android, **Ascolta e suona** sente dal microfono la musica che c'è intorno e mostra:

- **l'accordo di adesso**, grande, con il disegno per **ukulele**, **piano** o **basso**, e l'accordo che viene **poi**;
- **il giro di accordi**, costruito da solo mentre la musica si ripete, con la casella dell'accordo di adesso accesa. I pallini dicono quanto dura ogni accordo rispetto al più breve;
- **gli altri giri** del brano (strofa, ritornello…), fino a 6: la pagina segue la musica, oppure si tocca un giro per tenerlo fermo;
- la tonalità e gli ultimi accordi sentiti.

Gli accordi sono **sempre semplici**: solo maggiori e minori. Settime, sospese e simili diventano l'accordo semplice più vicino.

Tutto si calcola sul telefono: **non servono né il PC né internet**, e l'audio non viene registrato né inviato.

## Come si usa

1. Aprire Leggio e toccare **Ascolta e suona**.
2. Toccare **Ascolta**; la prima volta Android chiede il permesso per il microfono.
3. Tenere il telefono vicino alla cassa. L'accordo compare dopo 1-2 secondi; il giro quando si è ripetuto almeno due volte.
4. **Ferma** spegne il microfono e lascia il giro sullo schermo. **Nuovo brano** cancella tutto e riparte.

Se si passa a un'altra app il microfono si spegne da solo. Strumento e Do-Re-Mi restano scelti anche le volte dopo.

## Limiti

- L'accordo arriva con circa mezzo secondo di ritardo: conviene suonare seguendo il giro.
- Non è infallibile. Misura su 5 canzoni vere, con il microfono del telefono simulato (pochi bassi, eco, fruscio, volume basso) e confronto con gli accordi trovati da Leggio sul PC: accordo uguale nel 59-85% del tempo. Gli errori tipici sono accordi parenti (La♭m e Si) e, nel blues e nel rock con molte settime, maggiore e minore scambiati.
- Il giro va bene se la musica si ripete a tempo. Con cambi di velocità, medley o brani senza ripetizioni restano solo l'accordo di adesso e gli ultimi sentiti.
- Suonare molto vicino al telefono fa riconoscere quello che si suona e non il brano.
- Solo app Android. Nella pagina servita dal PC non c'è: il browser non dà il microfono alle pagine in HTTP.

## Parte tecnica

- `app/ascolta.html` e `app/ascolta/`:
  - `pagina.js` schermata e microfono (`echoCancellation`, `noiseSuppression` e `autoGainControl` spenti);
  - `microfono-worklet.js` passa i campioni al lavoratore;
  - `lavoratore.js` (Worker) fa un'analisi ogni 0,5 s e cerca il giro ogni 2 s;
  - `spettro.js` CQT come librosa (144 bande, passo 2048/22050 s) su audio a ~6 kHz, con il livello medio riportato a un valore fisso: senza, a volume basso la rete sbaglia quasi tutto;
  - `giro.js` linea del tempo (90 s), periodo per autosomiglianza delle probabilità, media delle ultime ripetizioni, accordi con Viterbi ad anello;
  - `armonia.js` nomi, tonalità, posizioni sugli strumenti; `disegni.js` SVG;
  - `accordi.onnx` rete BTC con 25 classi (7 MB, pesi a 16 bit), ingresso `cqt` 1×108×144, uscita `prob` 1×108×25.
- ONNX Runtime Web si copia in `app/vendor/onnxruntime/` con `npm run prepara` (lo fa anche `npm run sync` e il workflow «Compila APK»).
- Il microfono richiede una pagina sicura: `http://localhost` dell'app lo è. Permessi in `AndroidManifest.xml`: `RECORD_AUDIO`, `MODIFY_AUDIO_SETTINGS`.
- Test: `www/test/app-ascolta.test.js`; prova completa con microfono finto e rete spenta in `pc/tests/test_e2e_ascolta.py` (`-m e2e`, dopo `npm ci && npm run prepara`).
