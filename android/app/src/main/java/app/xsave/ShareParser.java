package app.xsave;

import java.net.URI;
import java.util.Locale;
import java.util.ArrayList;
import java.util.HashSet;
import java.util.List;
import java.util.Set;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

/** Only canonical single-video / tweet links cross the download-engine boundary. */
public final class ShareParser {
    private static final Pattern URL = Pattern.compile("https?://[^\\s<>\"“”\\[\\]]+", Pattern.CASE_INSENSITIVE);
    private static final Pattern STATUS = Pattern.compile("^/(?:[A-Za-z0-9_]+/status|i/status|i/web/status)/(\\d{1,25})(?:/(?:video|photo)/\\d+)?/?$");
    private ShareParser() {}

    public static String parse(String shared) {
        if (shared == null || shared.length() > 32768) return null;
        Matcher links = URL.matcher(shared.replaceAll("\\\\([.:/?=&])", "$1"));
        while (links.find()) {
            String raw = links.group().replaceAll("[),.!;，。；）]+$", "");
            try {
                URI uri = URI.create(raw);
                String host = uri.getHost();
                if (host == null || uri.getUserInfo() != null || uri.getPort() != -1) continue;
                host = host.toLowerCase(Locale.ROOT);
                if(host.equals("xiaohongshu.com") || host.equals("www.xiaohongshu.com") ||
                   host.equals("xhslink.com") || host.equals("www.xhslink.com")) {
                    String base;
                    if(host.endsWith("xiaohongshu.com")) {
                        Matcher note=Pattern.compile("^/(?:explore|discovery/item)/([a-fA-F0-9]{24})/?$").matcher(uri.getPath());
                        if(!note.matches())continue;
                        base="https://www.xiaohongshu.com/explore/"+note.group(1).toLowerCase(Locale.ROOT);
                    } else {
                        if(!uri.getPath().matches("/(?:[A-Za-z0-9]+/)?[A-Za-z0-9]+/?"))continue;
                        base="https://xhslink.com"+uri.getPath().replaceAll("/$","");
                    }
                    List<String> params=new ArrayList<>();Set<String> keys=new HashSet<>();boolean duplicate=false;
                    for(String part:(uri.getRawQuery()==null?"":uri.getRawQuery()).split("&")) {
                        String key=part.split("=",2)[0];
                        if(key.equals("xsec_token") || key.equals("xsec_source")) {
                            if(!keys.add(key))duplicate=true;
                            // Do not decode '+' or otherwise alter a signed share token.
                            params.add(part);
                        }
                    }
                    if(duplicate)continue;
                    return base+(params.isEmpty()?"":"?"+String.join("&",params));
                }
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
        return isYoutube(canonical) || isXiaohongshu(canonical)?1:4;
    }
    public static boolean isXiaohongshu(String canonical) {
        return canonical!=null && (canonical.startsWith("https://www.xiaohongshu.com/explore/") || canonical.startsWith("https://xhslink.com/"));
    }
    public static String filePrefix(String canonical) {
        return isYoutube(canonical)?"YouTube_":isXiaohongshu(canonical)?"XiaoHongShu_":"X_";
    }
    public static String videoId(String canonical) {
        if(isYoutube(canonical))return canonical.substring(canonical.indexOf("v=")+2);
        String path=URI.create(canonical).getPath();
        return path.substring(path.lastIndexOf('/') + 1);
    }
}

