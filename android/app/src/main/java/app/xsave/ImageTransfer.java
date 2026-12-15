package app.xsave;

import java.io.*;
import java.net.*;
import java.nio.file.*;
import java.util.Locale;

/** Photo transfers retain completed cache files, and restart only an unfinished photo. */
final class ImageTransfer {
    static final long MAX_BYTES=100L*1024*1024;
    interface Check { void run() throws IOException; }
    interface Progress { void update(long bytes,long total) throws IOException; }
    interface Opener { HttpURLConnection open(String url) throws IOException; }
    static String safeUrl(String value) throws IOException {
        try {
            URI u=URI.create(value);String host=u.getHost()==null?"":u.getHost().toLowerCase(Locale.ROOT);
            if(value.contains("\\") || u.getUserInfo()!=null || u.getPort()!=-1 ||
               !("http".equalsIgnoreCase(u.getScheme()) || "https".equalsIgnoreCase(u.getScheme())) ||
               !(host.endsWith(".xhscdn.com") || host.equals("ci.xiaohongshu.com")))throw new IllegalArgumentException();
            return value.replaceFirst("(?i)^http:","https:").split("#",2)[0];
        } catch(Exception e) {throw new IOException("图片地址不是支持的小红书图片 CDN");}
    }
    static String imageType(File file) throws IOException {
        long size=file.length();if(size<12 || size>MAX_BYTES)throw new IOException("图片文件不完整或超过 100 MB");
        byte[] head=new byte[32],tail=new byte[16];
        try(RandomAccessFile in=new RandomAccessFile(file,"r")){
            in.read(head);in.seek(Math.max(0,size-16));in.readFully(tail,16-(int)Math.min(size,16),(int)Math.min(size,16));
        }
        if((head[0]&255)==255 && (head[1]&255)==216 && (head[2]&255)==255 && (tail[14]&255)==255 && (tail[15]&255)==217)return "jpg";
        if((head[0]&255)==137 && ascii(head,1,3).equals("PNG") && ascii(tail,8,4).equals("IEND"))return "png";
        if((ascii(head,0,6).equals("GIF87a") || ascii(head,0,6).equals("GIF89a")) && tail[15]==59)return "gif";
        long declared=0;for(int i=0;i<4;i++)declared|=(long)(head[4+i]&255)<<(8*i);
        if(ascii(head,0,4).equals("RIFF") && ascii(head,8,4).equals("WEBP") && declared+8==size)return "webp";
        if(ascii(head,4,4).equals("ftyp")){
            String brand=ascii(head,8,4);if(brand.equals("avif") || brand.equals("avis"))return "avif";
            if(brand.equals("heic") || brand.equals("heix"))return "heic";
        }
        throw new IOException("下载内容不是完整的受支持图片，请重试");
    }
    private static String ascii(byte[] data,int from,int length){return new String(data,from,length,java.nio.charset.StandardCharsets.US_ASCII);}
    static File download(String raw,File folder,String key,Check check,Progress progress) throws IOException {
        return download(raw,folder,key,check,progress,url->(HttpURLConnection)new URL(url).openConnection());
    }
    static File download(String raw,File folder,String key,Check check,Progress progress,Opener opener) throws IOException {
        if(!key.matches("[0-9]{3}-[a-f0-9]{64}"))throw new IOException("Invalid image cache key");
        check.run();if(!folder.isDirectory() && !folder.mkdirs())throw new IOException("无法创建图片缓存");
        for(String ext:new String[]{"jpg","png","gif","webp","avif","heic"}){
            File ready=new File(folder,key+"."+ext);
            if(ready.isFile())try{if(imageType(ready).equals(ext))return ready;}catch(IOException ignored){}
        }
        File part=new File(folder,key+".part");String url=safeUrl(raw);
        try{
            for(int hop=0;hop<4;hop++){
                check.run();HttpURLConnection conn=opener.open(url);
                conn.setInstanceFollowRedirects(false);conn.setConnectTimeout(10000);conn.setReadTimeout(10000);
                conn.setRequestProperty("User-Agent","Mozilla/5.0");conn.setRequestProperty("Referer","https://www.xiaohongshu.com/");
                conn.setRequestProperty("Accept-Encoding","identity");
                try{
                    int status=conn.getResponseCode();check.run();
                    if(status==301 || status==302 || status==303 || status==307 || status==308){
                        String target=conn.getHeaderField("Location");if(target==null)throw new IOException("图片跳转地址缺失");
                        url=safeUrl(new URL(new URL(url),target).toString());continue;
                    }
                    if(status!=200)throw new IOException("图片下载 HTTP "+status+"，请重试以刷新地址");
                    long total=conn.getContentLengthLong(),count=0;
                    if(total>MAX_BYTES)throw new IOException("单张图片超过 100 MB");
                    try(InputStream in=conn.getInputStream();OutputStream out=new FileOutputStream(part)){
                        byte[] buffer=new byte[128*1024];int n;
                        while((n=in.read(buffer))!=-1){
                            check.run();count+=n;if(count>MAX_BYTES)throw new IOException("单张图片超过 100 MB");
                            out.write(buffer,0,n);progress.update(count,total);
                        }
                    }
                    check.run();if(total>0 && total!=count)throw new IOException("图片文件传输不完整，请重试");
                    File ready=new File(folder,key+"."+imageType(part));
                    Files.move(part.toPath(),ready.toPath(),StandardCopyOption.REPLACE_EXISTING);return ready;
                }finally{conn.disconnect();}
            }
            throw new IOException("图片跳转次数过多");
        }finally{Files.deleteIfExists(part.toPath());}
    }
}
