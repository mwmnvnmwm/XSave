package app.xsave;

import android.app.Activity;
import android.content.*;
import android.graphics.*;
import android.test.InstrumentationTestCase;
import android.view.View;
import android.view.ViewGroup;
import android.widget.*;
import org.json.*;
import java.io.*;
import java.util.*;

public final class FeatureTest extends InstrumentationTestCase {
    private Context context;
    public void testXiaohongshuSharedTextAndHttpsCover() throws Exception {
        Activity activity=getInstrumentation().startActivitySync(new Intent(context,MainActivity.class).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK));
        getInstrumentation().waitForIdleSync();
        getInstrumentation().runOnMainSync(()->{
            activity.getPreferences(0).edit().putBoolean("auto",false).commit();
            String shared="62 【视频标题 | 小红书】 https://www.xiaohongshu.com/discovery/item/0123456789abcdef01234567?source=webshare&xsec_token=fixture%2B=&xsec_source=pc_share";
            ((MainActivity)activity).onNewIntent(new Intent(Intent.ACTION_SEND).setType("text/plain").putExtra(Intent.EXTRA_TEXT,shared));
            EditText input=activity.findViewById(R.id.tweet_input);assertEquals(shared,input.getText().toString());
            assertEquals("https://www.xiaohongshu.com/explore/0123456789abcdef01234567?xsec_token=fixture%2B=&xsec_source=pc_share",ShareParser.parse(input.getText().toString()));
            activity.finish();
        });
        assertEquals("https://sns-webpic-qc.xhscdn.com/cover.jpg",VideoMetadata.safeThumbnail("http://sns-webpic-qc.xhscdn.com/cover.jpg"));
        for(String value:new String[]{"http://xhscdn.com.evil/a","https://evilxhscdn.com/a","http://user@sns-webpic-qc.xhscdn.com/a"})
            assertEquals("",VideoMetadata.safeThumbnail(value));
        JSONObject format=new JSONObject().put("format_id","0").put("url","https://sns-video-v2.xhscdn.com/video.mp4").put("width",1280).put("height",720).put("vcodec","h264").put("acodec","aac").put("ext","mp4");
        JSONObject info=new JSONObject().put("id","fixture").put("extractor_key","XiaoHongShu").put("formats",new JSONArray().put(format));
        assertTrue(Quality.choices(new JSONArray().put(info)).getJSONObject(0).getJSONArray("formats").getJSONObject(0).getString("label").contains("线路 1"));
        assertTrue(DownloadErrors.xiaohongshuLinkError("Unable to extract initial state"));
        assertFalse(DownloadErrors.xiaohongshuLinkError("No space left on device"));
    }
    public void testPausedTaskPersistenceDeletionAndSavedFileProtection() throws Exception {
        Jobs.Job paused=job("task-delete","Paused fixture","paused",44);Jobs.save(context,paused);
        Jobs.closeForTests();Jobs.recover(context);assertEquals("paused",Jobs.find(context,paused.id).state);
        File folder=new File(context.getExternalFilesDir("staging"),paused.id);assertTrue(folder.mkdirs() || folder.isDirectory());
        java.nio.file.Files.write(new File(folder,"video.part").toPath(),new byte[]{1,2,3});
        File saved=new File(context.getFilesDir(),"already-saved.mp4");java.nio.file.Files.write(saved.toPath(),new byte[]{4,5,6});
        File cover=Covers.file(context,paused.id);cover.getParentFile().mkdirs();java.nio.file.Files.write(cover.toPath(),new byte[]{7});
        Jobs.delete(context,paused.id);assertNull(Jobs.find(context,paused.id));
        paused.state="cancelled";assertFalse(Jobs.saveExisting(context,paused));assertNull(Jobs.find(context,paused.id));assertFalse(folder.exists());assertFalse(cover.exists());assertTrue(saved.isFile());
        try{TaskFiles.remove(context,"../outside");fail("Must reject paths outside task cache");}catch(IOException expected){}
        saved.delete();
    }
    public void testQualityCatalogSelectionAndPendingHistory() throws Exception {
        JSONObject low=new JSONObject().put("format_id","low").put("url","https://video.twimg.com/low.mp4").put("ext","mp4").put("width",640).put("height",360).put("vcodec","avc1").put("acodec","none");
        JSONObject high=new JSONObject(low.toString()).put("format_id","high").put("width",1920).put("height",1080);
        JSONObject audio=new JSONObject().put("format_id","audio").put("url","https://video.twimg.com/audio.m4a").put("vcodec","none").put("acodec","aac");
        JSONObject info=new JSONObject().put("id","v").put("title","Quality fixture").put("formats",new JSONArray().put(low).put(high).put(audio));
        JSONArray videos=new JSONArray().put(info),groups=Quality.choices(videos);
        assertEquals(2,groups.getJSONObject(0).getJSONArray("formats").length());
        assertEquals("high",groups.getJSONObject(0).getJSONArray("formats").getJSONObject(0).getString("id"));
        assertNull(Quality.selected(videos,new JSONObject()));
        JSONArray selected=Quality.selected(videos,new JSONObject().put("v","low"));
        assertEquals(360,selected.getJSONObject(0).getJSONArray("formats").getJSONObject(0).getInt("height"));
        assertEquals(2,selected.getJSONObject(0).getJSONArray("formats").length());
        Jobs.Job pending=job("choice","Choice","choosing",42);pending.options=groups;Jobs.save(context,pending);
        Jobs.closeForTests();Jobs.recover(context);assertEquals("choosing",Jobs.find(context,"choice").state);
        assertTrue(Jobs.hasActive(context,pending.url));assertNull(Jobs.newJob(context,pending.url));
        Activity activity=getInstrumentation().startActivitySync(new Intent(context,MainActivity.class).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK));
        getInstrumentation().waitForIdleSync();android.os.SystemClock.sleep(250);
        java.lang.reflect.Field field=MainActivity.class.getDeclaredField("qualityDialog");field.setAccessible(true);
        getInstrumentation().runOnMainSync(()->{
            try{
                android.app.AlertDialog dialog=(android.app.AlertDialog)field.get(activity);assertNotNull(dialog);
                assertNotNull(findText(dialog.getWindow().getDecorView(),"选择下载画质"));
                dialog.getButton(android.app.AlertDialog.BUTTON_NEGATIVE).performClick();
                assertEquals("choosing",Jobs.find(context,"choice").state);activity.finish();
            }catch(Exception e){throw new RuntimeException(e);}
        });
    }
    public void testYoutubeShareAndCoverMetadata() throws Exception {
        Activity activity=getInstrumentation().startActivitySync(new Intent(context,MainActivity.class).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK));
        getInstrumentation().waitForIdleSync();
        getInstrumentation().runOnMainSync(()->{
            activity.getPreferences(0).edit().putBoolean("auto",false).commit();
            String shared="https://youtu.be/AbCd_12-xyz?si=tracking";
            ((MainActivity)activity).onNewIntent(new Intent(Intent.ACTION_SEND).setType("text/plain").putExtra(Intent.EXTRA_TEXT,shared));
            EditText input=activity.findViewById(R.id.tweet_input);
            assertEquals(shared,input.getText().toString());
            assertEquals("https://www.youtube.com/watch?v=AbCd_12-xyz",ShareParser.parse(input.getText().toString()));
            assertNull(activity.getIntent().getAction());
            activity.finish();
        });
        String url="https://i.ytimg.com/vi/AbCd_12-xyz/maxresdefault.jpg";
        JSONObject info=new JSONObject().put("title","YouTube fixture").put("formats",new JSONArray()).put("thumbnail",url);
        assertEquals(url,VideoMetadata.parse(info).thumbnail);
        assertEquals("",VideoMetadata.safeThumbnail("https://i.ytimg.com.evil/a.jpg"));
    }
    @Override protected void setUp() throws Exception {
        super.setUp();
        context=getInstrumentation().getTargetContext();
        assertEquals("app.xsave.featurecheck",context.getPackageName());
        Jobs.closeForTests();context.deleteDatabase("xsave-history.db");
        context.getSharedPreferences("jobs",0).edit().clear().commit();
    }
    private Jobs.Job job(String id,String title,String state,long created){
        Jobs.Job j=new Jobs.Job();j.id=id;j.url="https://x.com/i/status/"+created;
        j.title=title;j.state=state;j.created=created;j.message=state.equals("done")?"已保存 1 个视频 · 1080 × 1350":"测试任务";return j;
    }
    public void testLegacyMigrationAndRestart() throws Exception {
        JSONObject old=new JSONObject().put("id","legacy-1").put("url","https://x.com/i/status/123")
            .put("state","done").put("created",1234).put("message","已保存 1 个视频")
            .put("uris",new JSONArray().put("content://media/external/video/media/99"))
            .put("names",new JSONArray().put("old.mp4"));
        context.getSharedPreferences("jobs",0).edit().putString("list",new JSONArray().put(old).toString()).commit();
        Jobs.Job migrated=Jobs.find(context,"legacy-1");
        assertNotNull(migrated);assertEquals("old.mp4",migrated.names.get(0));
        assertEquals("",migrated.title);assertEquals(0,migrated.finished);
        assertEquals("content://media/external/video/media/99",migrated.uris.get(0));
        Jobs.closeForTests();
        assertEquals(1,Jobs.historyCount(context,0,""));
        assertTrue(context.getSharedPreferences("jobs",0).contains("list"));
    }
    public void testVersionOneHistoryMigratesImageTypesWithoutLosingFiles() throws Exception {
        android.database.sqlite.SQLiteDatabase db=context.openOrCreateDatabase("xsave-history.db",0,null);
        db.execSQL("CREATE TABLE jobs (id TEXT PRIMARY KEY,url TEXT NOT NULL,state TEXT NOT NULL,created INTEGER NOT NULL,title TEXT NOT NULL,json TEXT NOT NULL)");
        Jobs.Job photo=job("old-photo","图片","done",1);photo.url="https://xhslink.com/o/fixture";photo.mediaType="images";
        photo.uris.add("content://media/external/images/media/99");photo.names.add("001.jpg");
        Jobs.Job video=job("old-video","视频","done",2);JSONObject videoJson=video.json();videoJson.remove("mediaType");
        for(Jobs.Job j:new Jobs.Job[]{photo,video})db.execSQL("INSERT INTO jobs VALUES (?,?,?,?,?,?)",new Object[]{j.id,j.url,j.state,j.created,j.title,j==photo?j.json().toString():videoJson.toString()});
        db.setVersion(1);db.close();
        assertEquals(1,Jobs.historyCount(context,0,"",3,2));
        assertEquals(1,Jobs.historyCount(context,0,"",1,1));
        assertEquals("001.jpg",Jobs.find(context,photo.id).names.get(0));
        assertEquals(photo.uris.get(0),Jobs.find(context,photo.id).uris.get(0));
        Jobs.closeForTests();assertEquals(2,Jobs.historyCount(context,0,""));
    }
    public void testCombinedPlatformTypeSearchAndPaging() throws Exception {
        for(int i=0;i<25;i++){
            Jobs.Job photo=job("photo-"+i,"Gallery "+i,"done",i+1);
            photo.url="https://xhslink.com/o/image"+i;photo.mediaType="images";Jobs.save(context,photo);
        }
        Jobs.Job video=job("xhs-video","Gallery video","failed",30);video.url="https://www.xiaohongshu.com/explore/0123456789abcdef01234567";Jobs.save(context,video);
        Jobs.Job youtube=job("youtube","Tube","done",31);youtube.url="https://youtu.be/AbCd_12-xyz";Jobs.save(context,youtube);
        Jobs.Job legacy=job("legacy-x","Tweet","done",32);legacy.url="http://mobile.twitter.com/user/status/12345";Jobs.save(context,legacy);
        Jobs.Job spoof=job("spoof","Fake","done",33);spoof.url="https://x.com.evil/i/status/12345";Jobs.save(context,spoof);
        assertEquals(25,Jobs.historyCount(context,1,"Gallery",3,2));
        assertEquals(20,Jobs.history(context,1,"Gallery",20,3,2).size());
        assertEquals(25,Jobs.history(context,1,"Gallery",40,3,2).size());
        assertEquals(1,Jobs.historyCount(context,2,"Gallery",3,1));
        assertEquals(0,Jobs.historyCount(context,1,"",3,1));
        assertEquals(1,Jobs.historyCount(context,0,"",2,1));
        assertEquals(1,Jobs.historyCount(context,0,"",1,1));
        assertEquals(0,Jobs.historyCount(context,0,"",1,2));
        assertEquals(29,Jobs.historyCount(context,0,""));
    }
    public void testMoreThan100HistoryRowsAndPaging(){
        for(int i=1;i<=135;i++)Jobs.save(context,job("row-"+i,"视频 "+i,"done",i));
        Jobs.closeForTests();
        assertEquals(135,Jobs.historyCount(context,0,""));
        assertEquals(20,Jobs.history(context,0,"",20).size());
        assertEquals(40,Jobs.history(context,0,"",40).size());
        assertEquals("row-135",Jobs.history(context,0,"",20).get(0).id);
        assertNotNull(Jobs.find(context,"row-1"));
    }
    public void testFilteringLiteralSearchAndActiveTasks(){
        Jobs.save(context,job("done","机器人 100%_课程","done",3));
        Jobs.save(context,job("failed","机器人基础","failed",2));
        Jobs.save(context,job("active","机器人基础","running",4));
        Jobs.Job update=job("engine","更新","done",5);update.url="__update__";Jobs.save(context,update);
        assertEquals(2,Jobs.historyCount(context,0,"机器人"));
        assertEquals(1,Jobs.historyCount(context,1,"机器人"));
        assertEquals(1,Jobs.historyCount(context,2,""));
        assertEquals(1,Jobs.historyCount(context,0,"%_"));
        assertEquals(0,Jobs.historyCount(context,0,"' OR 1=1 --"));
        assertTrue(Jobs.hasActive(context,"https://x.com/i/status/4"));
        assertNull(Jobs.newJob(context,"https://x.com/i/status/4"));
    }
    public void testInterruptedRecoveryPreservesMetadata(){
        Jobs.Job j=job("interrupted","保留封面标题","running",1);
        j.author="作者";j.thumbnail="https://pbs.twimg.com/test.jpg";j.videoCount=2;Jobs.save(context,j);
        Jobs.recover(context);Jobs.closeForTests();
        Jobs.Job saved=Jobs.find(context,j.id);
        assertEquals("paused",saved.state);assertEquals(j.title,saved.title);
        assertEquals(j.thumbnail,saved.thumbnail);assertEquals(2,saved.videoCount);assertEquals(0,saved.finished);
    }
    public void testSystemPausePreservesQualityAndProgress() throws Exception {
        Jobs.Job running=job("background-running","后台任务","running",1);
        running.progress=42;running.selection.put("v","high");
        running.uris.add("content://media/external/video/media/42");Jobs.save(context,running);
        Jobs.save(context,job("background-queued","排队任务","queued",2));
        Jobs.save(context,job("background-choice","待选画质","choosing",3));
        Jobs.save(context,job("background-done","已完成","done",4));
        assertEquals(2,Jobs.pauseActive(context,"系统时限已到，可继续").size());
        Jobs.closeForTests();Jobs.Job restored=Jobs.find(context,running.id);
        assertEquals("paused",restored.state);assertEquals(42,restored.progress);
        assertEquals("high",restored.selection.getString("v"));assertEquals(1,restored.uris.size());
        assertEquals("choosing",Jobs.find(context,"background-choice").state);
        assertEquals("done",Jobs.find(context,"background-done").state);
        assertTrue(Jobs.pauseActive(context,"不同原因").isEmpty());
        assertEquals("系统时限已到，可继续",Jobs.find(context,running.id).message);
    }
    public void testBackgroundNotificationsAndDeletion() throws Exception {
        DownloadNotifications.createChannel(context);
        Jobs.Job a=job("notify-a","后台任务 A","running",1),b=job("notify-b","后台任务 B","paused",2);
        a.progress=35;Jobs.save(context,a);Jobs.save(context,b);
        android.app.Notification active=DownloadNotifications.progress(context,a);
        assertTrue((active.flags & android.app.Notification.FLAG_ONGOING_EVENT)!=0);
        assertEquals(35,active.extras.getInt(android.app.Notification.EXTRA_PROGRESS));
        assertEquals("暂停",active.actions[0].title);
        android.app.Notification paused=DownloadNotifications.result(context,b);
        assertEquals("继续",paused.actions[0].title);
        assertFalse(active.actions[0].actionIntent.equals(paused.actions[0].actionIntent));
        assertFalse(DownloadNotifications.command(context,a,"resume").equals(paused.actions[0].actionIntent));
        DownloadNotifications.showResult(context,b);
        android.os.SystemClock.sleep(200);
        boolean found=false;
        for(android.service.notification.StatusBarNotification n:context.getSystemService(android.app.NotificationManager.class).getActiveNotifications())
            if(b.id.equals(n.getTag()))found=true;
        assertTrue(found);Jobs.delete(context,b.id);
        android.os.SystemClock.sleep(200);
        for(android.service.notification.StatusBarNotification n:context.getSystemService(android.app.NotificationManager.class).getActiveNotifications())
            assertFalse(b.id.equals(n.getTag()));
        a.state="choosing";assertEquals("选择画质",DownloadNotifications.result(context,a).actions[0].title);
    }
    public void testBackgroundSettingsEntry() throws Exception {
        Activity activity=getInstrumentation().startActivitySync(new Intent(context,MainActivity.class).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK));
        getInstrumentation().waitForIdleSync();
        getInstrumentation().runOnMainSync(()->{
            assertNotNull(findText(activity.getWindow().getDecorView(),"后台下载设置"));
            assertNotNull(findText(activity.getWindow().getDecorView(),BackgroundSettings.status(context)));
            activity.finish();
        });
    }
    public void testPlaylistMetadataAndThumbnailValidation() throws Exception {
        JSONObject first=new JSONObject().put("title","测试标题").put("uploader","测试作者")
            .put("formats",new JSONArray()).put("thumbnail","https://pbs.twimg.com/preview.jpg");
        JSONObject second=new JSONObject().put("formats",new JSONArray()).put("title","另一个视频");
        JSONObject playlist=new JSONObject().put("entries",new JSONArray().put(JSONObject.NULL).put(first).put(second));
        VideoMetadata result=VideoMetadata.parse(playlist);
        assertEquals(2,result.count);assertEquals("测试标题",result.title);assertEquals("测试作者",result.author);
        assertEquals("https://pbs.twimg.com/preview.jpg",result.thumbnail);
        for(String value:new String[]{"http://pbs.twimg.com/a.jpg","https://pbs.twimg.com.evil/a",
            "https://user@pbs.twimg.com/a","file:///a.jpg","https://127.0.0.1/a"})
            assertEquals("",VideoMetadata.safeThumbnail(value));
    }
    public void testCoverFromVideoAndPersistentCache() throws Exception {
        File video=new File(context.getCacheDir(),"sample.mp4");
        try(InputStream in=getInstrumentation().getContext().getAssets().open("sample.mp4");OutputStream out=new FileOutputStream(video)){
            byte[] b=new byte[65536];int n;while((n=in.read(b))!=-1)out.write(b,0,n);
        }
        String id="cover-"+System.nanoTime();
        Covers.fromVideo(context,id,video);
        File cover=Covers.file(context,id);assertTrue("Expected local video screenshot",cover.isFile());
        Bitmap image=BitmapFactory.decodeFile(cover.getAbsolutePath());
        assertNotNull(image);assertTrue(image.getWidth()<=480);assertTrue(image.getHeight()<=480);
        assertTrue(cover.length()>1000);
        video.delete();assertTrue(cover.isFile());
    }
    public void testHistoryScreenSearchAndNavigation() throws Exception {
        Jobs.save(context,job("ui-done","机器人教程","done",1734000000000L));
        Jobs.save(context,job("ui-failed","风景片段","failed",1734000010000L));
        File sample=new File(context.getCacheDir(),"ui-sample.mp4");
        try(InputStream in=getInstrumentation().getContext().getAssets().open("sample.mp4");OutputStream out=new FileOutputStream(sample)){
            byte[] bytes=new byte[65536];int n;while((n=in.read(bytes))!=-1)out.write(bytes,0,n);
        }
        Covers.fromVideo(context,"ui-done",sample);
        Activity activity=getInstrumentation().startActivitySync(new Intent(context,MainActivity.class).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK));
        getInstrumentation().waitForIdleSync();
        getInstrumentation().runOnMainSync(()->{
            TextView history=findText(activity.getWindow().getDecorView(),"下载历史  →");assertNotNull(history);history.performClick();
        });
        getInstrumentation().waitForIdleSync();
        getInstrumentation().runOnMainSync(()->{
            assertNotNull(findText(activity.getWindow().getDecorView(),"机器人教程"));
            assertNotNull(findText(activity.getWindow().getDecorView(),"风景片段"));
            EditText search=activity.findViewById(R.id.history_search);assertNotNull(search);search.setText("机器人");
        });
        android.os.SystemClock.sleep(1000);
        getInstrumentation().waitForIdleSync();
        Bitmap screenshot=getInstrumentation().getUiAutomation().takeScreenshot();
        assertNotNull(screenshot);
        try(OutputStream out=new FileOutputStream(new File(context.getFilesDir(),"history-screen.png"))){
            screenshot.compress(Bitmap.CompressFormat.PNG,100,out);
        }
        getInstrumentation().runOnMainSync(()->{
            assertNotNull(findText(activity.getWindow().getDecorView(),"机器人教程"));
            assertNull(findText(activity.getWindow().getDecorView(),"风景片段"));
            activity.onBackPressed();assertNotNull(activity.findViewById(R.id.tweet_input));activity.finish();
        });
    }
    public void testFallbackPrivacySwitchAndPluginLoading() throws Exception {
        context.getSharedPreferences("privacy",0).edit().clear().commit();
        assertFalse(FxFallback.enabled(context));
        assertFalse(VxFallback.enabled(context));
        Activity activity=getInstrumentation().startActivitySync(new Intent(context,MainActivity.class).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK));
        getInstrumentation().waitForIdleSync();
        getInstrumentation().runOnMainSync(()->{
            Switch toggle=findSwitch(activity.getWindow().getDecorView(),"备用解析（FxTwitter）");
            assertNotNull(toggle);assertFalse(toggle.isChecked());toggle.setChecked(true);
            assertTrue(FxFallback.enabled(context));toggle.setChecked(false);
            assertFalse(FxFallback.enabled(context));
            Switch vx=findSwitch(activity.getWindow().getDecorView(),"备用解析（VxTwitter）");
            assertNotNull(vx);assertFalse(vx.isChecked());vx.setChecked(true);
            assertTrue(VxFallback.enabled(context));assertFalse(FxFallback.enabled(context));
            vx.setChecked(false);assertFalse(VxFallback.enabled(context));activity.finish();
        });
        File plugins=FxFallback.install(context);
        assertTrue(new File(plugins,"xsave/yt_dlp_plugins/extractor/xsave_fx.py").isFile());
        assertTrue(new File(VxFallback.install(context),"xsave/yt_dlp_plugins/extractor/xsave_vx.py").isFile());
        com.yausername.youtubedl_android.YoutubeDL engine=com.yausername.youtubedl_android.YoutubeDL.getInstance();
        engine.init(context);
        com.yausername.youtubedl_android.YoutubeDLRequest request=new com.yausername.youtubedl_android.YoutubeDLRequest(Collections.emptyList());
        request.addOption("--ignore-config");request.addOption("--plugin-dirs",plugins.getAbsolutePath());
        File fixture=new File(context.getCacheDir(),"plugin-fixture.json");
        JSONObject video=new JSONObject().put("id","fixture").put("title","Plugin fixture")
            .put("url","https://video.twimg.com/fixture.mp4").put("ext","mp4");
        java.nio.file.Files.write(fixture.toPath(),new JSONArray().put(video).toString().getBytes(java.nio.charset.StandardCharsets.UTF_8));
        // --list-extractors lists built-ins before plugins are loaded. A simulated
        // info-file download exercises actual plugin discovery without networking.
        request.addOption("--load-info-json",fixture.getAbsolutePath());
        request.addOption("--simulate");request.addOption("--verbose");
        com.yausername.youtubedl_android.YoutubeDLResponse response=engine.execute(request,"plugin-check",null);
        String output=response.getOut();
        java.nio.file.Files.write(new File(context.getFilesDir(),"plugin-check.log").toPath(),
            (output+"\nSTDERR\n"+response.getErr()).getBytes(java.nio.charset.StandardCharsets.UTF_8));
        assertTrue("Android Python must discover the shipped plugin: "+response.getErr(),response.getErr().contains("XSaveFxIE"));
    }
    public void testDownloadMetadataRetainsAllPlaylistEntries() throws Exception {
        JSONObject first=new JSONObject().put("id","1").put("formats",new JSONArray());
        JSONObject second=new JSONObject().put("id","2").put("formats",new JSONArray());
        JSONObject playlist=new JSONObject().put("entries",new JSONArray().put(first)
            .put(new JSONObject().put("entries",new JSONArray().put(second))));
        JSONArray flat=VideoMetadata.downloadInfo(playlist);
        assertEquals(2,flat.length());assertEquals("1",flat.getJSONObject(0).getString("id"));
        assertEquals("2",flat.getJSONObject(1).getString("id"));
        assertEquals(1,VideoMetadata.downloadInfo(first).length());
        try {
            VideoMetadata.downloadInfo(new JSONObject().put("entries",new JSONArray().put(JSONObject.NULL)));
            fail("Incomplete entries must not silently disappear");
        } catch(JSONException expected) {}
    }
    private Switch findSwitch(View view,String description){
        if(view instanceof Switch && description.contentEquals(view.getContentDescription()))return (Switch)view;
        if(view instanceof ViewGroup)for(int i=0;i<((ViewGroup)view).getChildCount();i++){
            Switch found=findSwitch(((ViewGroup)view).getChildAt(i),description);if(found!=null)return found;
        }
        return null;
    }
    private TextView findText(View view,String text){
        if(view instanceof TextView && text.contentEquals(((TextView)view).getText()))return (TextView)view;
        if(view instanceof ViewGroup)for(int i=0;i<((ViewGroup)view).getChildCount();i++){
            TextView found=findText(((ViewGroup)view).getChildAt(i),text);if(found!=null)return found;
        }
        return null;
    }
}

