package app.xsave;

import android.content.Context;
import android.media.MediaMetadataRetriever;
import android.test.InstrumentationTestCase;
import android.test.InstrumentationTestRunner;
import com.yausername.youtubedl_android.*;
import com.yausername.ffmpeg.FFmpeg;
import java.io.*;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.util.*;
import org.json.JSONObject;

/** Explicit network smoke test for a developer-controlled emulator; not shipped. */
public final class NetworkTest extends InstrumentationTestCase {
    public void testReportedTweetFallbackDownload() throws Exception {
        Context context=getInstrumentation().getTargetContext();
        assertEquals("app.xsave.featurecheck",context.getPackageName());
        android.os.Bundle args=((InstrumentationTestRunner)getInstrumentation()).getArguments();
        String proxy=args.getString("proxy","");
        String tweetId=args.getString("tweetId","");
        String youtubeId=args.getString("youtubeId","");
        boolean youtube=!youtubeId.isEmpty();
        boolean xhs="true".equals(args.getString("xiaohongshu"));
        String shareUrl="";
        if(xhs) {
            JSONObject input=new JSONObject(new String(Files.readAllBytes(new File(context.getFilesDir(),"xhs-input.json").toPath()),StandardCharsets.UTF_8));
            shareUrl=ShareParser.parse(input.getString("url"));assertTrue(ShareParser.isXiaohongshu(shareUrl));
        } else {
            assertTrue("Supply a valid youtubeId or tweetId",youtube?youtubeId.matches("[A-Za-z0-9_-]{11}"):tweetId.matches("[0-9]{5,25}"));
            assertFalse("Supply -e proxy for this explicit network test",proxy.isEmpty());
        }
        YoutubeDL engine=YoutubeDL.getInstance();engine.init(context);FFmpeg.getInstance().init(context);
        File folder=new File(context.getCacheDir(),"network-"+System.nanoTime());assertTrue(folder.mkdirs());
        YoutubeDLRequest resolve=new YoutubeDLRequest(xhs?shareUrl:youtube?"https://www.youtube.com/watch?v="+youtubeId:"xsave-fx:"+tweetId);
        resolve.addOption("--ignore-config");
        if(youtube || xhs)resolve.addOption("--no-playlist");
        else resolve.addOption("--plugin-dirs",FxFallback.install(context).getAbsolutePath());
        resolve.addOption("--proxy",proxy);resolve.addOption("--socket-timeout","25");
        resolve.addOption("--skip-download");resolve.addOption("--dump-single-json");
        JSONObject result=new JSONObject(engine.execute(resolve,"native-resolve",null).getOut());
        VideoMetadata metadata=VideoMetadata.parse(result);
        assertEquals(1,metadata.count);assertFalse(metadata.thumbnail.isEmpty());
        org.json.JSONArray all=VideoMetadata.downloadInfo(result),groups=Quality.choices(all);
        org.json.JSONObject selection=new org.json.JSONObject();
        for(int i=0;i<groups.length();i++){
            org.json.JSONObject g=groups.getJSONObject(i);org.json.JSONArray formats=g.getJSONArray("formats");
            int index="lowest".equals(args.getString("quality"))?formats.length()-1:0;
            selection.put(g.getString("id"),formats.getJSONObject(index).getString("id"));
        }
        org.json.JSONArray chosen=Quality.selected(all,selection);assertNotNull(chosen);
        File info=new File(folder,"resolved.json");
        Files.write(info.toPath(),chosen.toString().getBytes(StandardCharsets.UTF_8));
        YoutubeDLRequest download=new YoutubeDLRequest(Collections.emptyList());
        download.addCommands(DownloadPolicy.arguments());download.addOption("--proxy",proxy);
        if(args.containsKey("seconds")) {
            int seconds=Integer.parseInt(args.getString("seconds"));assertTrue(seconds>0 && seconds<=30);
            download.addOption("--download-sections","*0-"+seconds);
        }
        download.addOption("--load-info-json",info.getAbsolutePath());
        download.addOption("-o",new File(folder,"%(id)s.%(format_id)s.%(ext)s").getAbsolutePath());
        File completed=new File(folder,"completed.txt");
        download.addCommands(Arrays.asList("--print-to-file","after_move:%(filepath)s",completed.getAbsolutePath()));
        engine.execute(download,"native-download",null);
        List<String> files=Files.readAllLines(completed.toPath(),StandardCharsets.UTF_8);
        assertEquals(1,files.size());File video=new File(files.get(0));assertTrue(video.length()>0);
        Files.write(new File(context.getFilesDir(),"network-result.json").toPath(),
            new JSONObject().put("file",video.getAbsolutePath()).put("bytes",video.length())
                .put("metadata",result.optString("id")).put("selection",selection).put("options",groups).toString().getBytes(StandardCharsets.UTF_8));
        MediaMetadataRetriever reader=new MediaMetadataRetriever();
        try {
            reader.setDataSource(video.getAbsolutePath());
            if(args.containsKey("width"))assertEquals(args.getString("width"),reader.extractMetadata(MediaMetadataRetriever.METADATA_KEY_VIDEO_WIDTH));
            if(args.containsKey("height"))assertEquals(args.getString("height"),reader.extractMetadata(MediaMetadataRetriever.METADATA_KEY_VIDEO_HEIGHT));
            assertEquals("yes",reader.extractMetadata(MediaMetadataRetriever.METADATA_KEY_HAS_AUDIO));
        } finally {reader.release();}
        Covers.fromVideo(context,"network-cover",video);
        assertTrue(Covers.file(context,"network-cover").isFile());
    }
}
