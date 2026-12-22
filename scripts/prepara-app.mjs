// Copia ONNX Runtime Web (da node_modules) dentro l'app: serve all'ascolto dal microfono.
// Non sta nel repository perché pesa ~15 MB; lo fa anche il workflow «Compila APK».
import { copyFileSync, mkdirSync } from "node:fs";

const da = new URL("../node_modules/onnxruntime-web/", import.meta.url);
const a = new URL("../app/vendor/onnxruntime/", import.meta.url);
mkdirSync(a, { recursive: true });
// .js e non .mjs: la WebView riconosce di sicuro il tipo
copyFileSync(new URL("dist/ort.wasm.bundle.min.mjs", da), new URL("ort.js", a));
copyFileSync(new URL("dist/ort-wasm-simd-threaded.wasm", da), new URL("ort.wasm", a));
