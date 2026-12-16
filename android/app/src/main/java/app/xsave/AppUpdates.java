package app.xsave;

import android.app.*;
import android.content.*;
import android.content.pm.*;
import android.database.Cursor;
import android.net.Uri;
import android.os.*;
import android.provider.Settings;
import android.widget.*;
import org.json.*;
import java.io.*;
import java.net.*;
import java.nio.file.*;
import java.security.MessageDigest;
import java.lang.ref.WeakReference;
import java.util.*;
import java.util.concurrent.*;
import java.util.concurrent.atomic.AtomicBoolean;

final class AppUpdates {
    static final String API="https://api.github.com/repos/mwmnvnmwm/XSave/releases?per_page=50";
    static final String BASE="https://github.com/mwmnvnmwm/XSave/releases/download/";
    static final long MAX_APK=200L*1024*1024;
    private static final ExecutorService executor=Executors.newSingleThreadExecutor();
    private static final AtomicBoolean busy=new AtomicBoolean(false);
    private static final Handler main=new Handler(Looper.getMainLooper());
    private static WeakReference<Activity> visible=new WeakReference<>(null);
    private static String prompted="";
    static SharedPreferences preferences(Context c){return c.getSharedPreferences("app-updates",0);}
    static File verifiedFile(Context c){return new File(c.getFilesDir(),"updates/verified.apk");}
    private static File downloaded(Context c){return new File(c.getExternalFilesDir("updates"),"xsave-update.apk");}
    static String current(Context c){try{return c.getPackageManager().getPackageInfo(c.getPackageName(),0).versionName;}catch(Exception e){return "0.0.0";}}
    static void resume(Activity activity){
        if(!"app.xsave".equals(activity.getPackageName()))return; // Isolated test app must never check or install production updates.
        visible=new WeakReference<>(activity);poll();
        SharedPreferences p=preferences(activity);
        if(p.getBoolean("automatic",true) && System.currentTimeMillis()-p.getLong("checked",0)>86400000L)check(activity,false);
    }
    static void pause(Activity activity){if(visible.get()==activity)visible.clear();main.removeCallbacks(pollTask);}
    private static final Runnable pollTask=()->poll();
    private static void poll(){
        Activity activity=visible.get();if(activity==null || activity.isFinishing())return;
        SharedPreferences p=preferences(activity);
        if(p.getBoolean("ready",false))showReady(activity,false);
        else if(p.getLong("downloadId",-1)>=0){completed(activity,()->{});main.removeCallbacks(pollTask);main.postDelayed(pollTask,2000);}
    }
    static void show(Activity activity){
        SharedPreferences p=preferences(activity);
        LinearLayout panel=new LinearLayout(activity);panel.setOrientation(LinearLayout.VERTICAL);int pad=(int)(20*activity.getResources().getDisplayMetrics().density);panel.setPadding(pad,pad,pad,pad);
        CheckBox auto=new CheckBox(activity);auto.setText("启动时自动检查新版（每天最多一次）");auto.setChecked(p.getBoolean("automatic",true));auto.setOnCheckedChangeListener((v,value)->p.edit().putBoolean("automatic",value).apply());panel.addView(auto);
        TextView text=new TextView(activity);text.setText("当前版本 "+current(activity)+"\n从本项目 GitHub 正式发行版更新。下载完成后在应用内安装，系统会要求确认。\n"+p.getString("status",""));panel.addView(text);
        AlertDialog.Builder dialog=new AlertDialog.Builder(activity).setTitle("软件更新").setView(panel).setNegativeButton("关闭",null).setPositiveButton("检查更新",(d,w)->check(activity,true));
        if(p.getBoolean("ready",false))dialog.setNeutralButton("安装更新",(d,w)->showReady(activity,true));
        else if(p.getLong("downloadId",-1)>=0)dialog.setNeutralButton("取消更新下载",(d,w)->cancel(activity));
        dialog.show();
    }
    static JSONObject choose(JSONArray rows,String installed,String[] abis) throws Exception {
        JSONObject best=null;
        for(int i=0;i<rows.length();i++){
            JSONObject r=rows.getJSONObject(i);String tag=r.optString("tag_name");
            if(r.optBoolean("draft") || r.optBoolean("prerelease") || !tag.matches("android-v\\d{1,5}\\.\\d{1,5}\\.\\d{1,5}"))continue;
            String number=tag.substring(9);if(ReleaseVersion.compare(number,installed)<=0 || (best!=null && ReleaseVersion.compare(number,best.getString("version"))<=0))continue;
            JSONArray assets=r.optJSONArray("assets");if(assets==null)continue;
            JSONObject selected=null;
            for(String abi:abis){
                if(!Arrays.asList("arm64-v8a","armeabi-v7a","x86_64").contains(abi))continue;
                String name="XSave-"+number+"-"+abi+".apk";
                for(int j=0;j<assets.length();j++){
                    JSONObject a=assets.getJSONObject(j);String hash=a.optString("digest");long size=a.optLong("size");
                    if(name.equals(a.optString("name")) && "uploaded".equals(a.optString("state")) && (BASE+tag+"/"+name).equals(a.optString("browser_download_url")) && hash.matches("sha256:[0-9a-f]{64}") && size>0 && size<=MAX_APK){
                        selected=new JSONObject().put("version",number).put("url",a.getString("browser_download_url")).put("sha256",hash.substring(7)).put("size",size).put("notes",r.optString("body"));break;
                    }
                }
                if(selected!=null)break;
            }
            if(selected!=null)best=selected;
        }
        return best;
    }
    static void check(Activity activity,boolean manual){
        if(!busy.compareAndSet(false,true)){if(manual)toast(activity,"正在检查或校验更新，请稍候");return;}
        Context context=activity.getApplicationContext();WeakReference<Activity> ref=new WeakReference<>(activity);
        preferences(context).edit().putLong("checked",System.currentTimeMillis()).apply();
        if(manual)toast(activity,"正在检查软件更新…");
        executor.execute(()->{
            try{
                HttpURLConnection connection=(HttpURLConnection)new URL(API).openConnection();connection.setInstanceFollowRedirects(false);connection.setConnectTimeout(15000);connection.setReadTimeout(15000);connection.setRequestProperty("User-Agent","XSave-Updater");
                String json;
                try{
                    int status=connection.getResponseCode();if(status!=200)throw new IOException("检查更新 HTTP "+status);
                    try(InputStream in=connection.getInputStream();ByteArrayOutputStream out=new ByteArrayOutputStream()){
                        byte[] b=new byte[65536];int n;while((n=in.read(b))!=-1){out.write(b,0,n);if(out.size()>4*1024*1024)throw new IOException("更新信息过大");}json=out.toString("UTF-8");
                    }
                }finally{connection.disconnect();}
                JSONObject release=choose(new JSONArray(json),current(context),Build.SUPPORTED_ABIS);preferences(context).edit().putLong("checked",System.currentTimeMillis()).putString("status",release==null?"当前已是最新版":"发现新版 "+release.optString("version")).apply();
                main.post(()->{Activity a=ref.get();if(a==null || a.isFinishing() || a.isDestroyed())return;
                    if(visible.get()!=a)return;
                    if(release==null){if(manual)toast(a,"当前已是最新版 "+current(a));}
                    else new AlertDialog.Builder(a).setTitle("发现新版 "+release.optString("version")).setMessage(release.optString("notes").substring(0,Math.min(2000,release.optString("notes").length()))).setNegativeButton("稍后",null).setPositiveButton("下载更新",(d,w)->enqueue(a,release)).show();
                });
            }catch(Exception e){preferences(context).edit().putString("status","检查失败："+e.getMessage()).apply();if(manual)main.post(()->{Activity a=ref.get();if(a!=null)toast(a,"检查更新失败："+e.getMessage());});}
            finally{busy.set(false);}
        });
    }
    private static void enqueue(Activity activity,JSONObject release){
        try{
            SharedPreferences p=preferences(activity);if(p.getLong("downloadId",-1)>=0){toast(activity,"已有更新下载，请等待或先取消");return;}
            File folder=activity.getExternalFilesDir("updates");if(folder==null)throw new IOException("无法创建更新目录");
            Files.deleteIfExists(downloaded(activity).toPath());
            DownloadManager.Request request=new DownloadManager.Request(Uri.parse(release.getString("url"))).setTitle("XSave "+release.getString("version")+" 更新").setDescription("下载完成后在 XSave 内安装").setNotificationVisibility(DownloadManager.Request.VISIBILITY_VISIBLE).setDestinationInExternalFilesDir(activity,"updates","xsave-update.apk");
            long id=activity.getSystemService(DownloadManager.class).enqueue(request);
            p.edit().putString("release",release.toString()).putLong("downloadId",id).putBoolean("ready",false).putString("status","正在下载更新包，可在系统下载通知中查看进度").commit();prompted="";poll();toast(activity,"已开始下载更新，完成后可在应用内安装");
        }catch(Exception e){toast(activity,"无法下载更新："+e.getMessage());}
    }
    static void downloadFinished(Context c){
        long id=preferences(c).getLong("downloadId",-1);if(id<0)return;
        try(Cursor cursor=c.getSystemService(DownloadManager.class).query(new DownloadManager.Query().setFilterById(id))){
            if(cursor!=null && cursor.moveToFirst() && cursor.getInt(cursor.getColumnIndexOrThrow(DownloadManager.COLUMN_STATUS))==DownloadManager.STATUS_SUCCESSFUL)notifyReady(c);
        }catch(Exception ignored){}
    }
    static void completed(Context context,Runnable finished){
        Context c=context.getApplicationContext();if(!busy.compareAndSet(false,true)){finished.run();return;}
        executor.execute(()->{
            try{
                SharedPreferences p=preferences(c);long id=p.getLong("downloadId",-1);if(id<0 || p.getBoolean("ready",false))return;
                try(Cursor cursor=c.getSystemService(DownloadManager.class).query(new DownloadManager.Query().setFilterById(id))){
                    if(cursor==null || !cursor.moveToFirst())throw new IOException("更新下载已被移除，请重新检查更新");
                    int status=cursor.getInt(cursor.getColumnIndexOrThrow(DownloadManager.COLUMN_STATUS));
                    if(status==DownloadManager.STATUS_FAILED)throw new IOException("更新下载失败，请检查网络后重试");
                    if(status!=DownloadManager.STATUS_SUCCESSFUL)return;
                }
                JSONObject release=new JSONObject(p.getString("release","{}"));File source=downloaded(c),target=verifiedFile(c);target.getParentFile().mkdirs();
                if(source.length()!=release.getLong("size") || source.length()>MAX_APK)throw new IOException("更新包大小校验失败");
                Files.copy(source.toPath(),target.toPath(),StandardCopyOption.REPLACE_EXISTING);validate(c,target,release);
                if(p.getLong("downloadId",-1)!=id)return;
                p.edit().putBoolean("ready",true).putString("status","新版已下载并通过签名校验，可安装").commit();
                main.post(()->{Activity a=visible.get();if(a!=null && !a.isFinishing())showReady(a,false);else notifyReady(c);});
            }catch(Exception e){preferences(c).edit().remove("downloadId").putBoolean("ready",false).putString("status",e.getMessage()).apply();}
            finally{busy.set(false);finished.run();}
        });
    }
    static void validate(Context c,File apk,JSONObject release) throws Exception {
        MessageDigest sha=MessageDigest.getInstance("SHA-256");try(InputStream in=new FileInputStream(apk)){byte[] b=new byte[262144];int n;while((n=in.read(b))!=-1)sha.update(b,0,n);}
        if(!hex(sha.digest()).equals(release.getString("sha256")))throw new IOException("更新包 SHA-256 校验失败");
        PackageManager pm=c.getPackageManager();PackageInfo installed=pm.getPackageInfo(c.getPackageName(),PackageManager.GET_SIGNING_CERTIFICATES),next=pm.getPackageArchiveInfo(apk.getAbsolutePath(),PackageManager.GET_SIGNING_CERTIFICATES);
        if(next==null || !c.getPackageName().equals(next.packageName) || next.getLongVersionCode()<=installed.getLongVersionCode() || !release.getString("version").equals(next.versionName))throw new IOException("更新包的应用或版本不匹配");
        if(!signers(installed).equals(signers(next)))throw new IOException("更新包签名与已安装版本不一致");
    }
    private static Set<String> signers(PackageInfo info) throws Exception {
        if(info.signingInfo==null)throw new IOException("无法读取应用签名");Set<String> values=new HashSet<>();
        for(Signature s:info.signingInfo.getApkContentsSigners())values.add(hex(MessageDigest.getInstance("SHA-256").digest(s.toByteArray())));
        if(values.isEmpty())throw new IOException("应用签名缺失");return values;
    }
    private static String hex(byte[] value){StringBuilder out=new StringBuilder();for(byte b:value)out.append(String.format(Locale.ROOT,"%02x",b&255));return out.toString();}
    private static void showReady(Activity activity,boolean manual){
        SharedPreferences p=preferences(activity);if(!p.getBoolean("ready",false))return;
        try{
            JSONObject release=new JSONObject(p.getString("release","{}"));String number=release.getString("version");
            if(ReleaseVersion.compare(number,current(activity))<=0){cancel(activity);return;}
            if(!manual && prompted.equals(number))return;prompted=number;
            new AlertDialog.Builder(activity).setTitle("新版 "+number+" 已下载").setMessage("安装后保留原有下载历史。安卓系统会要求你确认安装。")
                .setNegativeButton("稍后",null).setPositiveButton("安装更新",(d,w)->install(activity,release)).show();
        }catch(Exception e){toast(activity,"更新信息失效，请重新检查");}
    }
    private static void install(Activity activity,JSONObject release){
        if(!activity.getPackageManager().canRequestPackageInstalls()){
            new AlertDialog.Builder(activity).setTitle("允许安装更新").setMessage("请在系统设置中允许 XSave 安装应用，返回后再次点击“安装更新”。")
                .setPositiveButton("打开设置",(d,w)->{
                    try{activity.startActivity(new Intent(Settings.ACTION_MANAGE_UNKNOWN_APP_SOURCES,Uri.parse("package:"+activity.getPackageName())));}
                    catch(Exception e){toast(activity,"请在系统设置中找到 XSave，允许“安装未知应用”，然后返回重试");}
                }).setNegativeButton("取消",null).show();return;
        }
        WeakReference<Activity> ref=new WeakReference<>(activity);executor.execute(()->{
            try{
                validate(activity.getApplicationContext(),verifiedFile(activity),release);
                main.post(()->{Activity a=ref.get();if(a==null || a.isFinishing())return;
                    Uri uri=Uri.parse("content://"+a.getPackageName()+".updates/update.apk");
                    Intent intent=new Intent(Intent.ACTION_VIEW).setDataAndType(uri,"application/vnd.android.package-archive").addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION);intent.setClipData(ClipData.newRawUri("XSave update",uri));
                    try{a.startActivity(intent);}catch(Exception e){toast(a,"无法打开系统安装界面："+e.getMessage());}
                });
            }catch(Exception e){main.post(()->{Activity a=ref.get();if(a!=null)toast(a,"无法安装更新："+e.getMessage());});}
        });
    }
    private static void cancel(Context c){
        SharedPreferences p=preferences(c);long id=p.getLong("downloadId",-1);if(id>=0)c.getSystemService(DownloadManager.class).remove(id);
        p.edit().remove("downloadId").remove("release").putBoolean("ready",false).putString("status","").apply();prompted="";
        try{Files.deleteIfExists(verifiedFile(c).toPath());}catch(IOException ignored){}
    }
    private static void notifyReady(Context c){
        NotificationManager manager=c.getSystemService(NotificationManager.class);manager.createNotificationChannel(new NotificationChannel("app-update","软件更新",NotificationManager.IMPORTANCE_DEFAULT));
        PendingIntent open=PendingIntent.getActivity(c,601,new Intent(c,MainActivity.class),PendingIntent.FLAG_UPDATE_CURRENT|PendingIntent.FLAG_IMMUTABLE);
        try{manager.notify(601,new Notification.Builder(c,"app-update").setSmallIcon(R.drawable.ic_download).setContentTitle("XSave 更新已下载").setContentText("点击打开 XSave 校验并安装新版").setAutoCancel(true).setContentIntent(open).build());}catch(SecurityException ignored){}
    }
    private static void toast(Context c,String text){Toast.makeText(c,text,Toast.LENGTH_LONG).show();}
}
