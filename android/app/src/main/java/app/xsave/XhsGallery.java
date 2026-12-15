package app.xsave;

import android.content.Context;
import java.io.*;
import java.nio.file.Files;
import java.nio.file.StandardCopyOption;
import org.json.*;

final class XhsGallery {
    static File install(Context context) throws IOException {
        File root=new File(context.getFilesDir(),"resolver-plugins");
        String relative="xsave/yt_dlp_plugins/extractor/xsave_xhs.py";File target=new File(root,relative);
        File parent=target.getParentFile();
        if(!parent.isDirectory() && !parent.mkdirs())throw new IOException("无法准备小红书解析器");
        try(InputStream in=context.getAssets().open("plugins/"+relative)){
            Files.copy(in,target.toPath(),StandardCopyOption.REPLACE_EXISTING);
        }
        return root;
    }
    static JSONArray images(JSONObject info) throws Exception {
        if(!info.optString("id").matches("[a-f0-9]{24}"))throw new IOException("图片帖子编号无效");
        JSONArray images=info.optJSONArray("xsave_images");
        if(images==null || images.length()<1 || images.length()>200)throw new IOException("图片列表不完整或超过单次 200 张限制");
        for(int i=0;i<images.length();i++){
            JSONObject image=images.getJSONObject(i);
            if(image.optInt("index")!=i+1 || !image.optString("key").matches("[a-f0-9]{64}"))throw new IOException("图片序号或标识不完整");
            image.put("url",ImageTransfer.safeUrl(image.optString("url")));
        }
        return images;
    }
}
