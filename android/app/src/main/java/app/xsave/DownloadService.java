package app.xsave;

import android.app.*;
import android.content.*;
import android.content.pm.ServiceInfo;
import android.net.Uri;
import android.os.*;
import com.yausername.youtubedl_android.*;
import com.yausername.ffmpeg.FFmpeg;
import kotlin.Unit;
import org.json.JSONObject;
import org.json.JSONArray;
import java.io.*;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.util.*;
import java.util.concurrent.*;
import java.util.concurrent.atomic.AtomicBoolean;

public final class DownloadService extends Service {
    static final String CHANNEL="downloads", UPDATE="__update__";
    static volatile boolean alive=false;
    private final ExecutorService worker=Executors.newSingleThreadExecutor();
    private final ScheduledExecutorService canceller=Executors.newSingleThreadScheduledExecutor();
    private static final class Token extends AtomicBoolean { final String processId=UUID.randomUUID().toString(); volatile String action="cancel"; }
    private final Map<String,Token> tokens=new ConcurrentHashMap<>();
    private final Handler main=new Handler(Looper.getMainLooper());
    private int pending=0, lastStartId;
    private volatile String current;
    private volatile boolean destroyed;
    private PowerManager.WakeLock wakeLock;

    @Override public void onCreate() {
        super.onCreate(); alive=true;
        Jobs.recover(this); MediaPublisher.recover(this);
        NotificationManager manager=getSystemService(NotificationManager.class);
        manager.createNotificationChannel(new NotificationChannel(CHANNEL,"视频下载",NotificationManager.IMPORTANCE_LOW));
        canceller.scheduleWithFixedDelay(()->{
            String id=current;
            Token token=id==null ? null : tokens.get(id);
            if(token!=null && token.get()) {
                try { YoutubeDL.getInstance().destroyProcessById(token.processId); } catch(Exception ignored) {}
            }
        },300,300,TimeUnit.MILLISECONDS);
    }
    @Override public int onStartCommand(Intent intent,int flags,int startId) {
        lastStartId=startId;
        startForeground(1,notification("准备下载",-1,null),ServiceInfo.FOREGROUND_SERVICE_TYPE_DATA_SYNC);
        if(intent==null) { finishIfIdle(); return START_NOT_STICKY; }
        String operation=intent.hasExtra("delete")?"delete":intent.hasExtra("pause")?"pause":intent.hasExtra("cancel")?"cancel":null;
        if(operation!=null) {
            synchronized(tokens){
            String id=intent.getStringExtra(operation);Token t=tokens.get(id);
            if(t!=null){
                t.action=operation;t.set(true);
                if(!id.equals(current))applyControl(id,operation);
            } else applyControl(id,operation);
            }
            finishIfIdle();return START_NOT_STICKY;
        }
        String url=intent.getStringExtra("url");
        if(!UPDATE.equals(url)) url=ShareParser.parse(url);
        if(url==null) { finishIfIdle(); return START_NOT_STICKY; }
        Jobs.Job job=null;
        String retry=intent.getStringExtra("retry");
        if(retry!=null) {
            job=Jobs.find(this,retry);
            if(job!=null && (job.active() || !job.url.equals(url))) job=null;
            if(job!=null) { job.state="queued"; job.message="等待重试"; job.detail=""; job.progress=-1; job.finished=0; Jobs.saveExisting(this,job); }
        } else job=Jobs.newJob(this,url);
        if(job==null) { finishIfIdle(); return START_NOT_STICKY; }
        Token token=new Token();
        tokens.put(job.id,token);
        pending++;
        if(wakeLock==null) {
            wakeLock=getSystemService(PowerManager.class).newWakeLock(PowerManager.PARTIAL_WAKE_LOCK,"XSave:download");
            wakeLock.acquire(TimeUnit.HOURS.toMillis(6));
        }
        Jobs.Job queued=job;
        worker.execute(()->run(queued,token));
        return START_NOT_STICKY;
    }
    private void run(Jobs.Job job,Token token) {
        current=job.id;
        try {
            if(tokens.get(job.id)!=token || Jobs.find(this,job.id)==null)return;
            check(token);
            set(job,"running","正在初始化下载引擎",-1);
            YoutubeDL.getInstance().init(this);
            FFmpeg.getInstance().init(this);
            check(token);
            if(UPDATE.equals(job.url)) {
                set(job,"running","正在检查解析引擎更新",-1);
                YoutubeDL.getInstance().updateYoutubeDL(this,YoutubeDL.UpdateChannel._STABLE);
                check(token);
                set(job,"done","解析引擎已更新至 "+YoutubeDL.getInstance().versionName(this),100);
            } else download(job,token);
        } catch(Exception e) {
            if(token.get() || destroyed || e instanceof YoutubeDL.CanceledException) {
                if(!"delete".equals(token.action))
                    set(job,"pause".equals(token.action)?"paused":"cancelled",("pause".equals(token.action)?"已暂停，可继续":"已取消")+savedSuffix(job),-1);
            } else {
                String detail=e instanceof DownloadErrors.AttemptsFailed
                    ? ((DownloadErrors.AttemptsFailed)e).details : String.valueOf(e.getMessage());
                String engine=YoutubeDL.getInstance().versionName(this);
                job.detail="XSave 1.3.0 · 匿名访问（未读取平台账号）"
                    +"\n链接："+job.url+"\n引擎："+(engine==null?"内置 2026.12.06":engine)
                    +"\n备用解析："+(FxFallback.enabled(this)?"已启用 FxTwitter":"未启用")+"\n\n"+detail;
                set(job,"failed",DownloadErrors.friendly(e.getMessage())+savedSuffix(job),-1);
            }
        } finally {
            synchronized(tokens){
                if("delete".equals(token.action))applyControl(job.id,"delete");
                current=null; tokens.remove(job.id,token);
            }
            main.post(()->{ pending--; finishIfIdle(); });
        }
    }
    private void applyControl(String id,String action){
        Jobs.Job job=Jobs.find(this,id);if(job==null)return;
        try{
            if("delete".equals(action)){Jobs.delete(this,id);return;}
            if(job.active() || job.state.equals("choosing"))set(job,"pause".equals(action)?"paused":"cancelled","pause".equals(action)?"已暂停，可继续":"已取消",-1);
        }catch(Exception e){set(job,"failed","无法清理任务缓存，请重试删除",-1);}
    }
    private String savedSuffix(Jobs.Job j) {
        return j.uris.isEmpty() ? "" : "（已保留 "+j.uris.size()+" 个视频）";
    }
    private void download(Jobs.Job job,Token token) throws Exception {
        File base=getExternalFilesDir("staging");
        if(base==null) base=new File(getFilesDir(),"staging");
        File folder=new File(base,job.id);
        if(!folder.isDirectory() && !folder.mkdirs()) throw new IOException("无法创建下载目录");
        if(folder.getUsableSpace()<100L*1024*1024) throw new IOException("手机存储空间不足，请清理后重试");
        File completed=new File(folder,"completed.txt");
        Exception failure=null;
        List<String> attempts=new ArrayList<>();
        boolean usedFallback=false;
        for(int attempt=0;attempt<ShareParser.providerCount(job.url);attempt++) {
            check(token);
            if(attempt==2 && !FxFallback.enabled(this))break;
            set(job,"running",attempt==0 ? "正在解析可用画质" : attempt==1 ? "正在尝试 X 备用接口" : "正在通过 FxTwitter 解析",-1);
            long[] last={0};
            String stage="解析视频信息";
            try {
                File metadata=resolve(job,folder,attempt,token);
                check(token);
                if(metadata==null)return;
                stage="下载或合并视频";
                YoutubeDLRequest req=new YoutubeDLRequest(Collections.emptyList());
                req.addCommands(DownloadPolicy.arguments());
                req.addOption("--load-info-json",metadata.getAbsolutePath());
                req.addOption("-o",new File(folder,"%(id)s.%(format_id)s.%(ext)s").getAbsolutePath());
                req.addCommands(Arrays.asList("--print-to-file","after_move:%(filepath)s",completed.getAbsolutePath()));
                set(job,"running","解析成功，准备下载"+(job.videoCount>1 ? " "+job.videoCount+" 个视频" : ""),-1);
                YoutubeDL.getInstance().execute(req,token.processId,(progress,eta,line)->{
                    long now=System.currentTimeMillis();
                    if(now-last[0]>700) {
                        last[0]=now;
                        int p=Math.max(0,Math.min(100,Math.round(progress)));
                        set(job,"running",p>=100 ? "正在合并与校验视频" : "正在下载所选画质 · "+p+"%",p);
                    }
                    return Unit.INSTANCE;
                });
                usedFallback=attempt==2;
                failure=null; break;
            } catch(Exception e) {
                check(token);
                failure=e;
                attempts.add(DownloadErrors.attempt(attempt,stage,e));
                // Do not repeat a partly successful playlist via another API.
                if(!completedFiles(folder,completed).isEmpty()) break;
                // A valid metadata result already exists; another provider will not
                // repair local storage, muxing or media transfer errors.
                if(!"解析视频信息".equals(stage))break;
            }
        }
        check(token);
        List<File> files=completedFiles(folder,completed);
        if(files.isEmpty()) {
            if(failure!=null) throw new DownloadErrors.AttemptsFailed(failure,attempts);
            throw new IOException("这个链接没有可下载的视频");
        }
        for(File file:files) {
            check(token);
            String name=(ShareParser.isYoutube(job.url)?"YouTube_":"X_")+ShareParser.videoId(job.url)+"_"+file.getName();
            if(job.names.contains(name)) continue;
            Covers.fromVideo(this,job.id,file);
            String quality=quality(folder,file);
            set(job,"running","正在保存到相册"+quality,-1);
            Uri uri=MediaPublisher.publish(this,file,name,()->token.get() || destroyed);
            job.uris.add(uri.toString()); job.names.add(name); Jobs.saveExisting(this,job);
        }
        if(failure!=null) throw new DownloadErrors.AttemptsFailed(failure,attempts);
        String selectedQuality=files.size()==1 ? quality(folder,files.get(0)) : " · 所选画质";
        set(job,"done","已保存 "+job.uris.size()+" 个视频"+selectedQuality+(usedFallback?" · FxTwitter 解析":""),100);
        deleteLocal(folder);
    }
    private File resolve(Jobs.Job job,File folder,int attempt,Token token) throws Exception {
        YoutubeDLRequest request=new YoutubeDLRequest(attempt==2?"xsave-fx:"+ShareParser.tweetId(job.url):job.url);
        request.addCommands(Arrays.asList("--ignore-config","--no-cache-dir",ShareParser.isYoutube(job.url)?"--no-playlist":"--yes-playlist",
            "--skip-download","--dump-single-json","--socket-timeout","25","--retries","2"));
        if(attempt==1)request.addOption("--extractor-args","twitter:api=syndication");
        if(attempt==2) {
            if(!FxFallback.enabled(this))throw new IOException("备用解析未启用");
            request.addOption("--plugin-dirs",FxFallback.install(this).getAbsolutePath());
        }
        String json=YoutubeDL.getInstance().execute(request,token.processId,null).getOut();
        check(token);
        JSONObject info=new JSONObject(json);
        if(info.optBoolean("is_live") || "is_upcoming".equals(info.optString("live_status")))
            throw new IOException("当前不支持正在直播或尚未开始的视频，请在直播结束后重试");
        VideoMetadata metadata=VideoMetadata.parse(info);
        job.title=metadata.title;job.author=metadata.author;job.thumbnail=metadata.thumbnail;job.videoCount=metadata.count;
        Jobs.saveExisting(this,job);
        Covers.request(this,job);
        File output=new File(folder,"resolved.json");
        JSONArray videos=VideoMetadata.downloadInfo(info);
        job.options=Quality.choices(videos);
        JSONArray selected=Quality.selected(videos,job.selection);
        if(selected==null){
            boolean changed=job.selection.length()>0;job.selection=new JSONObject();
            set(job,"choosing",changed?"可用画质已变化，请重新选择":"请选择画质后开始下载",-1);
            return null;
        }
        Files.write(output.toPath(),selected.toString().getBytes(StandardCharsets.UTF_8));
        return output;
    }
    private static List<File> completedFiles(File folder,File log) throws IOException {
        List<File> result=new ArrayList<>();
        if(!log.isFile()) return result;
        String prefix=folder.getCanonicalPath()+File.separator;
        Set<String> seen=new LinkedHashSet<>(Files.readAllLines(log.toPath(),StandardCharsets.UTF_8));
        for(String path:seen) {
            File file=new File(path);
            if(file.getCanonicalPath().startsWith(prefix) && file.isFile() && file.length()>0 &&
               file.getName().matches(".*\\.(mp4|mkv|webm|mov)$")) result.add(file);
        }
        return result;
    }
    private String quality(File folder,File file) {
        try {
            String stem=file.getName().replaceFirst("\\.[^.]+$","");
            JSONObject info=new JSONObject(new String(Files.readAllBytes(new File(folder,stem+".info.json").toPath()), StandardCharsets.UTF_8));
            int h=info.optInt("height"); int w=info.optInt("width");
            return h>0 ? " · "+w+" × "+h : "";
        } catch(Exception ignored) { return ""; }
    }
    private void check(Token token) throws InterruptedIOException {
        if(token.get() || destroyed || Thread.currentThread().isInterrupted()) throw new InterruptedIOException("已取消");
    }
    private void set(Jobs.Job job,String state,String message,int progress) {
        job.state=state; job.message=message; job.progress=progress;
        if(!job.active() && !state.equals("choosing") && !state.equals("paused"))job.finished=System.currentTimeMillis();
        if(!Jobs.saveExisting(this,job))return;
        if(!destroyed) {
            try { getSystemService(NotificationManager.class).notify(1,notification(message,progress,job.active()?job.id:null)); }
            catch(SecurityException ignored) {}
        }
    }
    private Notification notification(String text,int progress,String id) {
        PendingIntent open=PendingIntent.getActivity(this,0,new Intent(this,MainActivity.class),
            PendingIntent.FLAG_UPDATE_CURRENT|PendingIntent.FLAG_IMMUTABLE);
        Notification.Builder b=new Notification.Builder(this,CHANNEL).setSmallIcon(R.drawable.ic_download)
            .setContentTitle("XSave").setContentText(text).setContentIntent(open).setOnlyAlertOnce(true)
            .setOngoing(id!=null).setCategory(Notification.CATEGORY_PROGRESS);
        if(id!=null) {
            b.setProgress(100,Math.max(0,progress),progress<0);
            Intent cancel=new Intent(this,DownloadService.class).putExtra("pause",id);
            PendingIntent action=PendingIntent.getService(this,id.hashCode(),cancel,
                PendingIntent.FLAG_UPDATE_CURRENT|PendingIntent.FLAG_IMMUTABLE);
            b.addAction(new Notification.Action.Builder(null,"暂停",action).build());
        }
        return b.build();
    }
    private void finishIfIdle() {
        if(pending>0) return;
        if(wakeLock!=null && wakeLock.isHeld()) wakeLock.release();
        wakeLock=null;
        stopForeground(STOP_FOREGROUND_DETACH);
        stopSelfResult(lastStartId);
    }
    @Override public void onTimeout(int startId,int fgsType) {
        for(Token token:tokens.values()) token.set(true);
        stopForeground(STOP_FOREGROUND_REMOVE);
        stopSelf();
    }
    @Override public void onDestroy() {
        destroyed=true; alive=false;
        for(Token t:tokens.values()) t.set(true);
        String id=current;Token running=id==null?null:tokens.get(id);
        if(running!=null) new Thread(()->{try{YoutubeDL.getInstance().destroyProcessById(running.processId);}catch(Exception ignored){}}).start();
        worker.shutdownNow(); canceller.shutdownNow();
        Jobs.recover(this);
        if(wakeLock!=null && wakeLock.isHeld()) wakeLock.release();
        super.onDestroy();
    }
    private static void deleteLocal(File file) {
        // Only called on a known job directory under this app's staging folder.
        File[] children=file.listFiles();
        if(children!=null) for(File child:children) deleteLocal(child);
        file.delete();
    }
    @Override public IBinder onBind(Intent intent) { return null; }
}




