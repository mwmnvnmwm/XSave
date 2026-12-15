package app.xsave;
import org.junit.Test;
import static org.junit.Assert.*;
public class ShareParserTest {
    @Test public void xiaohongshuSharesKeepSignedTokens(){
        String id="0123456789abcdef01234567";
        String raw="https://www.xiaohongshu.com/discovery/item/"+id+"?source=webshare&xhsshare=pc_web&xsec_token=Ab+C%2Fde=&xsec_source=pc_share";
        String expected="https://www.xiaohongshu.com/explore/"+id+"?xsec_token=Ab+C%2Fde=&xsec_source=pc_share";
        for(String link:new String[]{raw,raw.replace("https://www.","https\\://www\\.")})
            assertEquals(expected,ShareParser.parse("62 【测试视频 - 作者 | 小红书】 😆 code 😆 “"+link+"”"));
        assertEquals(id,ShareParser.videoId(expected));assertEquals("XiaoHongShu_",ShareParser.filePrefix(expected));
        assertTrue(ShareParser.isXiaohongshu(expected));assertEquals(1,ShareParser.providerCount(expected));
        assertEquals(expected.split("\\?")[0],ShareParser.parse("https://xiaohongshu.com/explore/"+id));
    }
    @Test public void xiaohongshuShortLinksAreAccepted(){
        for(String path:new String[]{"m/AbCd123","a/XyZ123","o/aBc12","AbCd123"})
            assertEquals("https://xhslink.com/"+path,ShareParser.parse("分享 http://xhslink.com/"+path+"，"));
        assertEquals(1,ShareParser.providerCount("https://xhslink.com/a/AbCd123"));
        assertEquals("AbCd123",ShareParser.videoId("https://xhslink.com/a/AbCd123?xsec_token=abc"));
    }
    @Test public void rejectsXiaohongshuSpoofsProfilesAndDuplicateTokens(){
        for(String link:new String[]{"https://xiaohongshu.com.evil/explore/0123456789abcdef01234567",
            "https://user@www.xiaohongshu.com/explore/0123456789abcdef01234567",
            "https://www.xiaohongshu.com:443/explore/0123456789abcdef01234567",
            "https://www.xiaohongshu.com/user/profile/0123456789abcdef01234567",
            "https://www.xiaohongshu.com/explore/short",
            "https://www.xiaohongshu.com/explore/0123456789abcdef01234567?xsec_token=a&xsec_token=b",
            "https://xhslink.com.evil/a/123","https://xhslink.com/a/b/c"})assertNull(link,ShareParser.parse(link));
    }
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

