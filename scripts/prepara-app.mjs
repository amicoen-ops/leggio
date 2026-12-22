// Copia ONNX Runtime Web (da node_modules) dentro l'app: serve all'ascolto dal microfono.
// Non sta nel repository perché pesa ~15 MB; lo fa anche il workflow «Compila APK».
import { copyFileSync, mkdirSync } from "node:fs";

const da = new URL("../node_modules/onnxruntime-web/", import.meta.url);
const a = new URL("../app/vendor/onnxruntime/", import.meta.url);
mkdirSync(a, { recursive: true });
// .js e non .mjs: la WebView riconosce di sicuro il tipo
copyFileSync(new URL("dist/ort.wasm.bundle.min.mjs", da), new URL("ort.js", a));
copyFileSync(new URL("dist/ort-wasm-simd-threaded.wasm", da), new URL("ort.wasm", a));

// SoundTouch JS (LGPL): mette a tempo i loop. È lo stesso file usato dalla pagina del PC.
const st = new URL("../app/vendor/soundtouch/", import.meta.url);
mkdirSync(st, { recursive: true });
for (const f of ["soundtouch.js", "LICENSE"]) copyFileSync(new URL(`../www/vendor/soundtouch/${f}`, import.meta.url), new URL(f, st));

// lamejs (LGPL): accompagnamento in MP3.
const mp3 = new URL("../app/vendor/lamejs/", import.meta.url), lame = new URL("../node_modules/@breezystack/lamejs/", import.meta.url);
mkdirSync(mp3, { recursive: true });
copyFileSync(new URL("dist/lamejs.js", lame), new URL("lamejs.js", mp3));
copyFileSync(new URL("LICENSE", lame), new URL("LICENSE", mp3));
