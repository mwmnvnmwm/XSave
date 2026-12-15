package app.xsave;

import org.json.JSONArray;
import org.json.JSONObject;
import java.net.URI;
import java.util.ArrayList;
import java.util.List;
import java.util.Locale;

final class VideoMetadata {
    final String title,author,thumbnail;
    final int count;
    private VideoMetadata(String t,String a,String thumb,int n){title=t;author=a;thumbnail=thumb;count=n;}
    static VideoMetadata parse(JSONObject info){
        List<JSONObject> videos=new ArrayList<>();
        collect(info,videos,0);
        JSONObject first=videos.isEmpty()?info:videos.get(0);
        String thumbnail=safeThumbnail(first.optString("thumbnail"));
        if(thumbnail.isEmpty()){
            JSONArray thumbs=first.optJSONArray("thumbnails");
            if(thumbs!=null)for(int i=thumbs.length()-1;i>=0;i--){
                JSONObject t=thumbs.optJSONObject(i);
                if(t!=null){thumbnail=safeThumbnail(t.optString("url"));if(!thumbnail.isEmpty())break;}
            }
        }
        return new VideoMetadata(first.optString("title",""),first.optString("uploader",""),thumbnail,videos.size());
    }
    private static void collect(JSONObject info,List<JSONObject> out,int depth){
        if(depth>8 || out.size()>=100)return;
        JSONArray entries=info.optJSONArray("entries");
        if(entries!=null){
            for(int i=0;i<entries.length();i++){JSONObject e=entries.optJSONObject(i);if(e!=null)collect(e,out,depth+1);}
        }else if(info.has("formats") || info.has("url"))out.add(info);
    }
    // yt-dlp's info-file cleaner removes playlist entries. A flat array keeps
    // every video while allowing it to clear stale selected formats on reload.
    static JSONArray downloadInfo(JSONObject info) throws org.json.JSONException {
        JSONArray videos=new JSONArray();
        collectDownload(info,videos,0);
        if(videos.length()==0)throw new org.json.JSONException("解析结果未包含视频");
        return videos;
    }
    private static void collectDownload(JSONObject info,JSONArray videos,int depth) throws org.json.JSONException {
        if(depth>8)throw new org.json.JSONException("视频列表嵌套过深");
        JSONArray entries=info.optJSONArray("entries");
        if(entries!=null) {
            for(int i=0;i<entries.length();i++)collectDownload(entries.getJSONObject(i),videos,depth+1);
        } else if(info.has("formats") || info.has("url"))videos.put(info);
        else throw new org.json.JSONException("视频信息不完整");
    }
    static String safeThumbnail(String value){
        try{
            URI u=URI.create(value);
            String h=u.getHost();
            if(h!=null && h.toLowerCase(Locale.ROOT).endsWith(".xhscdn.com") && "http".equalsIgnoreCase(u.getScheme()) && u.getUserInfo()==null && u.getPort()==-1)
                u=URI.create(value.replaceFirst("(?i)^http:","https:"));
            if(!"https".equalsIgnoreCase(u.getScheme()) || h==null || u.getUserInfo()!=null || u.getPort()!=-1)return "";
            h=h.toLowerCase(Locale.ROOT);
            if(!h.equals("pbs.twimg.com") && !h.equals("video.twimg.com") && !h.equals("i.ytimg.com") && !h.equals("i9.ytimg.com") && !h.equals("ci.xiaohongshu.com") && !h.endsWith(".xhscdn.com"))return "";
            return u.toASCIIString();
        }catch(Exception e){return "";}
    }
}

