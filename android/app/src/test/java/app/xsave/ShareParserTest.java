package app.xsave;
import org.junit.Test;
import static org.junit.Assert.*;
public class ShareParserTest {
    @Test public void youtubeLinksAreCanonicalSingleVideos(){
        String expected="https://www.youtube.com/watch?v=AbCd_12-xyz";
        for(String link:new String[]{"https://youtu.be/AbCd_12-xyz?si=tracking",
            "https://www.youtube.com/watch?v=AbCd_12-xyz&list=abc&index=2",
            "https://m.youtube.com/shorts/AbCd_12-xyz",
            "https://youtube.com/embed/AbCd_12-xyz","https://youtube.com/live/AbCd_12-xyz"})
            assertEquals(expected,ShareParser.parse("分享 ["+link+"]"));
        assertEquals("AbCd_12-xyz",ShareParser.videoId(expected));
        assertTrue(ShareParser.isYoutube(expected));
        assertEquals(1,ShareParser.providerCount(expected));
        assertEquals(3,ShareParser.providerCount("https://x.com/i/status/123456"));
    }
    @Test public void rejectsYoutubeSpoofsAndPlaylists(){
        for(String link:new String[]{"https://youtube.com.evil/watch?v=AbCd_12-xyz",
            "https://user@youtube.com/watch?v=AbCd_12-xyz","https://youtube.com/playlist?list=abc",
            "https://youtube.com/watch?v=AbCd_12-xyz&v=11111111111","https://youtu.be/too-short",
            "https://youtu.be/AbCd_12-xyz/more","https://youtube.com/watch?v=../../secret"})
            assertNull(link,ShareParser.parse(link));
    }
    @Test public void acceptsSharedTextAndRemovesTracking(){
        assertEquals("https://x.com/i/status/123456", ShareParser.parse("好视频 https://x.com/person/status/123456?s=20&t=abc"));
    }
    @Test public void acceptsLegacyAndVideoSuffix(){
        assertEquals("https://x.com/i/status/999",ShareParser.parse("https://mobile.twitter.com/hello/status/999/video/2"));
        assertEquals("https://x.com/i/status/888",ShareParser.parse("https://twitter.com/i/web/status/888。"));
    }
    @Test public void allowsCanonicalAndUpperCaseHost(){
        assertEquals("https://x.com/i/status/42",ShareParser.parse("(https://X.COM/i/status/42)."));
    }
    @Test public void ignoresOtherLinksButFindsTweet(){
        assertEquals("https://x.com/i/status/42",ShareParser.parse("https://example.com/test https://x.com/user/status/42"));
    }
    @Test public void rejectsSpoofingAndNonPosts(){
        for(String s:new String[]{"https://x.com.evil.test/user/status/12","https://x.com@evil.test/user/status/12",
            "https://evil.test@x.com/user/status/12","https://x.com:443/user/status/12","https://x.com/user",
            "https://x.com/user/status/notanumber","file:///x.com/user/status/12","https://t.co/abc",
            "https://x.com/user/status/12/anything","--exec rm", ""}) assertNull(s,ShareParser.parse(s));
        assertNull(ShareParser.parse(null));
        assertNull(ShareParser.parse("x".repeat(32769)));
    }
}

