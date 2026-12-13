package br.dev.odevfigueiredo.survivalserver;

import static br.dev.odevfigueiredo.survivalserver.ClientViews.*;

import android.app.Activity;
import android.app.AlertDialog;
import android.content.ActivityNotFoundException;
import android.content.Context;
import android.content.Intent;
import android.content.SharedPreferences;
import android.net.Uri;
import android.net.http.SslError;
import android.os.Build;
import android.os.Bundle;
import android.provider.DocumentsContract;
import android.text.InputType;
import android.view.Gravity;
import android.view.View;
import android.view.ViewGroup;
import android.view.WindowInsets;
import android.view.inputmethod.InputMethodManager;
import android.webkit.CookieManager;
import android.webkit.SslErrorHandler;
import android.webkit.URLUtil;
import android.webkit.ValueCallback;
import android.webkit.WebChromeClient;
import android.webkit.WebResourceError;
import android.webkit.WebResourceRequest;
import android.webkit.WebResourceResponse;
import android.webkit.WebSettings;
import android.webkit.WebStorage;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.widget.CheckBox;
import android.widget.EditText;
import android.widget.FrameLayout;
import android.widget.ImageView;
import android.widget.LinearLayout;
import android.widget.ProgressBar;
import android.widget.ScrollView;
import android.widget.TextView;
import android.widget.Toast;

import org.json.JSONObject;

import java.io.ByteArrayInputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.net.HttpURLConnection;
import java.net.URI;
import java.net.URLDecoder;
import java.util.ArrayList;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

import javax.net.ssl.SSLException;

public final class MainActivity extends Activity {
    private static final int PICK_UPLOAD = 101;
    private static final int SAVE_DOWNLOAD = 102;
    private static final String AUTHORIZED_DOWNLOAD =
            "/api/(?:files/[a-f0-9]{32}/(?:download|view)|manifest/download|ruby4-family/pin/download)";

    private final ExecutorService network = Executors.newFixedThreadPool(2);
    private ClientViews ui;
    private SharedPreferences preferences;
    private FrameLayout frame;
    private LinearLayout portal;
    private FrameLayout portalBody;
    private ScrollView settingsPanel;
    private WebView web;
    private WebView preview;
    private View customMedia;
    private WebChromeClient.CustomViewCallback mediaCallback;
    private EditText addressField;
    private TextView connectButton;
    private TextView feedback;
    private ProgressBar portalProgress;
    private CheckBox autoConnect;
    private volatile ServerAddress active;
    private int probeGeneration;
    private ValueCallback<Uri[]> uploadCallback;
    private Download pendingDownload;

    private static final class Download {
        private final ServerAddress address;
        private final String url;
        private final String cookie;

        private Download(ServerAddress address, String url, String cookie) {
            this.address = address;
            this.url = url;
            this.cookie = cookie;
        }
    }

    @Override
    protected void onCreate(Bundle state) {
        super.onCreate(state);
        preferences = getSharedPreferences("connection", Context.MODE_PRIVATE);
        ui = new ClientViews(this);
        frame = new FrameLayout(this);
        frame.setBackgroundColor(BACKGROUND);
        if (Build.VERSION.SDK_INT >= 30) {
            getWindow().setDecorFitsSystemWindows(false);
            frame.setOnApplyWindowInsetsListener((view, insets) -> {
                var system = insets.getInsets(WindowInsets.Type.systemBars() | WindowInsets.Type.displayCutout());
                var keyboard = insets.getInsets(WindowInsets.Type.ime());
                view.setPadding(system.left, system.top, system.right, Math.max(system.bottom, keyboard.bottom));
                return insets;
            });
        }
        setContentView(frame);
        if (Build.VERSION.SDK_INT >= 33) {
            getOnBackInvokedDispatcher().registerOnBackInvokedCallback(
                    android.window.OnBackInvokedDispatcher.PRIORITY_DEFAULT, this::handleBack);
        }
        WebView.setWebContentsDebuggingEnabled(false);
        CookieManager.getInstance().setAcceptCookie(true);
        showSettings("");
        if (autoConnect.isChecked() && !addressField.getText().toString().trim().isEmpty()) {
            try {
                checkServer(ServerAddress.parse(addressField.getText().toString()));
            } catch (IllegalArgumentException error) {
                setFeedback("Revise o endereço salvo.", true);
            }
        }
    }

    private void showSettings(String message) {
        probeGeneration++;
        if (settingsPanel != null) frame.removeView(settingsPanel);
        settingsPanel = new ScrollView(this);
        settingsPanel.setFillViewport(true);
        settingsPanel.setBackgroundColor(BACKGROUND);
        settingsPanel.setFocusableInTouchMode(true);
        settingsPanel.setDescendantFocusability(ViewGroup.FOCUS_BEFORE_DESCENDANTS);

        FrameLayout wrapper = new FrameLayout(this) {
            @Override
            protected void onMeasure(int width, int height) {
                View child = getChildAt(0);
                if (child != null) child.getLayoutParams().width = Math.min(MeasureSpec.getSize(width), ui.dp(520));
                super.onMeasure(width, height);
            }
        };
        LinearLayout page = ui.column();
        page.setPadding(ui.dp(24), ui.dp(24), ui.dp(24), ui.dp(28));
        wrapper.addView(page, new FrameLayout.LayoutParams(-1, -2, Gravity.TOP | Gravity.CENTER_HORIZONTAL));
        settingsPanel.addView(wrapper);

        LinearLayout brand = ui.row();
        brand.addView(logo(), new LinearLayout.LayoutParams(ui.dp(52), ui.dp(52)));
        TextView name = ui.label("SURVIVAL SERVER", 14, TEXT, true);
        name.setLetterSpacing(.16f);
        name.setPadding(ui.dp(13), 0, 0, 0);
        brand.addView(name, new LinearLayout.LayoutParams(0, -2, 1));
        if (portal != null) brand.addView(ui.icon("×", "Voltar ao portal", this::hideSettings));
        ui.add(page, brand, 0);
        TextView heading = ui.label(portal == null ? "Conectar ao servidor" : "Configurações do app", 32, TEXT, true);
        if (Build.VERSION.SDK_INT >= 28) heading.setAccessibilityHeading(true);
        ui.add(page, heading, 24);
        ui.add(page, ui.label("Use o endereço do Raspberry Pi com o celular no mesmo Wi-Fi ou hotspot.",
                16, MUTED, false), 8);

        LinearLayout card = ui.column();
        card.setPadding(ui.dp(18), ui.dp(18), ui.dp(18), ui.dp(18));
        card.setBackground(ui.background(SURFACE, BORDER, 20));
        ui.add(page, card, 22);

        TextView fieldLabel = ui.label("Endereço do servidor", 14, TEXT, true);
        ui.add(card, fieldLabel, 0);
        addressField = new EditText(this);
        addressField.setId(View.generateViewId());
        fieldLabel.setLabelFor(addressField.getId());
        addressField.setTextSize(16);
        addressField.setTextColor(TEXT);
        addressField.setHintTextColor(MUTED);
        addressField.setHint("IPv4 ou endereço HTTPS");
        addressField.setSingleLine(true);
        addressField.setInputType(InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_VARIATION_URI);
        addressField.setImeOptions(android.view.inputmethod.EditorInfo.IME_ACTION_GO);
        addressField.setImportantForAutofill(View.IMPORTANT_FOR_AUTOFILL_NO);
        addressField.setSaveEnabled(false);
        addressField.setMinimumHeight(ui.dp(52));
        addressField.setPadding(ui.dp(13), 0, ui.dp(13), 0);
        addressField.setBackground(ui.background(BACKGROUND, BORDER, 12));
        addressField.setText(active == null ? preferences.getString("origin", "") : active.origin);
        addressField.setSelectAllOnFocus(true);
        addressField.setOnEditorActionListener((v, action, event) -> {
            if (action != android.view.inputmethod.EditorInfo.IME_ACTION_GO) return false;
            connectFromForm();
            return true;
        });
        ui.add(card, addressField, 9);
        ui.add(card, ui.label("Se o servidor usa HTTPS, inclua https:// e a porta do portal.", 13, MUTED, false), 9);

        autoConnect = new CheckBox(this);
        autoConnect.setText(R.string.reconnect);
        autoConnect.setTextColor(TEXT);
        autoConnect.setTextSize(14);
        autoConnect.setMinHeight(ui.dp(48));
        autoConnect.setChecked(preferences.getBoolean("auto_connect", true));
        autoConnect.setOnCheckedChangeListener((button, checked) ->
                preferences.edit().putBoolean("auto_connect", checked).apply());
        ui.add(card, autoConnect, 8);
        connectButton = ui.button(portal == null ? "Conectar e entrar" : "Verificar conexão", true, this::connectFromForm);
        ui.add(card, connectButton, 7);

        feedback = ui.label("", 14, MUTED, true);
        feedback.setAccessibilityLiveRegion(View.ACCESSIBILITY_LIVE_REGION_POLITE);
        ui.add(card, feedback, 10);
        setFeedback(message, !message.isEmpty());

        if (portal != null) {
            ui.add(page, ui.button("Configurações do servidor", false, () -> {
                closePreview();
                hideSettings();
                web.loadUrl(active.origin + "/#settings");
            }), 16);
        }
        if (preferences.contains("origin")) {
            ui.add(page, ui.button("Remover conexão deste aparelho", false, this::forgetConnection), 10);
        }
        ui.add(page, ui.label("Entre com a conta criada no Survival Server.", 13, MUTED, false), 17);
        if (portal != null) portal.setVisibility(View.INVISIBLE);
        frame.addView(settingsPanel, new FrameLayout.LayoutParams(-1, -1));
        settingsPanel.requestFocus();
    }

    private ImageView logo() {
        ImageView logo = new ImageView(this);
        logo.setImageResource(R.drawable.ic_survival);
        logo.setImportantForAccessibility(View.IMPORTANT_FOR_ACCESSIBILITY_NO);
        return logo;
    }

    private void setFeedback(String text, boolean error) {
        if (feedback == null) return;
        feedback.setText(text);
        feedback.setTextColor(error ? ERROR : MUTED);
        feedback.setVisibility(text.isEmpty() ? View.GONE : View.VISIBLE);
    }

    private void hideSettings() {
        probeGeneration++;
        if (settingsPanel != null) frame.removeView(settingsPanel);
        settingsPanel = null;
        if (portal != null) portal.setVisibility(View.VISIBLE);
    }

    private void connectFromForm() {
        if (!connectButton.isEnabled()) return;
        ServerAddress address;
        try {
            address = ServerAddress.parse(addressField.getText().toString());
        } catch (IllegalArgumentException error) {
            setFeedback("Endereço inválido. Informe um IPv4 local com a porta ou uma origem HTTPS.", true);
            return;
        }
        ((InputMethodManager) getSystemService(INPUT_METHOD_SERVICE))
                .hideSoftInputFromWindow(addressField.getWindowToken(), 0);
        String saved = preferences.getString("origin", "");
        if (!address.https && !address.origin.equals(saved)) {
            new AlertDialog.Builder(this)
                    .setTitle("Conexão HTTP local")
                    .setMessage("HTTP transmite usuário, senha e arquivos sem criptografia. Continue somente em uma rede em que você confia.")
                    .setNegativeButton("Cancelar", null)
                    .setPositiveButton("Usar HTTP", (dialog, which) -> checkServer(address))
                    .show();
        } else {
            checkServer(address);
        }
    }

    private void checkServer(ServerAddress address) {
        final int generation = ++probeGeneration;
        connectButton.setEnabled(false);
        connectButton.setAlpha(.6f);
        setFeedback("Verificando o servidor…", false);
        network.execute(() -> {
            HttpURLConnection connection = null;
            try {
                connection = ServerRequest.open(address, address.origin + "/api/health", null);
                JSONObject response = ServerRequest.json(connection);
                if (!response.optBoolean("ok") || !"Survival Server".equals(response.optString("name"))) {
                    throw new IOException("A resposta não é do Survival Server.");
                }
                String version = response.optString("version");
                runOnUiThread(() -> {
                    if (isFinishing() || isDestroyed() || generation != probeGeneration) return;
                    String previous = preferences.getString("origin", "");
                    boolean changed = !previous.isEmpty() && !previous.equals(address.origin);
                    boolean reconnect = autoConnect.isChecked();
                    Runnable open = () -> {
                        if (isFinishing() || isDestroyed() || generation != probeGeneration) return;
                        preferences.edit().putString("origin", address.origin)
                                .putBoolean("auto_connect", reconnect).apply();
                        displayPortal(address, version);
                    };
                    if (changed) {
                        disposePortal();
                        CookieManager.getInstance().removeAllCookies(ignored -> open.run());
                    } else open.run();
                });
            } catch (Exception error) {
                String message = error instanceof SSLException
                        ? "O certificado HTTPS não é confiável ou não corresponde ao endereço."
                        : "Servidor indisponível. Confira o endereço, a porta e a rede Wi-Fi.";
                runOnUiThread(() -> {
                    if (isFinishing() || isDestroyed() || generation != probeGeneration) return;
                    connectButton.setEnabled(true);
                    connectButton.setAlpha(1f);
                    setFeedback(message, true);
                });
            } finally {
                if (connection != null) connection.disconnect();
            }
        });
    }

    private void displayPortal(ServerAddress address, String version) {
        disposePortal();
        active = address;
        portal = ui.column();
        portal.setBackgroundColor(BACKGROUND);
        LinearLayout bar = ui.row();
        bar.setBackgroundColor(ui.ruby);
        bar.setPadding(ui.dp(12), ui.dp(4), ui.dp(5), ui.dp(4));
        bar.setMinimumHeight(ui.dp(62));
        bar.addView(logo(), new LinearLayout.LayoutParams(ui.dp(36), ui.dp(36)));
        LinearLayout words = ui.column();
        words.setPadding(ui.dp(10), 0, 0, 0);
        words.addView(ui.label("Survival Server", 16, ui.onRuby, true));
        boolean showVersion = version.matches("[0-9A-Za-z.\\-]{1,24}");
        words.addView(ui.label(showVersion ? "Servidor local • " + version : "Conexão local", 12, MINT, false));
        bar.addView(words, new LinearLayout.LayoutParams(0, -2, 1));
        bar.addView(ui.icon("↻", "Atualizar portal", () -> web.reload()));
        bar.addView(ui.icon("⚙", "Configurações do app", () -> showSettings("")));
        portal.addView(bar);

        portalProgress = new ProgressBar(this, null, android.R.attr.progressBarStyleHorizontal);
        portalProgress.setMax(100);
        portalProgress.setVisibility(View.GONE);
        portalProgress.setProgressTintList(android.content.res.ColorStateList.valueOf(ui.ruby));
        portalProgress.setProgressBackgroundTintList(android.content.res.ColorStateList.valueOf(ui.onRuby));
        portal.addView(portalProgress, new LinearLayout.LayoutParams(-1, ui.dp(3)));

        portalBody = new FrameLayout(this);
        portal.addView(portalBody, new LinearLayout.LayoutParams(-1, 0, 1));
        web = createWebView(true);
        portalBody.addView(web, new FrameLayout.LayoutParams(-1, -1));
        frame.addView(portal, 0, new FrameLayout.LayoutParams(-1, -1));
        hideSettings();
        web.loadUrl(address.origin + "/");
    }

    private WebView createWebView(boolean primary) {
        WebView view = new WebView(this);
        view.setBackgroundColor(BACKGROUND);
        WebSettings options = view.getSettings();
        options.setJavaScriptEnabled(primary);
        options.setDomStorageEnabled(primary);
        options.setSupportMultipleWindows(primary);
        options.setJavaScriptCanOpenWindowsAutomatically(false);
        options.setAllowFileAccess(false);
        options.setAllowContentAccess(false);
        options.setMixedContentMode(WebSettings.MIXED_CONTENT_NEVER_ALLOW);
        options.setMediaPlaybackRequiresUserGesture(true);
        options.setCacheMode(WebSettings.LOAD_NO_CACHE);
        options.setUserAgentString(options.getUserAgentString() + " SurvivalServerAndroid/1.0");
        CookieManager.getInstance().setAcceptThirdPartyCookies(view, false);
        view.setWebViewClient(new PortalClient(primary));
        if (primary) view.setWebChromeClient(new PortalChrome());
        view.setDownloadListener((url, agent, disposition, mime, size) -> {
            if (mime != null && mime.startsWith("application/pdf") && url != null &&
                    url.matches(".*/api/files/[a-f0-9]{32}/view")) {
                openPdf(url, disposition);
            } else {
                selectDownload(url, disposition, mime);
            }
        });
        return view;
    }

    private final class PortalClient extends WebViewClient {
        private final boolean primary;

        private PortalClient(boolean primary) {
            this.primary = primary;
        }

        @Override
        public boolean shouldOverrideUrlLoading(WebView view, WebResourceRequest request) {
            Uri url = request.getUrl();
            if (active != null && active.matches(url.toString())) return false;
            if (primary && request.isForMainFrame() && request.hasGesture()) externalLink(url);
            return true;
        }

        @Override
        public WebResourceResponse shouldInterceptRequest(WebView view, WebResourceRequest request) {
            Uri url = request.getUrl();
            ServerAddress endpoint = active;
            if (endpoint != null && endpoint.matches(url.toString())) return null;
            if ("blob".equals(url.getScheme()) || "data".equals(url.getScheme())) return null;
            return new WebResourceResponse("text/plain", "UTF-8", 403, "Blocked",
                    java.util.Collections.emptyMap(), new ByteArrayInputStream(new byte[0]));
        }

        @Override
        public void onReceivedSslError(WebView view, SslErrorHandler handler, SslError error) {
            handler.cancel();
            if (primary && view == web) showSettings("Certificado HTTPS recusado pelo Android.");
            if (!primary && view == preview) {
                closePreview();
                message("Certificado HTTPS recusado pelo Android.");
            }
        }

        @Override
        public void onReceivedError(WebView view, WebResourceRequest request, WebResourceError error) {
            if (primary && view == web && request.isForMainFrame() && settingsPanel == null &&
                    "/".equals(request.getUrl().getPath())) showSettings("O portal ficou indisponível. Verifique a conexão.");
        }

        @Override
        public boolean onRenderProcessGone(WebView view, android.webkit.RenderProcessGoneDetail detail) {
            if (primary && view == web) {
                disposePortal();
                showSettings("O portal foi interrompido. Conecte novamente.");
            } else if (view == preview) {
                closePreview();
            } else {
                view.destroy();
            }
            return true;
        }
    }

    private final class PortalChrome extends WebChromeClient {
        @Override
        public void onProgressChanged(WebView view, int progress) {
            if (view != web || portalProgress == null) return;
            portalProgress.setProgress(progress);
            portalProgress.setVisibility(progress >= 100 ? View.GONE : View.VISIBLE);
        }

        @Override
        public boolean onCreateWindow(WebView view, boolean dialog, boolean gesture, android.os.Message result) {
            if (!gesture || view != web) return false;
            WebView popup = new WebView(MainActivity.this);
            final boolean[] forwarded = {false};
            popup.getSettings().setBlockNetworkLoads(true);
            popup.setWebViewClient(new WebViewClient() {
                @Override
                public boolean shouldOverrideUrlLoading(WebView ignored, WebResourceRequest request) {
                    Uri link = request.getUrl();
                    if (forwarded[0] || "about".equals(link.getScheme())) return true;
                    forwarded[0] = true;
                    frame.post(() -> {
                        popup.destroy();
                        if (view != web || active == null) return;
                        if (active.matches(link.toString())) openPreview(link);
                        else externalLink(link);
                    });
                    return true;
                }
            });
            WebView.WebViewTransport transport = (WebView.WebViewTransport) result.obj;
            transport.setWebView(popup);
            result.sendToTarget();
            frame.postDelayed(() -> {
                if (!forwarded[0]) {
                    forwarded[0] = true;
                    popup.destroy();
                }
            }, 5000);
            return true;
        }

        @Override
        public boolean onShowFileChooser(WebView view, ValueCallback<Uri[]> callback, FileChooserParams request) {
            if (view != web || active == null || !active.matches(view.getUrl())) return false;
            if (uploadCallback != null) uploadCallback.onReceiveValue(null);
            uploadCallback = callback;
            try {
                startActivityForResult(request.createIntent(), PICK_UPLOAD);
            } catch (ActivityNotFoundException error) {
                uploadCallback = null;
                callback.onReceiveValue(null);
                message("Seletor de arquivos indisponível.");
            }
            return true;
        }

        @Override
        public void onShowCustomView(View view, CustomViewCallback callback) {
            if (customMedia != null) {
                callback.onCustomViewHidden();
                return;
            }
            customMedia = view;
            mediaCallback = callback;
            frame.addView(view, new FrameLayout.LayoutParams(-1, -1));
        }

        @Override
        public void onHideCustomView() {
            closeMedia();
        }
    }

    private void closeMedia() {
        if (customMedia == null) return;
        frame.removeView(customMedia);
        customMedia = null;
        WebChromeClient.CustomViewCallback callback = mediaCallback;
        mediaCallback = null;
        callback.onCustomViewHidden();
    }

    private void openPreview(Uri link) {
        if (active == null || !active.matches(link.toString())) return;
        String path = link.getPath();
        if (path == null || !path.matches("/api/files/[a-f0-9]{32}/view")) {
            if (path != null && path.matches(AUTHORIZED_DOWNLOAD)) selectDownload(link.toString(), null, null);
            else web.loadUrl(link.toString());
            return;
        }
        closePreview();
        preview = createWebView(false);
        LinearLayout panel = ui.column();
        panel.setBackgroundColor(BACKGROUND);
        LinearLayout controls = ui.row();
        controls.setBackgroundColor(ui.ruby);
        controls.addView(ui.icon("‹", "Voltar à biblioteca", this::closePreview));
        TextView title = ui.label("Visualização do arquivo", 16, TEXT, true);
        controls.addView(title, new LinearLayout.LayoutParams(0, -2, 1));
        controls.addView(ui.icon("↓", "Salvar arquivo", () -> selectDownload(link.toString(), null, null)));
        panel.addView(controls, new LinearLayout.LayoutParams(-1, ui.dp(54)));
        panel.addView(preview, new LinearLayout.LayoutParams(-1, 0, 1));
        portalBody.addView(panel, new FrameLayout.LayoutParams(-1, -1));
        web.setVisibility(View.INVISIBLE);
        preview.loadUrl(link.toString());
    }

    private void closePreview() {
        if (preview == null) return;
        ViewGroup parent = (ViewGroup) preview.getParent();
        if (portalBody != null) portalBody.removeView(parent);
        parent.removeView(preview);
        preview.stopLoading();
        preview.destroy();
        preview = null;
        if (web != null) web.setVisibility(View.VISIBLE);
    }

    private void externalLink(Uri url) {
        if (!"https".equalsIgnoreCase(url.getScheme()) && !"http".equalsIgnoreCase(url.getScheme())) return;
        if (url.getHost() == null || url.getUserInfo() != null) return;
        if ("http".equalsIgnoreCase(url.getScheme())) {
            try {
                ServerAddress.parse("http://" + url.getEncodedAuthority());
            } catch (IllegalArgumentException error) {
                return;
            }
        }
        new AlertDialog.Builder(this)
                .setTitle("Abrir outro serviço")
                .setMessage("O link abre no navegador do aparelho.")
                .setNegativeButton("Cancelar", null)
                .setPositiveButton("Abrir", (dialog, which) -> {
                    try {
                        startActivity(new Intent(Intent.ACTION_VIEW, url).addCategory(Intent.CATEGORY_BROWSABLE));
                    } catch (ActivityNotFoundException error) {
                        message("Nenhum navegador disponível neste aparelho.");
                    }
                }).show();
    }

    private Download authorizeDownload(String url) {
        ServerAddress endpoint = active;
        if (endpoint == null || url == null || !endpoint.matches(url)) return null;
        String path = URI.create(url).getRawPath();
        if (path == null || !path.matches(AUTHORIZED_DOWNLOAD)) return null;
        String cookie = CookieManager.getInstance().getCookie(url);
        if (cookie == null || cookie.trim().isEmpty()) return null;
        return new Download(endpoint, url, cookie);
    }

    private String safeDownloadName(String url, String disposition, String mime) {
        String name = null;
        if (disposition != null) {
            java.util.regex.Matcher encoded = java.util.regex.Pattern.compile(
                    "filename\\*=UTF-8''([^;]+)", java.util.regex.Pattern.CASE_INSENSITIVE).matcher(disposition);
            if (encoded.find()) {
                try {
                    name = URLDecoder.decode(encoded.group(1).replace("+", "%2B"), "UTF-8");
                } catch (IllegalArgumentException | java.io.UnsupportedEncodingException ignored) {
                    // The platform fallback uses the URL and MIME type.
                }
            }
        }
        if (name == null) name = URLUtil.guessFileName(url, disposition, mime);
        name = name.replaceAll("[\\\\/\\p{Cntrl}]", "_").trim();
        return name.isEmpty() || name.equals(".") || name.equals("..") ? "arquivo-survival" : name;
    }

    private void selectDownload(String url, String disposition, String mime) {
        Download download = authorizeDownload(url);
        if (download == null) {
            message("Entre no servidor para salvar esse arquivo.");
            return;
        }
        if (pendingDownload != null) return;
        pendingDownload = download;
        Intent picker = new Intent(Intent.ACTION_CREATE_DOCUMENT);
        picker.addCategory(Intent.CATEGORY_OPENABLE);
        picker.setType(mime != null && mime.matches("[\\w.+-]+/[\\w.+-]+") ? mime : "application/octet-stream");
        picker.putExtra(Intent.EXTRA_TITLE, safeDownloadName(url, disposition, mime));
        try {
            startActivityForResult(picker, SAVE_DOWNLOAD);
        } catch (ActivityNotFoundException error) {
            pendingDownload = null;
            message("Seletor de destino indisponível.");
        }
    }

    private void saveDownload(Download download, Uri destination) {
        message("Salvando arquivo…");
        network.execute(() -> {
            HttpURLConnection connection = null;
            try {
                connection = ServerRequest.open(download.address, download.url, download.cookie);
                if (connection.getResponseCode() != 200) throw new IOException("Sessão expirada ou arquivo indisponível.");
                try (InputStream input = connection.getInputStream();
                     OutputStream output = getContentResolver().openOutputStream(destination, "wt")) {
                    if (output == null) throw new IOException("Destino indisponível.");
                    ServerRequest.copy(input, output, Long.MAX_VALUE);
                }
                runOnUiThread(() -> message("Arquivo salvo."));
            } catch (IOException | SecurityException error) {
                try {
                    DocumentsContract.deleteDocument(getContentResolver(), destination);
                } catch (Exception ignored) {
                    // Some storage providers cannot remove a partial document.
                }
                runOnUiThread(() -> message("Falha ao salvar. Confira a sessão e o destino."));
            } finally {
                if (connection != null) connection.disconnect();
            }
        });
    }

    private void openPdf(String url, String disposition) {
        if (authorizeDownload(url) == null) {
            message("Entre no servidor para abrir esse PDF.");
            return;
        }
        closePreview();
        new AlertDialog.Builder(this)
                .setTitle("Documento PDF")
                .setMessage("Salve o arquivo no aparelho para abrir no seu leitor de PDF.")
                .setNegativeButton("Cancelar", null)
                .setPositiveButton("Salvar PDF", (dialog, which) -> selectDownload(url, disposition, "application/pdf"))
                .show();
    }

    @Override
    @SuppressWarnings("deprecation")
    protected void onActivityResult(int request, int result, Intent data) {
        super.onActivityResult(request, result, data);
        if (request == PICK_UPLOAD && uploadCallback != null) {
            ValueCallback<Uri[]> callback = uploadCallback;
            uploadCallback = null;
            Uri[] selected = WebChromeClient.FileChooserParams.parseResult(result, data);
            ArrayList<Uri> items = new ArrayList<>();
            if (selected != null) {
                for (Uri item : selected) if ("content".equals(item.getScheme())) items.add(item);
            }
            callback.onReceiveValue(items.isEmpty() ? null : items.toArray(new Uri[0]));
        }
        if (request == SAVE_DOWNLOAD) {
            Download download = pendingDownload;
            pendingDownload = null;
            if (download != null && result == RESULT_OK && data != null && data.getData() != null &&
                    "content".equals(data.getData().getScheme())) saveDownload(download, data.getData());
        }
    }

    private void forgetConnection() {
        new AlertDialog.Builder(this)
                .setTitle("Remover conexão?")
                .setMessage("O endereço e a sessão serão apagados deste aparelho.")
                .setNegativeButton("Cancelar", null)
                .setPositiveButton("Remover", (dialog, which) -> {
                    String origin = preferences.getString("origin", "");
                    preferences.edit().remove("origin").apply();
                    probeGeneration++;
                    disposePortal();
                    active = null;
                    if (!origin.isEmpty()) WebStorage.getInstance().deleteOrigin(origin);
                    CookieManager.getInstance().removeAllCookies(ignored -> {
                        CookieManager.getInstance().flush();
                        if (!isFinishing() && !isDestroyed()) showSettings("");
                    });
                }).show();
    }

    private void disposePortal() {
        closeMedia();
        closePreview();
        if (uploadCallback != null) {
            uploadCallback.onReceiveValue(null);
            uploadCallback = null;
        }
        if (portal != null) frame.removeView(portal);
        if (web != null) {
            ((ViewGroup) web.getParent()).removeView(web);
            web.stopLoading();
            web.destroy();
        }
        web = null;
        portal = null;
        portalBody = null;
    }

    @SuppressWarnings("deprecation")
    @Override
    @android.annotation.SuppressLint("GestureBackNavigation")
    public void onBackPressed() {
        handleBack();
    }

    private void handleBack() {
        if (customMedia != null) closeMedia();
        else if (settingsPanel != null && portal != null) hideSettings();
        else if (preview != null) closePreview();
        else if (web != null && web.canGoBack()) web.goBack();
        else if (portal != null && settingsPanel == null) showSettings("");
        else finish();
    }

    private void message(String text) {
        if (!isFinishing() && !isDestroyed()) Toast.makeText(this, text, Toast.LENGTH_SHORT).show();
    }

    @Override
    protected void onPause() {
        CookieManager.getInstance().flush();
        super.onPause();
    }

    @Override
    protected void onDestroy() {
        probeGeneration++;
        disposePortal();
        network.shutdownNow();
        super.onDestroy();
    }
}
