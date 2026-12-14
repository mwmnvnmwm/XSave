package app.xsave;

import java.net.URI;
import java.util.Locale;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

/** Only canonical tweet links cross the download-engine boundary. */
public final class ShareParser {
    private static final Pattern URL = Pattern.compile("https?://[^\\s<>\"“”]+", Pattern.CASE_INSENSITIVE);
    private static final Pattern STATUS = Pattern.compile("^/(?:[A-Za-z0-9_]+/status|i/status|i/web/status)/(\\d{1,25})(?:/(?:video|photo)/\\d+)?/?$");
    private ShareParser() {}

    public static String parse(String shared) {
        if (shared == null || shared.length() > 32768) return null;
        Matcher links = URL.matcher(shared);
        while (links.find()) {
            String raw = links.group().replaceAll("[),.!;，。；）]+$", "");
            try {
                URI uri = URI.create(raw);
                String host = uri.getHost();
                if (host == null || uri.getUserInfo() != null || uri.getPort() != -1) continue;
                host = host.toLowerCase(Locale.ROOT);
                if (!(host.equals("x.com") || host.equals("www.x.com") ||
                      host.equals("mobile.x.com") || host.equals("twitter.com") ||
                      host.equals("www.twitter.com") || host.equals("mobile.twitter.com"))) continue;
                Matcher status = STATUS.matcher(uri.getPath());
                if (status.matches()) return "https://x.com/i/status/" + status.group(1);
            } catch (IllegalArgumentException ignored) {}
        }
        return null;
    }

    public static String tweetId(String canonical) {
        return canonical.substring(canonical.lastIndexOf('/') + 1);
    }
}

