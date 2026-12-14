package app.xsave;

import android.content.Context;
import java.io.*;
import java.nio.file.Files;
import java.nio.file.StandardCopyOption;

final class FxFallback {
    private FxFallback() {}
    static boolean enabled(Context context) {
        return context.getSharedPreferences("privacy",0).getBoolean("fxFallback",false);
    }
    static void setEnabled(Context context,boolean enabled) {
        context.getSharedPreferences("privacy",0).edit().putBoolean("fxFallback",enabled).apply();
    }
    static File install(Context context) throws IOException {
        File root=new File(context.getFilesDir(),"resolver-plugins");
        String relative="xsave/yt_dlp_plugins/extractor/xsave_fx.py";
        File target=new File(root,relative);
        File parent=target.getParentFile();
        if(!parent.isDirectory() && !parent.mkdirs())throw new IOException("无法准备备用解析器");
        try(InputStream input=context.getAssets().open("plugins/"+relative)) {
            Files.copy(input,target.toPath(),StandardCopyOption.REPLACE_EXISTING);
        }
        return root;
    }
}
