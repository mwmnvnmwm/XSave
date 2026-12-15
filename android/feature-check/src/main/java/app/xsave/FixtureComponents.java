package app.xsave;

import android.app.*;
import android.content.Intent;
import org.json.*;

/** Test APK only: replace remote metadata with a local throttled HTTP fixture.
 * The real DownloadService, native downloader, notifications and controls still run.
 * Neither this factory nor the fixture endpoint is included in the release APK. */
public final class FixtureComponents extends AppComponentFactory {
    public static volatile JSONObject metadata;
    public static volatile DownloadService instance;
    @Override public Service instantiateService(ClassLoader loader,String name,Intent intent)
            throws InstantiationException,IllegalAccessException,ClassNotFoundException {
        if(name.equals(DownloadService.class.getName()) && metadata!=null) {
            instance=new FixtureDownloadService();return instance;
        }
        return super.instantiateService(loader,name,intent);
    }
    public static final class FixtureDownloadService extends DownloadService {
        @Override protected JSONObject fetchMetadata(String url,int attempt,String processId) throws Exception {
            return new JSONObject(metadata.toString());
        }
    }
}
