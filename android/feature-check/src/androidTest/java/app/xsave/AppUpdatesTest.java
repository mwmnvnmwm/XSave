package app.xsave;

import android.test.InstrumentationTestCase;
import android.net.Uri;
import org.json.*;
import java.io.FileNotFoundException;

public final class AppUpdatesTest extends InstrumentationTestCase {
    private JSONObject release(String version,String abi) throws Exception {
        String tag="android-v"+version,name="XSave-"+version+"-"+abi+".apk";
        JSONObject asset=new JSONObject().put("name",name).put("state","uploaded").put("size",123)
            .put("digest","sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa").put("browser_download_url",AppUpdates.BASE+tag+"/"+name);
        return new JSONObject().put("tag_name",tag).put("assets",new JSONArray().put(asset));
    }
    public void testPlatformAbiAndStableReleaseSelection() throws Exception {
        JSONObject windows=release("99.0.0","arm64-v8a").put("tag_name","v99.0.0");
        JSONObject preview=release("9.0.0","arm64-v8a").put("prerelease",true);
        JSONObject unsigned=release("8.0.0","arm64-v8a");unsigned.getJSONArray("assets").getJSONObject(0).remove("digest");
        JSONObject wrongHost=release("7.0.0","arm64-v8a");wrongHost.getJSONArray("assets").getJSONObject(0).put("browser_download_url","https://example.com/app.apk");
        JSONArray rows=new JSONArray().put(windows).put(preview).put(unsigned).put(wrongHost)
            .put(release("6.0.0","x86_64")).put(release("1.10.0","arm64-v8a")).put(release("1.9.0","arm64-v8a"));
        assertEquals("1.10.0",AppUpdates.choose(rows,"1.7.0",new String[]{"arm64-v8a","armeabi-v7a"}).getString("version"));
        assertNull(AppUpdates.choose(rows,"1.10.0",new String[]{"arm64-v8a"}));
    }
    public void testProviderRejectsOtherPathsAndWriteAccess() throws Exception {
        UpdateApkProvider provider=new UpdateApkProvider();
        try{provider.openFile(Uri.parse("content://app.xsave.updates/private"),"r");fail();}catch(FileNotFoundException expected){}
        try{provider.openFile(Uri.parse("content://app.xsave.updates/update.apk"),"w");fail();}catch(FileNotFoundException expected){}
    }
}
