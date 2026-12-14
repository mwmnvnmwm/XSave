package app.xsave;

import java.net.URI;
import java.util.Locale;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

/** Only canonical single-video / tweet links cross the download-engine boundary. */
public final class ShareParser {
    private static final Pattern URL = Pattern.compile("https?://[^\\s<>\"“”\\[\\]]+", Pattern.CASE_INSENSITIVE);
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
                if (host.equals("youtube.com") || host.equals("www.youtube.com") || host.equals("m.youtube.com") ||
                    host.equals("music.youtube.com") || host.equals("youtu.be") || host.equals("www.youtu.be")) {
                    String id="";
                    if(host.equals("youtu.be") || host.equals("www.youtu.be")) id=uri.getPath().replaceAll("^/|/$", "");
                    else if(uri.getPath().equals("/watch")) {
                        int count=0;
                        for(String pair:(uri.getRawQuery()==null?"":uri.getRawQuery()).split("&")) {
                            String[] parts=pair.split("=",2);
                            if(parts[0].equals("v")) {count++;id=parts.length==2?parts[1]:"";}
                        }
                        if(count!=1)continue;
                    } else {
                        Matcher video=Pattern.compile("^/(?:shorts|embed|live)/([A-Za-z0-9_-]{11})/?$").matcher(uri.getPath());
                        if(video.matches())id=video.group(1);
                    }
                    if(id.matches("[A-Za-z0-9_-]{11}")) return "https://www.youtube.com/watch?v="+id;
                    continue;
                }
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
        return videoId(canonical);
    }
    public static boolean isYoutube(String canonical) {
        return canonical!=null && canonical.startsWith("https://www.youtube.com/watch?v=");
    }
    public static int providerCount(String canonical) {
        return isYoutube(canonical)?1:3;
    }
    public static String videoId(String canonical) {
        if(isYoutube(canonical))return canonical.substring(canonical.indexOf("v=")+2);
        return canonical.substring(canonical.lastIndexOf('/') + 1);
    }
}

