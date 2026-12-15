package app.xsave;

import android.app.*;
import android.content.*;
import android.net.Uri;

/** One foreground progress notification, with separate actionable task results. */
final class DownloadNotifications {
    static final String CHANNEL="downloads";
    static final int PROGRESS=1, RESULT=2;
    static void createChannel(Context context) {
        context.getSystemService(NotificationManager.class).createNotificationChannel(
            new NotificationChannel(CHANNEL,"视频下载",NotificationManager.IMPORTANCE_LOW));
    }
    static Notification progress(Context context,Jobs.Job job) {
        Notification.Builder builder=base(context,job)
            .setContentText(job==null?"正在准备后台下载":job.message)
            .setOngoing(true).setCategory(Notification.CATEGORY_PROGRESS)
            .setProgress(100,job==null?0:Math.max(0,job.progress),job==null || job.progress<0);
        if(job!=null)builder.addAction(new Notification.Action.Builder(null,"暂停",
            command(context,job,"pause")).build());
        return builder.build();
    }
    static Notification result(Context context,Jobs.Job job) {
        Notification.Builder builder=base(context,job).setContentText(job.message)
            .setStyle(new Notification.BigTextStyle().bigText(job.message)).setAutoCancel(true);
        if(job.state.equals("paused") || job.state.equals("interrupted") || job.state.equals("failed"))
            builder.addAction(new Notification.Action.Builder(null,"继续",command(context,job,"resume")).build());
        else if(job.state.equals("choosing"))
            builder.addAction(new Notification.Action.Builder(null,"选择画质",open(context,job)).build());
        return builder.build();
    }
    private static Notification.Builder base(Context context,Jobs.Job job) {
        return new Notification.Builder(context,CHANNEL).setSmallIcon(R.drawable.ic_download)
            .setContentTitle(job==null || job.title.isEmpty()?"XSave · 视频下载":job.title)
            .setContentIntent(open(context,job)).setOnlyAlertOnce(true)
            .setVisibility(Notification.VISIBILITY_PRIVATE);
    }
    private static PendingIntent open(Context context,Jobs.Job job) {
        Intent intent=new Intent(context,MainActivity.class)
            .addFlags(Intent.FLAG_ACTIVITY_CLEAR_TOP|Intent.FLAG_ACTIVITY_SINGLE_TOP);
        if(job!=null)intent.setData(Uri.parse("xsave://task/"+job.id)).putExtra("task",job.id);
        return PendingIntent.getActivity(context,0,intent,PendingIntent.FLAG_UPDATE_CURRENT|PendingIntent.FLAG_IMMUTABLE);
    }
    static PendingIntent command(Context context,Jobs.Job job,String operation) {
        Intent intent=new Intent(context,DownloadService.class)
            .setData(Uri.parse("xsave://task/"+job.id+"/"+operation));
        if(operation.equals("resume"))intent.putExtra("retry",job.id).putExtra("url",job.url);
        else intent.putExtra(operation,job.id);
        return PendingIntent.getForegroundService(context,0,intent,
            PendingIntent.FLAG_UPDATE_CURRENT|PendingIntent.FLAG_IMMUTABLE);
    }
    static void showResult(Context context,Jobs.Job job) {
        try { context.getSystemService(NotificationManager.class).notify(job.id,RESULT,result(context,job)); }
        catch(SecurityException ignored) {}
    }
    static void clearResult(Context context,String id) {
        context.getSystemService(NotificationManager.class).cancel(id,RESULT);
    }
}
