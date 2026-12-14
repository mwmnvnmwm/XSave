package app.xsave;
import org.junit.Test;
import java.util.List;
import static org.junit.Assert.*;
public class DownloadPolicyTest {
    @Test public void preservesMaximumQualityAndAllVideos(){
        List<String> a=DownloadPolicy.arguments();
        assertEquals("bestvideo*+bestaudio/best",a.get(a.indexOf("--format")+1));
        assertEquals("res,fps,br",a.get(a.indexOf("--format-sort")+1));
        assertTrue(a.contains("--format-sort-force"));
        assertTrue(a.contains("--yes-playlist"));
        assertTrue(a.contains("--abort-on-unavailable-fragments"));
        assertFalse(a.contains("--recode-video"));
        assertFalse(a.toString().contains("height<="));
    }
}


