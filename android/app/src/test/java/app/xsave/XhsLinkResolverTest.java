package app.xsave;

import java.io.IOException;
import java.io.InterruptedIOException;
import java.net.URLEncoder;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.atomic.AtomicBoolean;
import org.junit.Test;
import static org.junit.Assert.*;

public class XhsLinkResolverTest {
    private static final String SHORT="https://xhslink.com/o/Test123";
    private static final String NOTE="http://www.xiaohongshu.com/discovery/item/0123456789abcdef01234567?track=remove&xsec_token=Ab+C%2Fde%3D=&xsec_source=app_share";
    private static final String EXPECTED="https://www.xiaohongshu.com/explore/0123456789abcdef01234567?xsec_token=Ab+C%2Fde%3D=&xsec_source=app_share";

    @Test public void stopsAtFirstNoteAndPreservesToken() throws Exception {
        int[] calls={0};
        assertEquals(EXPECTED,XhsLinkResolver.resolve(SHORT,()->{},(url,timeout)->{
            assertEquals(SHORT,url);assertTrue(timeout>0 && timeout<=8000);calls[0]++;return NOTE;
        }));
        assertEquals(1,calls[0]);
    }
    @Test public void unwrapsLoginOneLayerOnly() throws Exception {
        String login="https://www.xiaohongshu.com/login?redirectPath="+URLEncoder.encode(NOTE,StandardCharsets.UTF_8);
        assertEquals(EXPECTED,XhsLinkResolver.resolve(SHORT,()->{},(url,timeout)->login));
        assertEquals(EXPECTED,XhsLinkResolver.target(login.replace("%2B","+")));
        assertEquals(EXPECTED,XhsLinkResolver.target("https://www.xiaohongshu.com/login?redirectPath="+
            URLEncoder.encode(NOTE.substring(NOTE.indexOf("/discovery")),StandardCharsets.UTF_8)));
    }
    @Test public void handlesRelativeShortRedirect() throws Exception {
        assertEquals(EXPECTED,XhsLinkResolver.resolve(SHORT,()->{},(url,timeout)->url.equals(SHORT)?"/o/Next456":NOTE));
    }
    @Test public void rejectsUnsafeTargetsWithoutRequestingThem() throws Exception {
        for(String value:new String[]{"https://evil.example/a","http://127.0.0.1/", "file:///tmp/a",
            "https://xhslink.com:443/o/Test", "https://user@xhslink.com/o/Test", "https://xhslink.com.evil/o/Test",
            "https://www.xiaohongshu.com/login", "https://www.xiaohongshu.com/login?redirectPath=https%3A%2F%2Fevil.example",
            "https://www.xiaohongshu.com/login?redirectPath=%2F%2Fevil.example", "https://www.xiaohongshu.com/login?redirectPath=a&redirectPath=b",
            "https://www.xiaohongshu.com/explore/0123456789abcdef01234567?xsec_token=a&xsec_token=b"}) {
            int[] calls={0};
            assertThrows(value,IOException.class,()->XhsLinkResolver.resolve(SHORT,()->{},(url,timeout)->{calls[0]++;return value;}));
            assertEquals(1,calls[0]);
        }
    }
    @Test public void limitsRedirectsAndRejectsMissingLocation() {
        assertThrows(IOException.class,()->XhsLinkResolver.resolve(SHORT,()->{},(url,timeout)->SHORT));
        int[] calls={0};
        assertThrows(IOException.class,()->XhsLinkResolver.resolve(SHORT,()->{},(url,timeout)->"https://xhslink.com/o/Next"+(++calls[0])));
        assertEquals(4,calls[0]);
        assertThrows(IOException.class,()->XhsLinkResolver.resolve(SHORT,()->{},(url,timeout)->null));
    }
    @Test public void cancellationDiscardsLateResponse() {
        AtomicBoolean cancelled=new AtomicBoolean();
        assertThrows(InterruptedIOException.class,()->XhsLinkResolver.resolve(SHORT,()->{
            if(cancelled.get())throw new InterruptedIOException("cancelled");
        },(url,timeout)->{cancelled.set(true);return NOTE;}));
        assertThrows(InterruptedIOException.class,()->XhsLinkResolver.resolve(SHORT,()->{
            throw new InterruptedIOException("cancelled");
        },(url,timeout)->{fail("Must not request after cancellation");return NOTE;}));
    }
    @Test public void preservesTimeoutFailureAndSkipsNonShortLinks() throws Exception {
        assertThrows(java.net.SocketTimeoutException.class,()->XhsLinkResolver.resolve(SHORT,()->{},(url,timeout)->{
            throw new java.net.SocketTimeoutException("timeout");
        }));
        for(String url:new String[]{EXPECTED,"https://x.com/i/status/12345678","https://www.youtube.com/watch?v=AbCd_12-xyz"})
            assertEquals(url,XhsLinkResolver.resolve(url,()->{},(u,t)->{fail("Unexpected request");return null;}));
    }
}
