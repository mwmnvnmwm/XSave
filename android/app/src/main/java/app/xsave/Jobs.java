package app.xsave;

import android.content.ContentValues;
import android.content.Context;
import android.database.Cursor;
import android.database.sqlite.SQLiteDatabase;
import android.database.sqlite.SQLiteOpenHelper;
import org.json.JSONArray;
import org.json.JSONObject;
import java.util.ArrayList;
import java.util.List;
import java.util.UUID;

final class Jobs {
    static final class Job {
        String id, url, state="queued", message="等待下载", detail="";
        String title="", author="", thumbnail="";
        String mediaType="video";
        List<String> imageKeys=new ArrayList<>();
        int progress=-1, videoCount=0;
        JSONArray options=new JSONArray();JSONObject selection=new JSONObject();
        long created=System.currentTimeMillis(), finished=0;
        List<String> uris=new ArrayList<>(), names=new ArrayList<>();
        boolean active(){return state.equals("queued") || state.equals("running");}
        JSONObject json(){
            JSONObject o=new JSONObject();
            try {
                o.put("id",id).put("url",url).put("state",state).put("message",message)
                 .put("detail",detail).put("progress",progress).put("created",created)
                 .put("finished",finished).put("title",title).put("author",author)
                 .put("thumbnail",thumbnail).put("videoCount",videoCount)
                 .put("mediaType",mediaType).put("imageKeys",new JSONArray(imageKeys))
                 .put("options",options).put("selection",selection)
                 .put("uris",new JSONArray(uris)).put("names",new JSONArray(names));
            }catch(Exception e){throw new IllegalStateException(e);}
            return o;
        }
        static Job from(JSONObject o){
            Job j=new Job();
            j.id=o.optString("id");j.url=o.optString("url");j.state=o.optString("state","queued");
            j.message=o.optString("message");j.detail=o.optString("detail");
            j.title=o.optString("title");j.author=o.optString("author");j.thumbnail=o.optString("thumbnail");
            j.mediaType=o.optString("mediaType","video");
            JSONArray imageKeys=o.optJSONArray("imageKeys");if(imageKeys!=null)for(int i=0;i<imageKeys.length();i++)j.imageKeys.add(imageKeys.optString(i));
            j.options=o.optJSONArray("options");if(j.options==null)j.options=new JSONArray();
            j.selection=o.optJSONObject("selection");if(j.selection==null)j.selection=new JSONObject();
            j.progress=o.optInt("progress",-1);j.videoCount=o.optInt("videoCount",0);
            j.created=o.optLong("created");j.finished=o.optLong("finished",0);
            JSONArray u=o.optJSONArray("uris"),n=o.optJSONArray("names");
            if(u!=null)for(int i=0;i<u.length();i++)j.uris.add(u.optString(i));
            if(n!=null)for(int i=0;i<n.length();i++)j.names.add(n.optString(i));
            return j;
        }
    }
    private static Store store;
    private static Store store(Context c){
        if(store==null)store=new Store(c.getApplicationContext());
        return store;
    }
    private static final class Store extends SQLiteOpenHelper {
        private final Context context;
        Store(Context c){super(c,"xsave-history.db",null,2);context=c;}
        @Override public void onCreate(SQLiteDatabase db){
            db.execSQL("CREATE TABLE jobs (id TEXT PRIMARY KEY, url TEXT NOT NULL, state TEXT NOT NULL, created INTEGER NOT NULL, title TEXT NOT NULL, json TEXT NOT NULL, media_type TEXT NOT NULL DEFAULT 'video')");
            db.execSQL("CREATE INDEX jobs_created ON jobs(created DESC)");
            db.execSQL("CREATE INDEX jobs_state_url ON jobs(state,url)");
            // SQLiteOpenHelper wraps creation + migration in one transaction.
            // Retain the original preferences as a recovery copy; never silently discard them.
            String legacy=context.getSharedPreferences("jobs",0).getString("list","[]");
            try {
                JSONArray a=new JSONArray(legacy);
                for(int i=0;i<a.length();i++){
                    Job j=Job.from(a.getJSONObject(i));
                    if(j.id.isEmpty())throw new IllegalStateException("历史记录缺少任务 ID");
                    db.insertOrThrow("jobs",null,values(j));
                }
            }catch(Exception e){throw new IllegalStateException("旧版历史记录迁移失败，原记录仍然保留",e);}
        }
        @Override public void onUpgrade(SQLiteDatabase db,int oldVersion,int newVersion){
            if(oldVersion<2){
                db.execSQL("ALTER TABLE jobs ADD COLUMN media_type TEXT NOT NULL DEFAULT 'video'");
                // Rebuild the query column from existing JSON inside the upgrade transaction.
                // Older video-only records have no mediaType field and retain the video default.
                List<String> images=new ArrayList<>();
                try(Cursor cursor=db.query("jobs",new String[]{"id","json"},null,null,null,null,null)){
                    while(cursor.moveToNext()){
                        try{
                            if("images".equals(new JSONObject(cursor.getString(1)).optString("mediaType")))images.add(cursor.getString(0));
                        }catch(Exception e){throw new IllegalStateException("历史类型迁移失败，原记录仍然保留",e);}
                    }
                }
                ContentValues value=new ContentValues();value.put("media_type","images");
                for(String id:images)db.update("jobs",value,"id=?",new String[]{id});
            }
        }
    }
    private static ContentValues values(Job j){
        ContentValues v=new ContentValues();v.put("id",j.id);v.put("url",j.url);v.put("state",j.state);
        v.put("created",j.created);v.put("media_type","images".equals(j.mediaType)?"images":"video");v.put("title",j.title+" "+j.author);v.put("json",j.json().toString());return v;
    }
    private static List<Job> query(Context c,String where,String[] args,String limit){
        List<Job> jobs=new ArrayList<>();
        try(Cursor cursor=store(c).getReadableDatabase().query("jobs",new String[]{"json"},where,args,null,null,"created DESC, id DESC",limit)){
            while(cursor.moveToNext()){
                try{jobs.add(Job.from(new JSONObject(cursor.getString(0))));}
                catch(Exception e){throw new IllegalStateException("无法读取下载记录",e);}
            }
        }
        return jobs;
    }
    static synchronized List<Job> all(Context c){return query(c,null,null,null);}
    static synchronized List<Job> recent(Context c){
        // Show all active tasks, plus the six newest completed/failed tasks.
        List<Job> rows=query(c,"state IN ('queued','running','choosing')",null,null);
        rows.addAll(query(c,"state NOT IN ('queued','running','choosing')",null,"6"));return rows;
    }
    static synchronized Job find(Context c,String id){
        List<Job> rows=query(c,"id=?",new String[]{id},"1");return rows.isEmpty()?null:rows.get(0);
    }
    static synchronized boolean hasActive(Context c,String url){
        return !query(c,"url=? AND state IN ('queued','running','choosing')",new String[]{url},"1").isEmpty();
    }
    static synchronized void save(Context c,Job j){
        if(store(c).getWritableDatabase().insertWithOnConflict("jobs",null,values(j),SQLiteDatabase.CONFLICT_REPLACE)==-1)
            throw new android.database.sqlite.SQLiteException("无法保存下载记录");
    }
    static synchronized boolean saveExisting(Context c,Job job){
        if(find(c,job.id)==null)return false;
        save(c,job);return true;
    }
    static synchronized void delete(Context c,String id) throws java.io.IOException {
        TaskFiles.remove(c,id);
        store(c).getWritableDatabase().delete("jobs","id=?",new String[]{id});
        DownloadNotifications.clearResult(c,id);
    }
    static synchronized Job newJob(Context c,String url){
        if(hasActive(c,url))return null;
        Job j=new Job();j.id=UUID.randomUUID().toString();j.url=url;save(c,j);return j;
    }
    private static String where(int filter,int platform,int type){
        String s="url!='__update__' AND state NOT IN ('queued','running','choosing')";
        if(filter==1)s+=" AND state='done'";
        if(filter==2)s+=" AND state!='done'";
        String[][] hosts={
            {},
            {"x.com","www.x.com","mobile.x.com","twitter.com","www.twitter.com","mobile.twitter.com","video.twimg.com"},
            {"youtube.com","www.youtube.com","m.youtube.com","music.youtube.com","youtu.be","www.youtu.be"},
            {"xiaohongshu.com","www.xiaohongshu.com","xhslink.com","www.xhslink.com"}
        };
        if(platform<0 || platform>=hosts.length || type<0 || type>2)throw new IllegalArgumentException("Invalid history filter");
        if(platform>0){
            List<String> terms=new ArrayList<>();
            for(String host:hosts[platform])for(String scheme:new String[]{"https","http"})
                terms.add("lower(url) LIKE '"+scheme+"://"+host+"/%'");
            s+=" AND ("+String.join(" OR ",terms)+")";
        }
        if(type>0)s+=" AND media_type='"+(type==1?"video":"images")+"'";
        return s+" AND (title LIKE ? ESCAPE '\\' OR url LIKE ? ESCAPE '\\')";
    }
    private static String[] searchArgs(String search){
        String pattern="%"+search.trim().replace("\\","\\\\").replace("%","\\%").replace("_","\\_")+"%";
        return new String[]{pattern,pattern};
    }
    static synchronized List<Job> history(Context c,int filter,String search,int limit){
        return history(c,filter,search,limit,0,0);
    }
    static synchronized List<Job> history(Context c,int filter,String search,int limit,int platform,int type){
        return query(c,where(filter,platform,type),searchArgs(search),Integer.toString(Math.max(1,limit)));
    }
    static synchronized int historyCount(Context c,int filter,String search){
        return historyCount(c,filter,search,0,0);
    }
    static synchronized int historyCount(Context c,int filter,String search,int platform,int type){
        try(Cursor cursor=store(c).getReadableDatabase().rawQuery("SELECT COUNT(*) FROM jobs WHERE "+where(filter,platform,type),searchArgs(search))){
            return cursor.moveToFirst()?cursor.getInt(0):0;
        }
    }
    static synchronized void recover(Context c){
        pauseActive(c,"后台下载被系统中断，缓存已保留，可继续");
    }
    static synchronized List<Job> pauseActive(Context c,String reason){
        List<Job> active=query(c,"state IN ('queued','running')",null,null);
        for(Job j:active){
            j.state="paused";j.message=reason;j.finished=0;save(c,j);
        }
        return active;
    }
    // Used only by the isolated storage-check test application.
    static synchronized void closeForTests(){if(store!=null){store.close();store=null;}}
}

