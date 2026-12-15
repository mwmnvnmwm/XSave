package app.xsave;

import java.io.IOException;
import java.util.Arrays;
import org.junit.Test;
import static org.junit.Assert.*;

public class DownloadErrorsTest {
    @Test public void fallback404DoesNotProveDeletionAndVxHasItsOwnAttemptLabel(){
        assertTrue(DownloadErrors.friendly("HTTP Error 404: Not Found").contains("不一定已删除"));
        assertTrue(DownloadErrors.attempt(3,"解析",new IOException("Unavailable")).contains("VxTwitter"));
    }
    @Test public void xiaohongshuLinkFailuresDoNotHideTransportOrStorageErrors(){
        for(String message:new String[]{"Unable to extract initial state","Unsupported URL: https://www.xiaohongshu.com/login","HTTP Error 403"})
            assertTrue(DownloadErrors.xiaohongshuLinkError(message));
        for(String message:new String[]{"certificate verify failed","No space left on device","Connection timed out"})
            assertFalse(DownloadErrors.xiaohongshuLinkError(message));
    }
    @Test public void pageAndPackageAreNotLoginEvidence(){
        for(String message:new String[]{"Unable to download webpage", "site-packages/yt_dlp/extractor/twitter.py",
            "Storage provider unavailable","Failed to resolve metadata object","Twitter Spaces unavailable",
            "Invalid page response in package extractor"}){
            assertEquals(message,DownloadErrors.Kind.UNKNOWN,DownloadErrors.classify(message));
        }
    }
    @Test public void networkTracebackIsNotMisreadAsAuthentication(){
        assertEquals(DownloadErrors.Kind.NETWORK,DownloadErrors.classify(
            "File /site-packages/yt_dlp/extractor/common.py: Unable to download webpage: connection timed out"));
    }
    @Test public void identifiesOnlyExplicitLoginOrVisibilityErrors(){
        for(String message:new String[]{"Login required", "Please log in to access this tweet",
            "This account is protected. Only logged-in followers can access it",
            "This video is age-restricted"}){
            assertEquals(message,DownloadErrors.Kind.LOGIN_REQUIRED,DownloadErrors.classify(message));
        }
        assertEquals(DownloadErrors.Kind.AUTH_API,DownloadErrors.classify("Could not authenticate you"));
        assertEquals(DownloadErrors.Kind.FORBIDDEN,DownloadErrors.classify("HTTP Error 403: Forbidden"));
    }
    @Test public void distinguishesRateLimitStorageAndMissingVideo(){
        assertEquals(DownloadErrors.Kind.RATE_LIMIT,DownloadErrors.classify("HTTP Error 429: Too Many Requests"));
        assertEquals(DownloadErrors.Kind.STORAGE,DownloadErrors.classify("OSError: [Errno 28] No space left on device"));
        assertEquals(DownloadErrors.Kind.NO_VIDEO,DownloadErrors.classify("No video could be found in this Tweet"));
        assertEquals(DownloadErrors.Kind.NOT_FOUND,DownloadErrors.classify("HTTP Error 404: Not Found"));
    }
    @Test public void retainsBothAttemptsButClassifiesTheFinalCause(){
        Exception first=new IOException("Could not authenticate you");
        Exception last=new IOException("HTTP Error 429: Too Many Requests");
        DownloadErrors.AttemptsFailed failure=new DownloadErrors.AttemptsFailed(last,Arrays.asList(
            DownloadErrors.attempt(0,"解析",first),DownloadErrors.attempt(1,"解析",last)));
        assertTrue(failure.details.contains(first.getMessage()));
        assertTrue(failure.details.contains(last.getMessage()));
        assertEquals(DownloadErrors.Kind.RATE_LIMIT,DownloadErrors.classify(failure.getMessage()));
        assertFalse(DownloadErrors.friendly(failure.getMessage()).contains("登录"));
    }
    @Test public void nullAndGenericMessagesDoNotInventLoginRequirements(){
        assertEquals(DownloadErrors.Kind.UNKNOWN,DownloadErrors.classify(null));
        assertEquals(DownloadErrors.Kind.UNKNOWN,DownloadErrors.classify("Something went wrong"));
        assertFalse(DownloadErrors.friendly("Unable to download webpage").contains("登录"));
    }
}

