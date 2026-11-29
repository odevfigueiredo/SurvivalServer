package br.dev.odevfigueiredo.survivalserver;

import org.json.JSONObject;

import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.net.HttpURLConnection;
import java.net.URL;
import java.nio.charset.StandardCharsets;

final class ServerRequest {
    private ServerRequest() {}

    static HttpURLConnection open(ServerAddress address, String url, String cookie) throws IOException {
        if (!address.matches(url)) throw new IOException("Endereço fora da sessão.");
        HttpURLConnection connection = (HttpURLConnection) new URL(url).openConnection();
        connection.setInstanceFollowRedirects(false);
        connection.setConnectTimeout(6000);
        connection.setReadTimeout(15000);
        connection.setUseCaches(false);
        if (cookie != null && !cookie.isEmpty()) connection.setRequestProperty("Cookie", cookie);
        return connection;
    }

    static JSONObject json(HttpURLConnection connection) throws Exception {
        int status = connection.getResponseCode();
        if (status != 200) throw new IOException("Resposta HTTP " + status + ".");
        String mime = connection.getContentType();
        if (mime == null || !mime.split(";", 2)[0].trim().equalsIgnoreCase("application/json")) {
            throw new IOException("A resposta não é do Survival Server.");
        }
        try (InputStream input = connection.getInputStream();
             ByteArrayOutputStream buffer = new ByteArrayOutputStream()) {
            copy(input, buffer, 8192);
            return new JSONObject(new String(buffer.toByteArray(), StandardCharsets.UTF_8));
        }
    }

    static void copy(InputStream input, OutputStream output, long limit) throws IOException {
        byte[] buffer = new byte[65536];
        long size = 0;
        for (int length; (length = input.read(buffer)) != -1;) {
            size += length;
            if (size > limit) throw new IOException("O arquivo excedeu o limite de visualização.");
            output.write(buffer, 0, length);
        }
    }
}
