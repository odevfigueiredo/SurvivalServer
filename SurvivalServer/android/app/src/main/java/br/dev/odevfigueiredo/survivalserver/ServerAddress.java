package br.dev.odevfigueiredo.survivalserver;

import java.net.URI;
import java.util.Locale;

final class ServerAddress {
    final String origin;
    final String host;
    final boolean https;
    private final int port;

    private ServerAddress(String host, boolean https, int port) {
        this.host = host;
        this.https = https;
        this.port = port;
        int defaultPort = https ? 443 : 80;
        origin = (https ? "https://" : "http://") + host + (port == defaultPort ? "" : ":" + port);
    }

    static ServerAddress parse(String input) {
        String value = input.trim();
        if (value.isEmpty() || value.length() > 290) {
            throw new IllegalArgumentException("Informe o IPv4 ou o endereço HTTPS do Raspberry Pi.");
        }
        boolean implicit = !value.contains("://");
        URI uri = URI.create(implicit ? "http://" + value : value);
        String host = uri.getHost();
        String scheme = uri.getScheme();
        String path = uri.getRawPath();
        boolean https = "https".equalsIgnoreCase(scheme);
        if (host == null || uri.getRawUserInfo() != null || uri.getRawQuery() != null ||
                uri.getRawFragment() != null || !(path.isEmpty() || path.equals("/")) ||
                (!https && !"http".equalsIgnoreCase(scheme))) {
            throw new IllegalArgumentException("Use apenas o endereço do servidor e a porta, sem caminho.");
        }
        host = host.toLowerCase(Locale.ROOT);
        if (!https && !isLocalIpv4(host)) {
            throw new IllegalArgumentException("Use um IPv4 da rede local para HTTP.");
        }
        if (host.contains(":") || host.length() > 253) {
            throw new IllegalArgumentException("Use um IPv4 ou nome de host HTTPS.");
        }
        int port = uri.getPort();
        if (port == -1) port = implicit ? 8765 : https ? 443 : 80;
        if (port < 1 || port > 65535) throw new IllegalArgumentException("A porta informada é inválida.");
        return new ServerAddress(host, https, port);
    }

    private static boolean isLocalIpv4(String host) {
        String[] parts = host.split("\\.", -1);
        if (parts.length != 4) return false;
        int[] octets = new int[4];
        for (int i = 0; i < parts.length; i++) {
            if (!parts[i].matches("0|[1-9][0-9]{0,2}")) return false;
            octets[i] = Integer.parseInt(parts[i]);
            if (octets[i] > 255) return false;
        }
        int first = octets[0];
        int second = octets[1];
        return first == 10 || first == 127 || (first == 172 && second >= 16 && second <= 31)
                || (first == 192 && second == 168) || (first == 169 && second == 254);
    }

    boolean matches(String url) {
        if (url == null) return false;
        try {
            URI uri = URI.create(url);
            if (uri.getRawUserInfo() != null || !host.equalsIgnoreCase(uri.getHost())) return false;
            if (!(https ? "https" : "http").equalsIgnoreCase(uri.getScheme())) return false;
            int otherPort = uri.getPort();
            return (otherPort == -1 ? https ? 443 : 80 : otherPort) == port;
        } catch (IllegalArgumentException error) {
            return false;
        }
    }
}
