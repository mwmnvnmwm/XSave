package app.xsave;

import android.content.Context;
import java.io.*;
import java.nio.file.Files;
import java.nio.file.StandardCopyOption;

final class VxFallback {
    private VxFallback() {}
    static boolean enabled(Context context) {
        return context.getSharedPreferences("privacy",0).getBoolean("vxFallback",false);
    }
    static void setEnabled(Context context,boolean enabled) {
        context.getSharedPreferences("privacy",0).edit().putBoolean("vxFallback",enabled).apply();
    }
    static File install(Context context) throws IOException {
        File root=new File(context.getFilesDir(),"resolver-plugins");
        String relative="xsave/yt_dlp_plugins/extractor/xsave_vx.py";
        File target=new File(root,relative);
        File parent=target.getParentFile();
        if(!parent.isDirectory() && !parent.mkdirs())throw new IOException("无法准备备用解析器");
        try(InputStream input=context.getAssets().open("plugins/"+relative)) {
            Files.copy(input,target.toPath(),StandardCopyOption.REPLACE_EXISTING);
        }
        return root;
    }
}
