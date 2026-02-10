package com.example.lostfound;

import android.os.Bundle;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import androidx.appcompat.app.AppCompatActivity;

public class MainActivity extends AppCompatActivity {

    private WebView webView;

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        setContentView(R.layout.activity_main); // activity_main.xml reference

        webView = findViewById(R.id.webview);
        webView.setWebViewClient(new WebViewClient()); // links app me hi open hon
        webView.getSettings().setJavaScriptEnabled(true); // JS enable karna
        webView.loadUrl("http://192.168.0.43:5000"); // yahan apni website ka URL
    }

    @Override
    public void onBackPressed() {   
        if (webView.canGoBack()) {
            webView.goBack();
        } else {
            super.onBackPressed();
        }
    }
}
