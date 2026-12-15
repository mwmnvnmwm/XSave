package app.xsave;
import java.io.*;
import java.net.*;
import java.nio.file.Files;
import java.util.Base64;
import org.junit.*;
import org.junit.rules.TemporaryFolder;
import static org.junit.Assert.*;

public class ImageTransferTest {
    @Rule public TemporaryFolder temp=new TemporaryFolder();
    static final String URL="https://sns-webpic-qc.xhscdn.com/photo";
    static final String KEY="001-"+"a".repeat(64);
    static final byte[] PNG=Base64.getDecoder().decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAusB9Wl6dS8AAAAASUVORK5CYII=");
    static class Response extends HttpURLConnection {
        byte[] data=PNG;int code=200;long length=PNG.length;String location;
        Response() throws Exception {super(new URL(URL));}
        public int getResponseCode(){return code;}
        public long getContentLengthLong(){return length;}
        public String getHeaderField(String name){return name.equals("Location")?location:null;}
        public InputStream getInputStream(){return new ByteArrayInputStream(data);}
        public void connect(){}public void disconnect(){}public boolean usingProxy(){return false;}
    }
    @Test public void downloadsActualTypeAndReusesCompleteCache() throws Exception {
        File folder=temp.newFolder();Response response=new Response();
        File file=ImageTransfer.download(URL,folder,KEY,()->{},(n,t)->{},u->response);
        assertTrue(file.getName().endsWith(".png"));assertArrayEquals(PNG,Files.readAllBytes(file.toPath()));
        assertEquals(file,ImageTransfer.download(URL,folder,KEY,()->{},(n,t)->{},u->{fail("Cached image must not redownload");return response;}));
        assertFalse(response.getInstanceFollowRedirects());
    }
    @Test public void rejectsUnsafeUrlsAndRedirects() throws Exception {
        for(String url:new String[]{"http://127.0.0.1/a","https://evil.test/a","https://user@sns.xhscdn.com/a","https://sns.xhscdn.com:443/a","file:///tmp/a"})
            assertThrows(IOException.class,()->ImageTransfer.safeUrl(url));
        assertEquals(URL,ImageTransfer.safeUrl(URL.replace("https:","http:")));
        Response response=new Response();response.code=302;response.location="https://evil.test/a";
        File folder=temp.newFolder();int[] calls={0};
        assertThrows(IOException.class,()->ImageTransfer.download(URL,folder,KEY,()->{},(n,t)->{},u->{calls[0]++;return response;}));
        assertEquals(1,calls[0]);assertEquals(0,folder.list().length);
    }
    @Test public void rejectsHtmlAndTruncatedDownloads() throws Exception {
        Response html=new Response();html.data="<html>error page</html>".getBytes();html.length=html.data.length;
        Response shortFile=new Response();shortFile.length=PNG.length+10;
        for(Response response:new Response[]{html,shortFile}){
            File folder=temp.newFolder();
            assertThrows(IOException.class,()->ImageTransfer.download(URL,folder,KEY,()->{},(n,t)->{},u->response));
            assertEquals(0,folder.list().length);
        }
    }
    @Test public void cancellationRemovesUnfinishedFile() throws Exception {
        File folder=temp.newFolder();Response response=new Response();
        assertThrows(InterruptedIOException.class,()->ImageTransfer.download(URL,folder,KEY,()->{},(n,t)->{throw new InterruptedIOException("paused");},u->response));
        assertEquals(0,folder.list().length);
    }
    @Test public void validatesCacheKeyBeforeCreatingFiles() throws Exception {
        File folder=temp.newFolder();
        assertThrows(IOException.class,()->ImageTransfer.download(URL,folder,"../outside",()->{},(n,t)->{}));
        assertEquals(0,folder.list().length);
    }
}
