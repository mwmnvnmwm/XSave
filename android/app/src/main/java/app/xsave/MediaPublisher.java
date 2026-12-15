package app.xsave;

import android.content.ContentValues;
import android.content.Context;
import android.net.Uri;
import android.provider.MediaStore;
import java.io.*;
import java.util.function.BooleanSupplier;

final class MediaPublisher {
    static Uri publish(Context c, File file, String name, BooleanSupplier cancelled) throws IOException {
        String mime = file.getName().endsWith(".mkv") ? "video/x-matroska" :
            file.getName().endsWith(".webm") ? "video/webm" : "video/mp4";
        return publish(c,file,name,cancelled,mime,MediaStore.Video.Media.EXTERNAL_CONTENT_URI,"Movies/XSave");
    }
    static Uri publishImage(Context c,File file,String name,BooleanSupplier cancelled) throws IOException {
        String ext=ImageTransfer.imageType(file);
        String mime=ext.equals("jpg")?"image/jpeg":"image/"+ext;
        return publish(c,file,name,cancelled,mime,MediaStore.Images.Media.EXTERNAL_CONTENT_URI,"Pictures/XSave");
    }
    private static Uri publish(Context c,File file,String name,BooleanSupplier cancelled,String mime,Uri collection,String path) throws IOException {
        ContentValues values = new ContentValues();
        values.put(MediaStore.Video.Media.DISPLAY_NAME, name);
        values.put(MediaStore.Video.Media.MIME_TYPE, mime);
        values.put(MediaStore.Video.Media.RELATIVE_PATH, path);
        values.put(MediaStore.Video.Media.IS_PENDING, 1);
        Uri uri = c.getContentResolver().insert(collection, values);
        if(uri==null) throw new IOException("无法创建相册文件");
        c.getSharedPreferences("publication",0).edit().putString("pending",uri.toString()).commit();
        try {
            try(InputStream in=new FileInputStream(file);
                OutputStream out=c.getContentResolver().openOutputStream(uri)) {
                if(out==null) throw new IOException("无法写入相册");
                byte[] buffer=new byte[128*1024];
                int n;
                while((n=in.read(buffer))!=-1) {
                    if(cancelled.getAsBoolean()) throw new InterruptedIOException("已取消");
                    out.write(buffer,0,n);
                }
            }
            if(cancelled.getAsBoolean()) throw new InterruptedIOException("已取消");
            values.clear();
            values.put(MediaStore.Video.Media.IS_PENDING,0);
            if(c.getContentResolver().update(uri,values,null,null)!=1) throw new IOException("相册提交失败");
            return uri;
        } catch(Exception e) {
            c.getContentResolver().delete(uri,null,null);
            if(e instanceof IOException) throw (IOException)e;
            throw new IOException("保存相册失败",e);
        } finally {
            c.getSharedPreferences("publication",0).edit().remove("pending").commit();
        }
    }
    static void recover(Context c) {
        String pending=c.getSharedPreferences("publication",0).getString("pending",null);
        if(pending!=null) {
            try {
                // Only delete incomplete publication, never a successfully committed video.
                try(android.database.Cursor cursor=c.getContentResolver().query(Uri.parse(pending),
                    new String[]{MediaStore.Video.Media.IS_PENDING},null,null,null)) {
                    if(cursor!=null && cursor.moveToFirst() && cursor.getInt(0)==1)
                        c.getContentResolver().delete(Uri.parse(pending),null,null);
                }
            } catch(Exception ignored) {}
            c.getSharedPreferences("publication",0).edit().remove("pending").commit();
        }
    }
}

