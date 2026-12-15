package app.xsave;

import org.json.*;
import java.util.*;

final class Quality {
    private Quality(){}
    static List<JSONObject> formats(JSONObject info) throws JSONException {
        JSONArray all=info.optJSONArray("formats");
        if(all==null || all.length()==0) {
            all=new JSONArray();
            if(!info.optString("url").isEmpty())all.put(new JSONObject(info.toString()).put("format_id","direct"));
        }
        List<JSONObject> result=new ArrayList<>();
        for(int i=0;i<all.length();i++) {
            JSONObject f=all.getJSONObject(i);
            if(!f.optString("url").isEmpty() && !f.optString("format_id").isEmpty() && !f.optBoolean("has_drm") &&
               !"none".equals(f.optString("vcodec")) && !Arrays.asList("mhtml","jpg","png","m4a","mp3","ogg","opus","aac","wav").contains(f.optString("ext")))result.add(f);
        }
        return result;
    }
    private static double res(JSONObject f){double w=f.optDouble("width",0),h=f.optDouble("height",0);return w>0 && h>0?Math.min(w,h):Math.max(w,h);}
    private static List<JSONObject> audio(JSONObject info) throws JSONException {
        List<JSONObject> result=new ArrayList<>();JSONArray all=info.optJSONArray("formats");
        if(all!=null)for(int i=0;i<all.length();i++){
            JSONObject a=all.getJSONObject(i);
            if("none".equals(a.optString("vcodec")) && !"none".equals(a.optString("acodec")) && !a.optString("url").isEmpty() && !a.optBoolean("has_drm"))result.add(a);
        }
        return result;
    }
    private static double size(JSONObject f){return f.optDouble("filesize",f.optDouble("filesize_approx",0));}
    private static String label(JSONObject f,JSONObject info) throws JSONException {
        List<String> parts=new ArrayList<>();int w=f.optInt("width"),h=f.optInt("height");
        parts.add(w>0 && h>0?w+" × "+h:f.optString("format_note","分辨率未知"));
        if("vx-provided".equals(f.optString("format_id")))parts.add("VxTwitter 单一格式");
        if("XiaoHongShu".equals(info.optString("extractor_key")) && f.optString("format_id").matches("[0-9]{1,6}"))
            parts.add("线路 "+(Integer.parseInt(f.getString("format_id"))+1));
        if(f.optDouble("fps",0)>0)parts.add(String.format(Locale.ROOT,"%.0f 帧/秒",f.optDouble("fps")));
        String codec=f.optString("vcodec","");
        if(codec.startsWith("avc") || codec.startsWith("h264"))codec="H.264";
        else if(codec.startsWith("vp9") || codec.startsWith("vp09"))codec="VP9";
        else if(codec.startsWith("av01"))codec="AV1";
        else if(codec.startsWith("hev") || codec.startsWith("hvc"))codec="HEVC";
        if(!codec.isEmpty())parts.add(codec);
        if(!f.optString("ext").isEmpty())parts.add(f.optString("ext").toUpperCase(Locale.ROOT));
        if(f.optDouble("tbr",0)>0)parts.add(String.format(Locale.ROOT,"%.2f Mbps",f.optDouble("tbr")/1000));
        double bytes=size(f);List<JSONObject> audios=audio(info);
        if("none".equals(f.optString("acodec"))){
            parts.add(audios.isEmpty()?"无音轨":"自动合并音轨");
            if(!audios.isEmpty()){
                JSONObject best=Collections.max(audios,Comparator.comparingDouble(a->a.optDouble("abr",a.optDouble("tbr",0))));
                double n=size(best);bytes=bytes>0 && n>0?bytes+n:0;
            }
        }
        parts.add(bytes>0?String.format(Locale.ROOT,"约 %.1f %s",bytes/(bytes>=1073741824?1073741824:1048576),bytes>=1073741824?"GB":"MB"):"大小未知");
        return String.join(" · ",parts);
    }
    static JSONArray choices(JSONArray videos) throws JSONException {
        JSONArray result=new JSONArray();
        for(int i=0;i<videos.length();i++){
            JSONObject info=videos.getJSONObject(i);List<JSONObject> formats=formats(info);
            formats.sort(Comparator.comparingDouble((JSONObject f)->res(f)).thenComparingDouble(f->f.optDouble("fps",0)).thenComparingDouble(f->f.optDouble("tbr",f.optDouble("vbr",0))).reversed());
            JSONArray options=new JSONArray();Set<String> seen=new HashSet<>();
            for(JSONObject f:formats)if(seen.add(f.getString("format_id")))options.put(new JSONObject().put("id",f.getString("format_id")).put("label",label(f,info)));
            if(options.length()==0)throw new JSONException("没有可供选择的视频画质");
            result.put(new JSONObject().put("id",info.optString("id",String.valueOf(i))).put("title",info.optString("title","视频 "+(i+1))).put("formats",options));
        }
        return result;
    }
    static boolean valid(JSONArray groups,JSONObject selection) throws JSONException {
        if(groups.length()==0 || selection.length()!=groups.length())return false;
        for(int i=0;i<groups.length();i++){
            JSONObject g=groups.getJSONObject(i);String chosen=selection.optString(g.getString("id"));boolean found=false;
            JSONArray options=g.getJSONArray("formats");
            for(int j=0;j<options.length();j++)if(options.getJSONObject(j).getString("id").equals(chosen))found=true;
            if(!found)return false;
        }
        return true;
    }
    static JSONArray selected(JSONArray videos,JSONObject selection) throws JSONException {
        JSONArray groups=choices(videos);if(!valid(groups,selection))return null;
        JSONArray result=new JSONArray();
        for(int i=0;i<videos.length();i++){
            JSONObject info=videos.getJSONObject(i),item=new JSONObject(info.toString());
            String key=selection.getString(groups.getJSONObject(i).getString("id"));JSONArray allowed=new JSONArray();
            for(JSONObject f:formats(info))if(f.getString("format_id").equals(key)){allowed.put(f);break;}
            for(JSONObject a:audio(info))allowed.put(a);
            item.put("formats",allowed);result.put(item);
        }
        return result;
    }
}
