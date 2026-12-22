package it.amicoen.leggio;

import android.content.Context;
import android.os.Bundle;
import android.print.PrintAttributes;
import android.print.PrintManager;
import android.view.View;
import android.webkit.JavascriptInterface;
import android.webkit.WebView;
import android.view.WindowManager;
import androidx.activity.EdgeToEdge;
import androidx.core.graphics.Insets;
import androidx.core.view.ViewCompat;
import androidx.core.view.WindowInsetsCompat;
import com.getcapacitor.BridgeActivity;

public class MainActivity extends BridgeActivity {

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        registerPlugin(SalvataggioPlugin.class);
        super.onCreate(savedInstanceState);
        EdgeToEdge.enable(this);
        // sul leggio lo schermo non si deve spegnere mentre l'app è aperta
        getWindow().addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
        // la pagina del PC non conosce le barre di sistema: la si tiene fuori da
        // barra di stato, barra di navigazione e tastiera
        View pagina = findViewById(android.R.id.content);
        ViewCompat.setOnApplyWindowInsetsListener(pagina, (v, insets) -> {
            Insets barre = insets.getInsets(WindowInsetsCompat.Type.systemBars()
                    | WindowInsetsCompat.Type.displayCutout()
                    | WindowInsetsCompat.Type.ime());
            v.setPadding(barre.left, barre.top, barre.right, barre.bottom);
            return WindowInsetsCompat.CONSUMED;
        });
        // la WebView non ha window.print(): la pagina «Stampa / PDF» chiama
        // LeggioAndroid.stampa(titolo) e si apre la stampa di Android («Salva come PDF»)
        getBridge().getWebView().addJavascriptInterface(new Stampa(), "LeggioAndroid");
    }

    private class Stampa {
        @JavascriptInterface
        public void stampa(String titolo) {
            runOnUiThread(() -> {
                String nome = (titolo == null || titolo.trim().isEmpty()) ? "Leggio" : titolo.trim();
                WebView pagina = getBridge().getWebView();
                PrintManager stampante = (PrintManager) getSystemService(Context.PRINT_SERVICE);
                stampante.print(nome, pagina.createPrintDocumentAdapter(nome),
                        new PrintAttributes.Builder().setMediaSize(PrintAttributes.MediaSize.ISO_A4).build());
            });
        }
    }
}
