package app.xsave;

import android.app.*;
import android.content.*;
import android.os.*;
import android.service.notification.StatusBarNotification;
import android.test.InstrumentationTestCase;
import org.json.*;
import java.io.*;
import java.net.*;
import java.nio.charset.StandardCharsets;
import java.util.*;
import java.util.concurrent.*;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.function.BooleanSupplier;

/** Real service + native yt-dlp downloading a throttled local HTTP payload.
 * Tests stop before MediaStore publication, which needs API 29+.
 * No public platform, proxy, account or personal video is involved. */
public final class BackgroundTest extends InstrumentationTestCase {
    private Context context;
    private Activity activity;
    private SlowServer server;
    private DownloadService service;
    @Override protected void setUp() throws Exception {
        super.setUp();context=getInstrumentation().getTargetContext();
        assertEquals("app.xsave.featurecheck",context.getPackageName());
        assertFalse(DownloadService.alive);
        Jobs.closeForTests();context.deleteDatabase("xsave-history.db");
        context.getSharedPreferences("jobs",0).edit().clear().commit();
        context.getSystemService(NotificationManager.class).cancelAll();
        server=new SlowServer();server.start();
        JSONObject format=new JSONObject().put("format_id","test").put("url",server.url())
            .put("ext","mp4").put("protocol","http").put("width",640).put("height",360)
            .put("vcodec","avc1").put("acodec","aac").put("filesize",SlowServer.SIZE);
        FixtureComponents.metadata=new JSONObject().put("id","fixture").put("title","后台下载测试")
            .put("extractor","fixture").put("webpage_url","https://x.com/i/status/123456789")
            .put("formats",new JSONArray().put(format));
        activity=getInstrumentation().startActivitySync(new Intent(context,MainActivity.class).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK));
        getInstrumentation().waitForIdleSync();
    }
    private Jobs.Job enqueue(String suffix) throws Exception {
        Jobs.Job job=new Jobs.Job();job.id="background-"+suffix;job.url="https://x.com/i/status/12345678"+suffix;
        job.state="paused";job.selection.put("fixture","test");Jobs.save(context,job);
        context.startForegroundService(new Intent(context,DownloadService.class).putExtra("url",job.url).putExtra("retry",job.id));
        return job;
    }
    private long partialBytes(Jobs.Job job) {
        File folder=new File(context.getExternalFilesDir("staging"),job.id);
        File[] files=folder.listFiles();long size=0;
        if(files!=null)for(File f:files)if(f.getName().endsWith(".part"))size+=f.length();
        return size;
    }
    private void await(String description,BooleanSupplier condition) throws Exception {
        long deadline=SystemClock.elapsedRealtime()+30000;
        while(!condition.getAsBoolean() && SystemClock.elapsedRealtime()<deadline)Thread.sleep(100);
        assertTrue(description,condition.getAsBoolean());
    }
    private Notification notification(String tag,int id) {
        for(StatusBarNotification n:context.getSystemService(NotificationManager.class).getActiveNotifications())
            if(Objects.equals(tag,n.getTag()) && n.getId()==id)return n.getNotification();
        return null;
    }
    private PowerManager.WakeLock wakeLock(DownloadService instance) throws Exception {
        java.lang.reflect.Field field=DownloadService.class.getDeclaredField("wakeLock");field.setAccessible(true);
        return (PowerManager.WakeLock)field.get(instance);
    }
    private void shell(String command) throws Exception {
        try(InputStream in=new ParcelFileDescriptor.AutoCloseInputStream(
            getInstrumentation().getUiAutomation().executeShellCommand(command))) {
            byte[] buffer=new byte[1024];while(in.read(buffer)!=-1){}
        }
    }
    public void testScreenOffTransferNotificationPauseResumeAndDelete() throws Exception {
        Jobs.Job job=enqueue("1");
        await("Native downloader must write partial data",()->partialBytes(job)>32768);
        service=FixtureComponents.instance;assertNotNull(service);
        PowerManager.WakeLock lock=wakeLock(service);assertNotNull(lock);assertTrue(lock.isHeld());
        getInstrumentation().runOnMainSync(()->activity.moveTaskToBack(true));
        shell("input keyevent 223");
        assertFalse("Emulator screen must actually be off",context.getSystemService(PowerManager.class).isInteractive());
        long before=partialBytes(job);
        await("Download must advance with the activity in background and screen off",()->partialBytes(job)>before+65536);
        android.util.Log.i("XSaveBackgroundTest","Screen-off bytes: "+before+" -> "+partialBytes(job));
        Notification active=notification(null,DownloadNotifications.PROGRESS);assertNotNull(active);
        boolean foreground=false;
        for(ActivityManager.RunningServiceInfo info:context.getSystemService(ActivityManager.class).getRunningServices(100))
            if(info.service.getClassName().equals(DownloadService.class.getName()))foreground=info.foreground;
        assertTrue("ActivityManager must report a foreground download service",foreground);
        assertTrue((active.flags & Notification.FLAG_ONGOING_EVENT)!=0);
        assertEquals("暂停",active.actions[0].title);active.actions[0].actionIntent.send();
        await("Pause must stop the service",()->!DownloadService.alive && "paused".equals(Jobs.find(context,job.id).state));
        long paused=partialBytes(job);assertTrue(paused>0);assertFalse(lock.isHeld());
        Notification result=notification(job.id,DownloadNotifications.RESULT);assertNotNull(result);
        assertEquals("继续",result.actions[0].title);result.actions[0].actionIntent.send();
        await("Continue from notification must use a nonzero Range and grow the partial file",
            ()->server.ranges.get()>0 && partialBytes(job)>paused+32768);
        android.util.Log.i("XSaveBackgroundTest","Range resume: "+server.ranges.get()+", bytes: "+paused+" -> "+partialBytes(job));
        context.startForegroundService(new Intent(context,DownloadService.class).putExtra("delete",job.id));
        await("Delete must stop the service and remove the record",()->!DownloadService.alive && Jobs.find(context,job.id)==null);
        assertFalse(new File(context.getExternalFilesDir("staging"),job.id).exists());
        assertNull(notification(job.id,DownloadNotifications.RESULT));
        assertNull(notification(null,DownloadNotifications.PROGRESS));
    }
    public void testSystemTimeoutPreservesQueueAndRejectsLateProgress() throws Exception {
        Jobs.Job job=enqueue("1");await("Download must start",()->partialBytes(job)>32768);
        service=FixtureComponents.instance;PowerManager.WakeLock lock=wakeLock(service);
        Jobs.Job queued=enqueue("2");await("Second task must queue",()->"queued".equals(Jobs.find(context,queued.id).state));
        getInstrumentation().runOnMainSync(()->service.onTimeout(1,android.content.pm.ServiceInfo.FOREGROUND_SERVICE_TYPE_DATA_SYNC));
        await("Timeout must promptly stop the foreground service",()->!DownloadService.alive);
        assertFalse(lock.isHeld());assertTrue(partialBytes(job)>0);
        for(Jobs.Job original:Arrays.asList(job,queued)) {
            Jobs.Job saved=Jobs.find(context,original.id);assertEquals("paused",saved.state);
            assertTrue(saved.message.contains("时限"));assertEquals("test",saved.selection.getString("fixture"));
            assertNotNull(notification(saved.id,DownloadNotifications.RESULT));
        }
        java.lang.reflect.Method set=DownloadService.class.getDeclaredMethod("set",Jobs.Job.class,String.class,String.class,int.class);
        set.setAccessible(true);set.invoke(service,job,"running","late callback",99);
        assertEquals("paused",Jobs.find(context,job.id).state);
        assertTrue(Jobs.find(context,job.id).message.contains("时限"));
    }
    @Override protected void tearDown() throws Exception {
        try {
            shell("input keyevent 224");
            context.stopService(new Intent(context,DownloadService.class));
            await("Test service must stop",()->!DownloadService.alive);
            server.close();Thread.sleep(400);
            for(Jobs.Job job:Jobs.all(context))Jobs.delete(context,job.id);
            context.getSystemService(NotificationManager.class).cancelAll();
            if(activity!=null)getInstrumentation().runOnMainSync(()->activity.finish());
            FixtureComponents.metadata=null;FixtureComponents.instance=null;
        } finally {super.tearDown();}
    }
    private static final class SlowServer implements Closeable {
        static final int SIZE=16*1024*1024;
        final ServerSocket socket=new ServerSocket(0,10,InetAddress.getByName("127.0.0.1"));
        final ExecutorService clients=Executors.newCachedThreadPool();
        final Set<Socket> connections=ConcurrentHashMap.newKeySet();
        final AtomicInteger ranges=new AtomicInteger();
        volatile boolean closed;
        SlowServer() throws IOException {}
        String url(){return "http://127.0.0.1:"+socket.getLocalPort()+"/fixture.mp4";}
        void start(){clients.execute(()->{while(!closed)try{
            Socket client=socket.accept();connections.add(client);clients.execute(()->serve(client));
        }catch(IOException ignored){}});}
        void serve(Socket client) {
            try(Socket connection=client) {
                BufferedReader reader=new BufferedReader(new InputStreamReader(connection.getInputStream(),StandardCharsets.US_ASCII));
                String request=reader.readLine(),line;int start=0;
                while((line=reader.readLine())!=null && !line.isEmpty())
                    if(line.toLowerCase(Locale.ROOT).startsWith("range: bytes="))start=Integer.parseInt(line.substring(line.indexOf('=')+1).split("-")[0]);
                if(start>0)ranges.incrementAndGet();
                OutputStream out=connection.getOutputStream();
                String headers="HTTP/1.1 "+(start>0?"206 Partial Content":"200 OK")+"\r\nContent-Type: video/mp4\r\nAccept-Ranges: bytes\r\nContent-Length: "+(SIZE-start)+"\r\nConnection: close\r\n";
                if(start>0)headers+="Content-Range: bytes "+start+"-"+(SIZE-1)+"/"+SIZE+"\r\n";
                out.write((headers+"\r\n").getBytes(StandardCharsets.US_ASCII));out.flush();
                if(request!=null && request.startsWith("HEAD"))return;
                byte[] bytes=new byte[8192];Arrays.fill(bytes,(byte)0x5a);
                for(int sent=start;sent<SIZE && !closed;) {
                    int count=Math.min(bytes.length,SIZE-sent);out.write(bytes,0,count);out.flush();sent+=count;Thread.sleep(80);
                }
            }catch(Exception ignored){}finally{connections.remove(client);}
        }
        @Override public void close() throws IOException {
            closed=true;socket.close();for(Socket client:connections)client.close();clients.shutdownNow();
        }
    }
}
