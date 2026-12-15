package app.xsave;

import java.io.IOException;
import java.io.InterruptedIOException;
import java.net.HttpURLConnection;
import java.net.URI;
import java.net.URLDecoder;
import java.util.HashSet;
import java.util.Locale;
import java.util.Set;

/** Stop at the signed note URL, before the generic extractor reaches a login page. */
public final class XhsLinkResolver {
    private XhsLinkResolver() {}
    interface Check { void run() throws InterruptedIOException; }
    interface RedirectFetcher { String get(String url, int timeoutMs) throws IOException; }

    static String resolve(String url, Check check) throws IOException {
        return resolve(url, check, XhsLinkResolver::redirect);
    }

    static String resolve(String url, Check check, RedirectFetcher fetcher) throws IOException {
        if (!ShareParser.isXiaohongshu(url)) return url;
        Set<String> seen = new HashSet<>();
        long deadline = System.nanoTime() + 30_000_000_000L;
        String current = url;
        for (int hop = 0; hop <= 4; hop++) {
            check.run();
            current = target(current);
            if (current.startsWith("https://www.xiaohongshu.com/explore/")) return current;
            if (!seen.add(current) || hop == 4) throw new IOException("小红书短链接跳转循环或次数过多");
            long remaining = (deadline - System.nanoTime()) / 1_000_000;
            if (remaining <= 0) throw new IOException("小红书短链接解析 timeout，请稍后重试");
            String location = fetcher.get(current, (int) Math.min(8000, remaining));
            check.run();
            if (location == null || location.isEmpty()) throw new IOException("小红书短链接未返回帖子地址，请重新复制分享链接");
            try { current = URI.create(current).resolve(location).toString(); }
            catch (IllegalArgumentException e) { throw invalid(); }
        }
        throw invalid();
    }

    static String target(String value) throws IOException {
        // Decode only the outer login parameter. Inner percent escapes and '+' stay intact.
        for (int depth = 0; depth < 2; depth++) {
            URI uri;
            try { uri = URI.create(value); } catch (IllegalArgumentException e) { throw invalid(); }
            String host = uri.getHost() == null ? "" : uri.getHost().toLowerCase(Locale.ROOT);
            boolean noteHost = host.equals("www.xiaohongshu.com") || host.equals("xiaohongshu.com");
            if (value.length() > 32768 || value.contains("\\") || uri.getUserInfo() != null || uri.getPort() != -1 ||
                !("https".equalsIgnoreCase(uri.getScheme()) || "http".equalsIgnoreCase(uri.getScheme())) ||
                !(noteHost || host.equals("xhslink.com") || host.equals("www.xhslink.com"))) throw invalid();
            if (depth == 0 && noteHost && "/login".equals(uri.getPath())) {
                String nested = null;
                for (String part : (uri.getRawQuery() == null ? "" : uri.getRawQuery()).split("&")) {
                    if (part.startsWith("redirectPath=")) {
                        if (nested != null) throw invalid();
                        try { nested = URLDecoder.decode(part.substring(13).replace("+", "%2B"), "UTF-8"); }
                        catch (IllegalArgumentException e) { throw invalid(); }
                    }
                }
                if (nested == null) throw invalid();
                value = nested.startsWith("/") && !nested.startsWith("//") ? "https://www.xiaohongshu.com" + nested : nested;
                continue;
            }
            String canonical = ShareParser.parse(value);
            if (canonical == null || !ShareParser.isXiaohongshu(canonical) ||
                (depth == 1 && !canonical.startsWith("https://www.xiaohongshu.com/explore/"))) throw invalid();
            return canonical;
        }
        throw invalid();
    }

    private static String redirect(String url, int timeoutMs) throws IOException {
        HttpURLConnection connection = (HttpURLConnection) URI.create(url).toURL().openConnection();
        connection.setInstanceFollowRedirects(false);
        connection.setConnectTimeout(timeoutMs);
        connection.setReadTimeout(timeoutMs);
        connection.setRequestProperty("User-Agent", "Mozilla/5.0");
        try {
            int code = connection.getResponseCode();
            if (code != 301 && code != 302 && code != 303 && code != 307 && code != 308)
                throw new IOException("小红书短链接未返回帖子地址（HTTP " + code + "），请重新复制分享链接");
            return connection.getHeaderField("Location");
        } finally { connection.disconnect(); }
    }

    private static IOException invalid() { return new IOException("小红书短链接跳转地址无效，请重新复制分享链接"); }
}
