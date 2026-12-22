package it.amicoen.leggio;

import android.content.ContentResolver;
import android.content.ContentValues;
import android.content.Intent;
import android.net.Uri;
import android.os.Build;
import android.os.Environment;
import android.provider.MediaStore;
import android.util.Base64;
import androidx.core.content.FileProvider;
import com.getcapacitor.JSObject;
import com.getcapacitor.Plugin;
import com.getcapacitor.PluginCall;
import com.getcapacitor.PluginMethod;
import com.getcapacitor.annotation.CapacitorPlugin;
import java.io.File;
import java.io.FileInputStream;
import java.io.FileOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;

/**
 * Salva in Musica/Leggio l'audio creato da «Ascolta e suona» e lo condivide.
 * Sa fare solo questo, e solo per le pagine dentro l'app: l'app apre anche la pagina del
 * PC, che non deve poter scrivere file sul telefono.
 * Uso: inizia({nome, tipo}), scrivi({dati}) a pezzi in base64, finisci(), condividi().
 */
@CapacitorPlugin(name = "Salvataggio")
public class SalvataggioPlugin extends Plugin {

    private File provvisorio;
    private OutputStream uscita;
    private String nome;
    private String tipo;
    private Uri ultimo;
    private String ultimoTipo;

    private void seDellApp(PluginCall call, Runnable lavoro) {
        getBridge().executeOnMainThread(() -> {
            String pagina = getBridge().getWebView().getUrl();
            if (pagina == null || !pagina.startsWith("http://localhost/")) {
                call.reject("Non permesso da questa pagina.");
                return;
            }
            getBridge().execute(lavoro);
        });
    }

    private void chiudi() {
        try {
            if (uscita != null) uscita.close();
        } catch (IOException e) {
            // il file provvisorio si butta comunque
        }
        uscita = null;
    }

    @PluginMethod
    public void inizia(PluginCall call) {
        seDellApp(call, () -> {
            String t = call.getString("tipo", "");
            if (!t.equals("audio/mpeg") && !t.equals("audio/wav")) {
                call.reject("Tipo di file non previsto.");
                return;
            }
            String n = call.getString("nome", "").replaceAll("[\\\\/:*?\"<>|\\p{Cntrl}\\s]+", " ").replaceAll("^[. ]+", "").trim();
            nome = (n.isEmpty() ? "Accompagnamento" : n.substring(0, Math.min(n.length(), 80)).trim()) + (t.equals("audio/wav") ? ".wav" : ".mp3");
            tipo = t;
            chiudi();
            provvisorio = new File(getContext().getCacheDir(), "esportazione.tmp");
            try {
                uscita = new FileOutputStream(provvisorio);
                call.resolve();
            } catch (IOException e) {
                call.reject("Il telefono non lascia scrivere il file.", e);
            }
        });
    }

    @PluginMethod
    public void scrivi(PluginCall call) {
        seDellApp(call, () -> {
            if (uscita == null) {
                call.reject("Nessun file aperto.");
                return;
            }
            try {
                uscita.write(Base64.decode(call.getString("dati", ""), Base64.DEFAULT));
                call.resolve();
            } catch (IOException | IllegalArgumentException e) {
                chiudi();
                provvisorio.delete();
                call.reject("Il telefono non ha salvato: memoria piena?", e);
            }
        });
    }

    @PluginMethod
    public void finisci(PluginCall call) {
        seDellApp(call, () -> {
            if (uscita == null) {
                call.reject("Nessun file aperto.");
                return;
            }
            chiudi();
            try {
                String dove = Build.VERSION.SDK_INT >= Build.VERSION_CODES.Q ? nellaMusica() : nellaCartellaDellApp();
                ultimoTipo = tipo;
                JSObject r = new JSObject();
                r.put("dove", dove);
                call.resolve(r);
            } catch (Exception e) {
                call.reject("Il telefono non ha salvato: memoria piena?", e);
            } finally {
                provvisorio.delete();
            }
        });
    }

    // Android 10 e successivi: la raccolta musicale, senza permessi. Se il nome c'è già,
    // Android aggiunge un numero.
    private String nellaMusica() throws IOException {
        ContentResolver r = getContext().getContentResolver();
        ContentValues v = new ContentValues();
        v.put(MediaStore.MediaColumns.DISPLAY_NAME, nome);
        v.put(MediaStore.MediaColumns.MIME_TYPE, tipo);
        v.put(MediaStore.MediaColumns.RELATIVE_PATH, Environment.DIRECTORY_MUSIC + "/Leggio");
        v.put(MediaStore.MediaColumns.IS_PENDING, 1);
        Uri u = r.insert(MediaStore.Audio.Media.getContentUri(MediaStore.VOLUME_EXTERNAL_PRIMARY), v);
        if (u == null) throw new IOException("niente voce nella raccolta");
        try (OutputStream o = r.openOutputStream(u)) {
            if (o == null) throw new IOException("niente uscita");
            copia(o);
        } catch (IOException e) {
            r.delete(u, null, null);
            throw e;
        }
        v.clear();
        v.put(MediaStore.MediaColumns.IS_PENDING, 0);
        r.update(u, v, null, null);
        ultimo = u;
        return "Musica/Leggio/" + nome;
    }

    // Android 8 e 9: la cartella dell'app, per non chiedere il permesso su tutta la memoria.
    private String nellaCartellaDellApp() throws IOException {
        File cartella = new File(getContext().getExternalFilesDir(null), "Leggio");
        if (!cartella.isDirectory() && !cartella.mkdirs()) throw new IOException("niente cartella");
        File f = new File(cartella, nome);
        try (OutputStream o = new FileOutputStream(f)) {
            copia(o);
        }
        ultimo = FileProvider.getUriForFile(getContext(), getContext().getPackageName() + ".fileprovider", f);
        return "cartella dell'app: usa «Condividi» per metterlo dove vuoi";
    }

    private void copia(OutputStream o) throws IOException {
        try (InputStream i = new FileInputStream(provvisorio)) {
            byte[] b = new byte[65536];
            for (int n; (n = i.read(b)) > 0; ) o.write(b, 0, n);
        }
    }

    @PluginMethod
    public void condividi(PluginCall call) {
        seDellApp(call, () -> {
            if (ultimo == null) {
                call.reject("Niente da condividere.");
                return;
            }
            Intent i = new Intent(Intent.ACTION_SEND);
            i.setType(ultimoTipo);
            i.putExtra(Intent.EXTRA_STREAM, ultimo);
            i.setClipData(android.content.ClipData.newRawUri("", ultimo));
            i.addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION);
            getActivity().runOnUiThread(() -> {
                getActivity().startActivity(Intent.createChooser(i, "Condividi"));
                call.resolve();
            });
        });
    }
}
