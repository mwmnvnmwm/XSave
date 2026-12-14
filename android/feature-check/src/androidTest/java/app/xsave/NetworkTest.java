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
        assertTrue("Supply -e tweetId with a public tweet you may download",tweetId.matches("[0-9]{5,25}"));
        assertFalse("Supply -e proxy for this explicit network test",proxy.isEmpty());
        YoutubeDL engine=YoutubeDL.getInstance();engine.init(context);FFmpeg.getInstance().init(context);
        File folder=new File(context.getCacheDir(),"network-"+System.nanoTime());assertTrue(folder.mkdirs());
        YoutubeDLRequest resolve=new YoutubeDLRequest("xsave-fx:"+tweetId);
        resolve.addOption("--ignore-config");resolve.addOption("--plugin-dirs",FxFallback.install(context).getAbsolutePath());
        resolve.addOption("--proxy",proxy);resolve.addOption("--socket-timeout","25");
        resolve.addOption("--skip-download");resolve.addOption("--dump-single-json");
        JSONObject result=new JSONObject(engine.execute(resolve,"native-resolve",null).getOut());
        VideoMetadata metadata=VideoMetadata.parse(result);
        assertEquals(1,metadata.count);assertFalse(metadata.thumbnail.isEmpty());
        File info=new File(folder,"resolved.json");
        Files.write(info.toPath(),VideoMetadata.downloadInfo(result).toString().getBytes(StandardCharsets.UTF_8));
        YoutubeDLRequest download=new YoutubeDLRequest(Collections.emptyList());
        download.addCommands(DownloadPolicy.arguments());download.addOption("--proxy",proxy);
        download.addOption("--load-info-json",info.getAbsolutePath());
        download.addOption("-o",new File(folder,"%(id)s.%(ext)s").getAbsolutePath());
        File completed=new File(folder,"completed.txt");
        download.addCommands(Arrays.asList("--print-to-file","after_move:%(filepath)s",completed.getAbsolutePath()));
        engine.execute(download,"native-download",null);
        List<String> files=Files.readAllLines(completed.toPath(),StandardCharsets.UTF_8);
        assertEquals(1,files.size());File video=new File(files.get(0));assertTrue(video.length()>0);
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
