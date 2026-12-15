package app.xsave;

import android.content.Context;
import android.graphics.*;
import android.media.MediaMetadataRetriever;
import android.net.Uri;
import android.os.*;
import android.util.LruCache;
import android.util.Size;
import android.widget.ImageView;
import java.io.*;
import java.net.*;
import java.util.*;
import java.util.concurrent.*;

/** Thumbnails live in filesDir, separately from disposable download staging. */
final class Covers {
    private static final ExecutorService IO=Executors.newFixedThreadPool(2);
    private static final Handler MAIN=new Handler(Looper.getMainLooper());
    private static final Set<String> working=ConcurrentHashMap.newKeySet();
    private static final Set<String> tried=ConcurrentHashMap.newKeySet();
    private static final LruCache<String,Bitmap> memory=new LruCache<String,Bitmap>(4*1024*1024){
        @Override protected int sizeOf(String k,Bitmap b){return b.getAllocationByteCount();}
    };
    private static final Set<String> deleted=ConcurrentHashMap.newKeySet();
    static synchronized void remove(Context c,String id) throws IOException {
        deleted.add(id);memory.remove(id);java.nio.file.Files.deleteIfExists(file(c,id).toPath());
    }
    static File file(Context c,String id){
        if(!id.matches("[A-Za-z0-9-]+"))throw new IllegalArgumentException("Invalid job ID");
        return new File(new File(c.getFilesDir(),"covers"),id+".jpg");
    }
    static void request(Context c,Jobs.Job job){
        if("__update__".equals(job.url))return;
        Context app=c.getApplicationContext();
        String uri=job.uris.isEmpty()?"":job.uris.get(0);
        String attempt=job.id+"|"+job.thumbnail+"|"+uri;
        File file=file(app,job.id);
        if(deleted.contains(job.id) || file.isFile() || !working.add(job.id))return;
        if(!tried.add(attempt)){working.remove(job.id);return;}
        String id=job.id,remote=job.thumbnail;
        IO.execute(()->{
            try{
                Bitmap bitmap=null;
                if(!uri.isEmpty()){
                    try{
                        if(Build.VERSION.SDK_INT>=29)
                            bitmap=app.getContentResolver().loadThumbnail(Uri.parse(uri),new Size(480,360),null);
                    }catch(Exception ignored){}
                }
                if(bitmap==null && !remote.isEmpty())bitmap=fetch(remote);
                if(bitmap!=null)persist(app,id,bitmap);
            }catch(Exception ignored){
                // A missing cover never blocks downloading or reading history.
            }finally{working.remove(id);}
        });
    }
    static void fromVideo(Context c,String id,File video){
        if(file(c,id).isFile())return;
        MediaMetadataRetriever reader=new MediaMetadataRetriever();
        try{
            reader.setDataSource(video.getAbsolutePath());
            Bitmap bitmap=reader.getScaledFrameAtTime(0,MediaMetadataRetriever.OPTION_CLOSEST_SYNC,480,360);
            if(bitmap!=null)persist(c,id,bitmap);
        }catch(Exception ignored){}
        finally{try{reader.release();}catch(Exception ignored){}}
    }
    static void fromImage(Context c,String id,File image){
        if(file(c,id).isFile())return;
        try{
            BitmapFactory.Options options=new BitmapFactory.Options();options.inJustDecodeBounds=true;
            BitmapFactory.decodeFile(image.getAbsolutePath(),options);
            if(options.outWidth<=0 || options.outHeight<=0)return;
            options.inSampleSize=1;
            while(options.outWidth/options.inSampleSize>960 || options.outHeight/options.inSampleSize>720)options.inSampleSize*=2;
            options.inJustDecodeBounds=false;Bitmap bitmap=BitmapFactory.decodeFile(image.getAbsolutePath(),options);
            if(bitmap!=null)persist(c,id,bitmap);
        }catch(Exception ignored){}
    }
    static void bind(Context c,Jobs.Job job,ImageView view){
        String id=job.id;view.setTag(id);
        Bitmap cached=memory.get(id);
        if(cached!=null){view.setImageBitmap(cached);return;}
        request(c,job);
        File disk=file(c,id);
        IO.execute(()->{
            Bitmap bitmap=memory.get(id);
            if(bitmap==null && disk.isFile()){
                bitmap=BitmapFactory.decodeFile(disk.getAbsolutePath());
                if(bitmap!=null)memory.put(id,bitmap);
            }
            Bitmap ready=bitmap;
            MAIN.post(()->{if(id.equals(view.getTag()) && view.isAttachedToWindow() && ready!=null)view.setImageBitmap(ready);});
        });
    }
    private static Bitmap fetch(String raw) throws IOException{
        String url=VideoMetadata.safeThumbnail(raw);
        if(url.isEmpty())return null;
        for(int hop=0;hop<4;hop++){
            HttpURLConnection conn=(HttpURLConnection)new URL(url).openConnection();
            conn.setConnectTimeout(6000);conn.setReadTimeout(6000);conn.setInstanceFollowRedirects(false);
            try{
                int status=conn.getResponseCode();
                if(status>=300 && status<400){
                    String target=conn.getHeaderField("Location");
                    if(target==null)return null;
                    url=VideoMetadata.safeThumbnail(new URL(new URL(url),target).toString());
                    if(url.isEmpty())return null;
                    continue;
                }
                if(status!=200 || conn.getContentLengthLong()>5*1024*1024)return null;
                ByteArrayOutputStream out=new ByteArrayOutputStream();
                try(InputStream in=conn.getInputStream()){
                    byte[] buffer=new byte[16384];int n;
                    while((n=in.read(buffer))!=-1){
                        if(out.size()+n>5*1024*1024)return null;
                        out.write(buffer,0,n);
                    }
                }
                byte[] data=out.toByteArray();
                BitmapFactory.Options options=new BitmapFactory.Options();options.inJustDecodeBounds=true;
                BitmapFactory.decodeByteArray(data,0,data.length,options);
                if(options.outWidth<=0 || options.outHeight<=0)return null;
                options.inSampleSize=1;
                while(Math.max(options.outWidth,options.outHeight)/options.inSampleSize>960)options.inSampleSize*=2;
                options.inJustDecodeBounds=false;
                return BitmapFactory.decodeByteArray(data,0,data.length,options);
            }finally{conn.disconnect();}
        }
        return null;
    }
    private static synchronized void persist(Context c,String id,Bitmap source) throws IOException{
        if(deleted.contains(id))return;
        File output=file(c,id);
        if(output.isFile())return;
        File parent=output.getParentFile();
        if(!parent.isDirectory() && !parent.mkdirs())throw new IOException("Cannot create cover directory");
        float factor=Math.min(1f,480f/Math.max(source.getWidth(),source.getHeight()));
        Bitmap small=Bitmap.createScaledBitmap(source,Math.max(1,Math.round(source.getWidth()*factor)),
            Math.max(1,Math.round(source.getHeight()*factor)),true);
        File temp=new File(parent,id+".tmp");
        try{
            try(FileOutputStream out=new FileOutputStream(temp)){
                if(!small.compress(Bitmap.CompressFormat.JPEG,85,out))throw new IOException("Cannot encode cover");
            }
            if(!temp.renameTo(output))throw new IOException("Cannot save cover");
            memory.put(id,small);
        }finally{temp.delete();}
    }
}

