package app.xsave;
import android.content.*;
import android.app.DownloadManager;
public final class UpdateDownloadReceiver extends BroadcastReceiver {
    public void onReceive(Context context,Intent intent){
        if(!DownloadManager.ACTION_DOWNLOAD_COMPLETE.equals(intent.getAction()))return;
        if(intent.getLongExtra(DownloadManager.EXTRA_DOWNLOAD_ID,-2)!=AppUpdates.preferences(context).getLong("downloadId",-1))return;
        AppUpdates.downloadFinished(context);
    }
}
