package app.xsave;

import android.app.*;
import android.content.*;
import android.net.Uri;
import android.os.PowerManager;
import android.provider.Settings;

final class BackgroundSettings {
    static boolean notificationsEnabled(Context context) {
        NotificationManager manager=context.getSystemService(NotificationManager.class);
        NotificationChannel channel=manager.getNotificationChannel(DownloadNotifications.CHANNEL);
        return manager.areNotificationsEnabled() && (channel==null || channel.getImportance()!=NotificationManager.IMPORTANCE_NONE);
    }
    static boolean batteryUnrestricted(Context context) {
        return context.getSystemService(PowerManager.class).isIgnoringBatteryOptimizations(context.getPackageName());
    }
    static String status(Context context) {
        return "下载通知："+(notificationsEnabled(context)?"已开启":"未开启")
            +"  ·  电池优化："+(batteryUnrestricted(context)?"已豁免":"系统管理");
    }
    static void show(Activity activity) {
        new AlertDialog.Builder(activity).setTitle("后台下载设置")
            .setMessage(status(activity)+"\n\n选择画质并开始下载后，可以返回桌面、切换应用或锁屏。通知栏可查看进度、暂停和继续。\n\n若锁屏后下载中断，请在电池设置中将 XSave 设为“不限制”或“不优化”，并按手机系统要求允许后台运行。\n\n强行停止应用、重启手机或系统限制仍会中断下载；重新打开后可继续，未完成缓存会保留。")
            .setPositiveButton("电池设置",(dialog,which)->open(activity,new Intent(Settings.ACTION_IGNORE_BATTERY_OPTIMIZATION_SETTINGS)))
            .setNeutralButton("通知设置",(dialog,which)->open(activity,new Intent(Settings.ACTION_APP_NOTIFICATION_SETTINGS)
                .putExtra(Settings.EXTRA_APP_PACKAGE,activity.getPackageName())))
            .setNegativeButton("完成",null).show();
    }
    private static void open(Activity activity,Intent intent) {
        try { activity.startActivity(intent); }
        catch(ActivityNotFoundException | SecurityException e) {
            try { activity.startActivity(new Intent(Settings.ACTION_APPLICATION_DETAILS_SETTINGS,
                Uri.parse("package:"+activity.getPackageName()))); }
            catch(ActivityNotFoundException | SecurityException ignored) {
                android.widget.Toast.makeText(activity,"请在系统设置 → 应用 → XSave 中调整后台和通知权限",android.widget.Toast.LENGTH_LONG).show();
            }
        }
    }
}
