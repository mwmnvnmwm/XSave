package app.xsave;

import android.Manifest;
import android.app.*;
import android.content.*;
import android.content.pm.PackageManager;
import android.content.res.ColorStateList;
import android.graphics.Color;
import android.graphics.Typeface;
import android.graphics.drawable.GradientDrawable;
import android.net.Uri;
import android.os.*;
import android.view.*;
import android.widget.*;
import java.util.List;
import java.util.Date;
import java.util.Locale;
import java.text.SimpleDateFormat;
import android.text.Editable;
import android.text.TextWatcher;

public final class MainActivity extends Activity {
    private static final int INK=0xFF182E27, GREEN=0xFF166B50, MUTED=0xFF68766F, BG=0xFFF5F5EF;
    private final Handler handler=new Handler(Looper.getMainLooper());
    private EditText input;
    private AlertDialog qualityDialog;
    private final java.util.Set<String> prompted=new java.util.HashSet<>();
    private LinearLayout history;
    private String rendered="";
    private boolean historyMode=false;
    private int historyFilter=0,historyPlatform=0,historyType=0,historyLimit=20;
    private String historySearch="",draft="";
    private TextView historyCount;
    private TextView backgroundStatus;
    private Button loadMore;
    private final Runnable searchRefresh=()->{rendered="";renderJobs();};
    private final Runnable refresh=new Runnable() {
        @Override public void run() { renderJobs(); handler.postDelayed(this,800); }
    };
    @Override public void onCreate(Bundle state) {
        super.onCreate(state);
        if(!DownloadService.alive) Jobs.recover(this);
        if(state!=null){
            historyMode=state.getBoolean("historyMode");historyFilter=state.getInt("historyFilter");
            historyLimit=state.getInt("historyLimit",20);historySearch=state.getString("historySearch","");
            historyPlatform=state.getInt("historyPlatform",0);historyType=state.getInt("historyType",0);
            draft=state.getString("draft","");
        }
        buildUi();
        if(state==null) consume(getIntent());
    }
    @Override protected void onResume() {
        super.onResume();
        if(backgroundStatus!=null)backgroundStatus.setText(BackgroundSettings.status(this));
        handler.post(refresh);AppUpdates.resume(this);
    }
    @Override protected void onPause() { AppUpdates.pause(this);handler.removeCallbacks(refresh); handler.removeCallbacks(searchRefresh); super.onPause(); }
    @Override protected void onNewIntent(Intent intent) { super.onNewIntent(intent); setIntent(intent); consume(intent); }

    @Override protected void onSaveInstanceState(Bundle state){
        super.onSaveInstanceState(state);
        state.putBoolean("historyMode",historyMode);state.putInt("historyFilter",historyFilter);
        state.putInt("historyLimit",historyLimit);state.putString("historySearch",historySearch);
        state.putInt("historyPlatform",historyPlatform);state.putInt("historyType",historyType);
        state.putString("draft",historyMode?draft:input.getText().toString());
    }
    @Override public void onBackPressed(){if(historyMode)showHome();else super.onBackPressed();}
    private void showHome(){historyMode=false;rendered="";buildUi();renderJobs();}
    private void showHistory(){
        draft=input.getText().toString();
        getSystemService(android.view.inputmethod.InputMethodManager.class)
            .hideSoftInputFromWindow(input.getWindowToken(),0);
        historyMode=true;historyLimit=20;rendered="";buildUi();renderJobs();
    }
    private void buildUi() {
        if(historyMode){buildHistoryUi();return;}
        ScrollView scroll=new ScrollView(this); scroll.setFillViewport(true); scroll.setBackgroundColor(BG);
        LinearLayout page=column(); page.setPadding(dp(24),dp(18),dp(24),dp(32)); scroll.addView(page);
        scroll.setOnApplyWindowInsetsListener((v,insets)->{
            if(Build.VERSION.SDK_INT>=30) {
                android.graphics.Insets bars=insets.getInsets(WindowInsets.Type.systemBars()|WindowInsets.Type.ime());
                scroll.setPadding(bars.left,bars.top,bars.right,bars.bottom);
            } else {
                scroll.setPadding(insets.getSystemWindowInsetLeft(),insets.getSystemWindowInsetTop(),
                    insets.getSystemWindowInsetRight(),insets.getSystemWindowInsetBottom());
            }
            return insets;
        });
        LinearLayout nav=row();nav.setGravity(Gravity.CENTER_VERTICAL);
        TextView brand=text("↓   XSave",24,INK,true);
        nav.addView(brand,new LinearLayout.LayoutParams(0,-2,1));
        TextView historyLink=text("下载历史",14,GREEN,true);historyLink.setPadding(dp(10),dp(12),0,dp(12));
        historyLink.setOnClickListener(v->showHistory());nav.addView(historyLink);page.addView(nav);
        TextView eyebrow=text("随手收藏  /  原画质保存",12,MUTED,false); margin(page,eyebrow,7,26);
        TextView hero=text("看到喜欢的，\n分享就存好。",32,INK,true); hero.setLineSpacing(dp(4),1); page.addView(hero);
        TextView desc=text("粘贴 X、YouTube 或小红书的分享链接。视频先选画质；小红书图文帖会按顺序逐张保存图片。",15,MUTED,false);
        desc.setLineSpacing(dp(4),1); margin(page,desc,13,20);

        LinearLayout entry=card(); page.addView(entry);
        LinearLayout entryHeader=row();entryHeader.setGravity(Gravity.CENTER_VERTICAL);
        TextView pill=text("●  视频自选画质 · 图文批量保存",12,GREEN,true);
        entryHeader.addView(pill,new LinearLayout.LayoutParams(0,-2,1));
        Button clear=button("清除",false);clear.setContentDescription("清除链接输入框");
        LinearLayout.LayoutParams clearLayout=new LinearLayout.LayoutParams(dp(64),dp(48));clearLayout.leftMargin=dp(8);
        entryHeader.addView(clear,clearLayout);entry.addView(entryHeader);
        clear.setOnClickListener(v->{draft="";input.getText().clear();input.requestFocus();});
        input=new EditText(this); input.setId(R.id.tweet_input); input.setHint("粘贴 X / YouTube 链接或小红书整段分享文字");
        input.setText(draft); input.setTextColor(INK); input.setTextSize(15); input.setSingleLine(false); input.setMaxLines(3);
        input.setInputType(android.text.InputType.TYPE_CLASS_TEXT|android.text.InputType.TYPE_TEXT_VARIATION_URI);
        input.setPadding(dp(13),dp(14),dp(13),dp(14)); input.setBackground(shape(0xFFF2F5F1,12));
        margin(entry,input,16,12);
        LinearLayout controls=row();
        Button paste=button("粘贴",false); controls.addView(paste,new LinearLayout.LayoutParams(dp(82),dp(50)));
        paste.setOnClickListener(v->{
            ClipboardManager cm=getSystemService(ClipboardManager.class);
            if(cm.hasPrimaryClip() && cm.getPrimaryClip()!=null) input.setText(cm.getPrimaryClip().getItemAt(0).coerceToText(this));
            else toast("剪贴板没有内容");
        });
        Button download=button("解析链接   ↓",true);
        LinearLayout.LayoutParams dl=new LinearLayout.LayoutParams(0,dp(50),1); dl.leftMargin=dp(10); controls.addView(download,dl);
        download.setOnClickListener(v->enqueue(input.getText().toString(),null));
        entry.addView(controls);

        LinearLayout settings=row(); settings.setGravity(Gravity.CENTER_VERTICAL);
        TextView auto=text("分享后自动解析",14,INK,true);
        settings.addView(auto,new LinearLayout.LayoutParams(0,dp(54),1)); auto.setGravity(Gravity.CENTER_VERTICAL);
        Switch toggle=new Switch(this); toggle.setContentDescription("分享后自动解析");
        toggle.setChecked(getPreferences(0).getBoolean("auto",true));
        toggle.setOnCheckedChangeListener((button,checked)->getPreferences(0).edit().putBoolean("auto",checked).apply());
        settings.addView(toggle); margin(page,settings,8,4);
        LinearLayout fallbackRow=row();fallbackRow.setGravity(Gravity.CENTER_VERTICAL);
        TextView fallbackLabel=text("备用解析（FxTwitter）",14,INK,true);
        fallbackRow.addView(fallbackLabel,new LinearLayout.LayoutParams(0,dp(54),1));
        fallbackLabel.setGravity(Gravity.CENTER_VERTICAL);
        Switch fallbackToggle=new Switch(this);fallbackToggle.setContentDescription("备用解析（FxTwitter）");
        fallbackToggle.setChecked(FxFallback.enabled(this));
        fallbackToggle.setOnCheckedChangeListener((button,checked)->FxFallback.setEnabled(this,checked));
        fallbackRow.addView(fallbackToggle);page.addView(fallbackRow);
        TextView privacy=text("默认关闭。启用后，X 解析失败时会将推文编号发送给第三方 FxTwitter；对方也能看到请求 IP。视频仍从 X 的 CDN 下载，无需提供 X 账号。",12,MUTED,false);
        privacy.setLineSpacing(dp(3),1);margin(page,privacy,0,14);
        LinearLayout vxRow=row();vxRow.setGravity(Gravity.CENTER_VERTICAL);
        TextView vxLabel=text("备用解析（VxTwitter）",14,INK,true);vxLabel.setGravity(Gravity.CENTER_VERTICAL);
        vxRow.addView(vxLabel,new LinearLayout.LayoutParams(0,dp(54),1));
        Switch vxToggle=new Switch(this);vxToggle.setContentDescription("备用解析（VxTwitter）");
        vxToggle.setChecked(VxFallback.enabled(this));
        vxToggle.setOnCheckedChangeListener((button,checked)->VxFallback.setEnabled(this,checked));
        vxRow.addView(vxToggle);page.addView(vxRow);
        TextView vxPrivacy=text("独立开关，默认关闭。启用后，前面的可用接口均失败时，将推文编号发送给 api.vxtwitter.com，对方可见请求 IP；不发送账号、Cookie 或历史。视频仍来自 X CDN。通常只返回一个格式，画质列表会明确标注。",12,MUTED,false);
        vxPrivacy.setLineSpacing(dp(3),1);margin(page,vxPrivacy,0,14);
        TextView folder=text("保存位置 · 视频 Movies/XSave · 图片 Pictures/XSave",12,MUTED,false); page.addView(folder);

        LinearLayout background=card();margin(page,background,16,0);
        background.addView(text("后台下载",16,INK,true));
        margin(background,text("开始下载后可切换应用或锁屏，通知栏可暂停和继续。",13,MUTED,false),7,8);
        backgroundStatus=text(BackgroundSettings.status(this),12,MUTED,false);background.addView(backgroundStatus);
        Button backgroundButton=button("后台下载设置",false);margin(background,backgroundButton,12,0);
        backgroundButton.setOnClickListener(v->BackgroundSettings.show(this));

        LinearLayout titleRow=row(); titleRow.setGravity(Gravity.CENTER_VERTICAL);
        TextView heading=text("最近任务",20,INK,true);
        titleRow.addView(heading,new LinearLayout.LayoutParams(0,dp(52),1)); heading.setGravity(Gravity.CENTER_VERTICAL);
        TextView local=text("下载历史  →",14,GREEN,true);
        local.setPadding(dp(8),dp(14),0,dp(14));local.setOnClickListener(v->showHistory());titleRow.addView(local);
        margin(page,titleRow,20,4);
        history=column(); page.addView(history);
        Button appUpdate=button("软件更新 · "+AppUpdates.current(this),false);margin(page,appUpdate,20,8);appUpdate.setOnClickListener(v->AppUpdates.show(this));
        Button update=button("更新解析引擎",false); margin(page,update,20,8);
        update.setOnClickListener(v->enqueue(DownloadService.UPDATE,null));
        TextView note=text("平台接口变化导致下载失败时，可更新引擎后重试。\n请确保手机网络能够访问对应视频平台。",12,MUTED,false);
        note.setLineSpacing(dp(3),1); page.addView(note);
        TextView about=text("使用说明与开源信息",12,GREEN,true); about.setPadding(0,dp(18),0,dp(12));
        about.setOnClickListener(v->new AlertDialog.Builder(this).setTitle("XSave "+AppUpdates.current(this))
            .setMessage("使用方法\n在 X、YouTube 或小红书 中点分享 → 更多应用 → XSave。也支持 Shorts 短视频链接。小红书可在帖子中复制链接，再将整段分享文字粘贴到首页，无需手动删除标题或表情。小红书图文帖会按顺序逐张保存图片，不生成 ZIP；视频封面不会当作图集。\n\n同一推文的多个视频会全部下载。YouTube 仅下载分享的单个视频，不下载整个播放列表。画质按分辨率、帧率、码率选择，不重新压缩。\n\n支持 Android 10 及以上。当前不导入登录凭据，不支持私密推文和直播。\n\n默认直接连接对应视频平台。分别开启 FxTwitter / VxTwitter 备用解析后，X 解析失败时会向对应第三方发送推文编号，对方可见请求 IP；视频仍从 X 的 CDN 下载。可在首页随时关闭，关闭后不发起新的备用解析请求。第三方服务可能暂时不可用或缺少部分格式，最高画质以实际返回的格式为准。\n\n无自建服务器、广告或统计。更新引擎时连接 GitHub。请仅保存你有权下载的内容。\n\n开源组件：yt-dlp、youtubedl-android、FFmpeg。应用源码与许可证随安装包提供，详见项目 THIRD_PARTY.md。")
            .setPositiveButton("知道了",null).show());
        page.addView(about);
        setContentView(scroll);
    }
    private void consume(Intent intent) {
        String task=intent.getStringExtra("task");
        if(task!=null) {
            setIntent(new Intent(this,MainActivity.class));
            prompted.remove(task);
            if(historyMode)showHome();
            renderJobs();return;
        }
        String shared=null;
        if(Intent.ACTION_SEND.equals(intent.getAction())) {
            CharSequence cs=intent.getCharSequenceExtra(Intent.EXTRA_TEXT);
            if(cs!=null) shared=cs.toString();
        } else if(Intent.ACTION_VIEW.equals(intent.getAction())) shared=intent.getDataString();
        if(shared==null) return;
        if(historyMode)showHome();
        input.setText(shared);
        // Clear the consumed share so rotation / returning from a notification cannot re-enqueue it.
        setIntent(new Intent(this,MainActivity.class));
        if(getPreferences(0).getBoolean("auto",true)) enqueue(shared,null);
    }
    private void enqueue(String text,String retry) {
        String url=DownloadService.UPDATE.equals(text)?text:ShareParser.parse(text);
        if(url==null) { toast("请分享或粘贴 X / YouTube / 小红书 的完整帖子链接"); return; }
        if(retry==null && Jobs.hasActive(this,url)){toast("这条任务已在下载队列中");return;}
        Intent service=new Intent(this,DownloadService.class).putExtra("url",url);
        if(retry!=null) service.putExtra("retry",retry);
        try {
            startForegroundService(service);
            toast(DownloadService.UPDATE.equals(url)?"已开始检查引擎更新":retry==null?"正在解析可用画质":"已加入下载队列");
            if(Build.VERSION.SDK_INT>=33 && checkSelfPermission(Manifest.permission.POST_NOTIFICATIONS)!=PackageManager.PERMISSION_GRANTED
                && !getPreferences(0).getBoolean("notificationAsked",false)) {
                getPreferences(0).edit().putBoolean("notificationAsked",true).apply();
                requestPermissions(new String[]{Manifest.permission.POST_NOTIFICATIONS},10);
            }
            if(retry!=null && !DownloadService.UPDATE.equals(url) && !getPreferences(0).getBoolean("backgroundExplained",false)) {
                getPreferences(0).edit().putBoolean("backgroundExplained",true).apply();
                handler.post(()->{if(!isFinishing() && !isDestroyed())BackgroundSettings.show(this);});
            }
        } catch(Exception e) { toast("无法启动下载，请打开 XSave 后重试，并检查后台下载设置"); }
    }
    private void buildHistoryUi(){
        ScrollView scroll=new ScrollView(this);scroll.setFillViewport(true);scroll.setBackgroundColor(BG);
        LinearLayout page=column();page.setPadding(dp(24),dp(18),dp(24),dp(30));scroll.addView(page);
        scroll.setOnApplyWindowInsetsListener((v,insets)->{
            if(Build.VERSION.SDK_INT>=30){
                android.graphics.Insets b=insets.getInsets(WindowInsets.Type.systemBars()|WindowInsets.Type.ime());
                scroll.setPadding(b.left,b.top,b.right,b.bottom);
            }else scroll.setPadding(insets.getSystemWindowInsetLeft(),insets.getSystemWindowInsetTop(),
                insets.getSystemWindowInsetRight(),insets.getSystemWindowInsetBottom());
            return insets;
        });
        TextView back=text("←  返回下载",15,GREEN,true);back.setPadding(0,dp(10),0,dp(18));
        back.setOnClickListener(v->showHome());page.addView(back);
        page.addView(text("下载历史",28,INK,true));
        margin(page,text("按时间查看已结束的任务，重启后依然保留。",13,MUTED,false),8,14);
        EditText search=new EditText(this);search.setId(R.id.history_search);
        search.setSingleLine(true);search.setTextSize(14);search.setHint("搜索标题、作者或帖子编号");
        search.setPadding(dp(12),dp(12),dp(12),dp(12));search.setBackground(shape(Color.WHITE,12));
        search.setText(historySearch);margin(page,search,0,12);
        search.addTextChangedListener(new TextWatcher(){
            public void beforeTextChanged(CharSequence s,int start,int count,int after){}
            public void onTextChanged(CharSequence s,int start,int before,int count){
                historySearch=s.toString();historyLimit=20;
                handler.removeCallbacks(searchRefresh);handler.postDelayed(searchRefresh,300);
            }
            public void afterTextChanged(Editable s){}
        });
        Spinner filter=new Spinner(this);
        ArrayAdapter<String> choices=new ArrayAdapter<>(this,android.R.layout.simple_spinner_item,
            new String[]{"全部记录","已完成","未完成 / 已取消"});
        choices.setDropDownViewResource(android.R.layout.simple_spinner_dropdown_item);
        filter.setAdapter(choices);filter.setSelection(historyFilter);
        filter.setOnItemSelectedListener(new android.widget.AdapterView.OnItemSelectedListener(){
            public void onItemSelected(android.widget.AdapterView<?> p,View v,int position,long id){
                if(historyFilter!=position){historyFilter=position;historyLimit=20;rendered="";renderJobs();}
            }
            public void onNothingSelected(android.widget.AdapterView<?> p){}
        });
        page.addView(filter,new LinearLayout.LayoutParams(-1,dp(48)));
        LinearLayout categories=row();
        Spinner platform=new Spinner(this);platform.setId(R.id.history_platform);platform.setContentDescription("按平台筛选下载历史");
        ArrayAdapter<String> platforms=new ArrayAdapter<>(this,android.R.layout.simple_spinner_item,new String[]{"全部平台","X / Twitter","YouTube","小红书"});
        platforms.setDropDownViewResource(android.R.layout.simple_spinner_dropdown_item);platform.setAdapter(platforms);platform.setSelection(historyPlatform);
        platform.setOnItemSelectedListener(new AdapterView.OnItemSelectedListener(){
            public void onItemSelected(AdapterView<?> p,View v,int position,long id){
                if(historyPlatform!=position){historyPlatform=position;historyLimit=20;rendered="";renderJobs();}
            }
            public void onNothingSelected(AdapterView<?> p){}
        });
        categories.addView(platform,new LinearLayout.LayoutParams(0,dp(48),1));
        Spinner type=new Spinner(this);type.setId(R.id.history_type);type.setContentDescription("按类型筛选下载历史");
        ArrayAdapter<String> types=new ArrayAdapter<>(this,android.R.layout.simple_spinner_item,new String[]{"全部类型","视频","图片"});
        types.setDropDownViewResource(android.R.layout.simple_spinner_dropdown_item);type.setAdapter(types);type.setSelection(historyType);
        type.setOnItemSelectedListener(new AdapterView.OnItemSelectedListener(){
            public void onItemSelected(AdapterView<?> p,View v,int position,long id){
                if(historyType!=position){historyType=position;historyLimit=20;rendered="";renderJobs();}
            }
            public void onNothingSelected(AdapterView<?> p){}
        });
        categories.addView(type,new LinearLayout.LayoutParams(0,dp(48),1));page.addView(categories);
        historyCount=text("",12,MUTED,false);margin(page,historyCount,4,14);
        history=column();page.addView(history);
        loadMore=button("加载更多",false);loadMore.setOnClickListener(v->{historyLimit+=20;rendered="";renderJobs();});
        margin(page,loadMore,8,12);setContentView(scroll);
    }
    private void renderJobs() {
        List<Jobs.Job> jobs=historyMode?Jobs.history(this,historyFilter,historySearch,historyLimit,historyPlatform,historyType):Jobs.recent(this);
        int total=historyMode?Jobs.historyCount(this,historyFilter,historySearch,historyPlatform,historyType):jobs.size();
        StringBuilder key=new StringBuilder(historyMode+"|"+historyFilter+"|"+historyPlatform+"|"+historyType+"|"+historySearch+"|"+historyLimit+"|"+total);
        for(Jobs.Job j:jobs){
            key.append(j.json());
            if(!DownloadService.UPDATE.equals(j.url))key.append(Covers.file(this,j.id).lastModified());
        }
        maybeChoose(jobs);
        if(key.toString().equals(rendered) && history.getChildCount()>0)return;
        rendered=key.toString();history.removeAllViews();
        if(historyMode){
            historyCount.setText("共 "+total+" 条 · 已显示 "+jobs.size()+" 条");
            loadMore.setVisibility(jobs.size()<total?View.VISIBLE:View.GONE);
        }
        if(jobs.isEmpty()){
            LinearLayout empty=card();empty.addView(text(historyMode?"没有符合条件的历史记录":"还没有下载任务",16,INK,true));
            margin(empty,text(historyMode?"完成、失败或取消的下载都会保存在这里。":"从 X、YouTube 或小红书 分享视频，即可开始。",13,MUTED,false),8,0);
            history.addView(empty);return;
        }
        SimpleDateFormat date=new SimpleDateFormat("yyyy-MM-dd HH:mm",Locale.getDefault());
        for(Jobs.Job job:jobs){
            LinearLayout c=card();margin(history,c,0,12);
            boolean update=DownloadService.UPDATE.equals(job.url);
            String title=update?"解析引擎更新":job.title.isEmpty()?"视频 "+ShareParser.videoId(job.url):job.title;
            LinearLayout top=row();
            if(!update){
                FrameLayout preview=new FrameLayout(this);preview.setBackground(shape(0xFFE5ECE4,12));preview.setClipToOutline(true);
                TextView placeholder=text("封面",12,MUTED,false);placeholder.setGravity(Gravity.CENTER);
                preview.addView(placeholder,new FrameLayout.LayoutParams(-1,-1));
                ImageView cover=new ImageView(this);cover.setScaleType(ImageView.ScaleType.CENTER_CROP);
                cover.setContentDescription(title+"的封面");preview.addView(cover,new FrameLayout.LayoutParams(-1,-1));
                LinearLayout.LayoutParams thumb=new LinearLayout.LayoutParams(dp(96),dp(80));thumb.rightMargin=dp(12);top.addView(preview,thumb);
                Covers.bind(this,job,cover);
                if(!job.uris.isEmpty())preview.setOnClickListener(v->openVideos(job));
            }
            LinearLayout summary=column();top.addView(summary,new LinearLayout.LayoutParams(0,-2,1));
            TextView heading=text(title,14,INK,true);heading.setMaxLines(3);heading.setEllipsize(android.text.TextUtils.TruncateAt.END);
            summary.addView(heading);
            if(!job.author.isEmpty())margin(summary,text(job.author,12,MUTED,false),5,0);
            if(job.videoCount>1)margin(summary,text(job.videoCount+(job.mediaType.equals("images")?" 张图片":" 个视频"),12,GREEN,true),4,0);
            c.addView(top);
            int color=job.state.equals("failed")?0xFFAA4937:GREEN;
            TextView status=text(job.message,14,color,false);status.setLineSpacing(dp(3),1);margin(c,status,10,5);
            String stamp="开始 "+date.format(new Date(job.created));
            if(job.finished>0)stamp+="\n结束 "+date.format(new Date(job.finished));
            margin(c,text(stamp,11,MUTED,false),0,4);
            if(job.active()){
                ProgressBar progress=new ProgressBar(this,null,android.R.attr.progressBarStyleHorizontal);
                progress.setProgressTintList(ColorStateList.valueOf(GREEN));progress.setIndeterminateTintList(ColorStateList.valueOf(GREEN));
                progress.setIndeterminate(job.progress<0);progress.setProgress(Math.max(0,job.progress));margin(c,progress,4,6);
            }
            LinearLayout actions=row();
            if(job.active())addAction(actions,"暂停",()->controlTask(job,"pause"));
            else if(job.state.equals("paused"))addAction(actions,"继续",()->{prompted.remove(job.id);enqueue(job.url,job.id);});
            else if(job.state.equals("choosing")){
                addAction(actions,"选择画质",()->chooseQuality(job.id));
                addAction(actions,"取消",()->{Jobs.Job current=Jobs.find(this,job.id);if(current!=null && current.state.equals("choosing")){current.state="cancelled";current.message="已取消";current.finished=System.currentTimeMillis();Jobs.save(this,current);DownloadNotifications.clearResult(this,job.id);renderJobs();}});
            }
            else if(!job.state.equals("done"))addAction(actions,"重试",()->enqueue(job.url,job.id));
            addAction(actions,"删除",()->new AlertDialog.Builder(this).setTitle("删除任务")
                .setMessage("删除此任务的记录和未完成缓存？已保存的图片和视频会保留。")
                .setNegativeButton("保留",null).setPositiveButton("删除",(d,w)->controlTask(job,"delete")).show());
            if(!job.uris.isEmpty())addAction(actions,job.mediaType.equals("images")?"查看图片":"查看视频",()->openVideos(job));
            if(!update)addAction(actions,"原链接",()->{
                // Prefer a web browser to avoid sending this link back to our own share activity.
                Intent web=new Intent(Intent.ACTION_VIEW,Uri.parse(job.url)).addCategory(Intent.CATEGORY_BROWSABLE);
                Intent browser=new Intent(Intent.ACTION_MAIN).addCategory(Intent.CATEGORY_APP_BROWSER);
                web.setSelector(browser);
                try{startActivity(web);}catch(Exception e){
                    getSystemService(ClipboardManager.class).setPrimaryClip(ClipData.newPlainText("帖子链接",job.url));toast("已复制原链接");
                }
            });
            c.addView(actions);
            if(!job.detail.isEmpty()){
                LinearLayout details=row();
                addAction(details,"失败详情",()->new AlertDialog.Builder(this).setTitle("下载详情")
                    .setMessage(job.detail).setPositiveButton("关闭",null).setNeutralButton("复制",(d,w)->{
                        getSystemService(ClipboardManager.class).setPrimaryClip(ClipData.newPlainText("下载详情",job.detail));toast("已复制");
                    }).show());
                c.addView(details);
            }
        }
    }
    private void controlTask(Jobs.Job job,String action){
        try{
            Jobs.Job current=Jobs.find(this,job.id);if(current==null)return;
            if(current.active() && DownloadService.alive)startService(new Intent(this,DownloadService.class).putExtra(action,job.id));
            else if(action.equals("delete")){Jobs.delete(this,job.id);prompted.remove(job.id);renderJobs();}
            else {current.state="paused";current.message="已暂停，可继续";current.finished=0;Jobs.save(this,current);renderJobs();}
        }catch(Exception e){toast("操作失败，请稍后重试");}
    }
    private void maybeChoose(List<Jobs.Job> jobs){
        if(qualityDialog!=null || isFinishing())return;
        for(Jobs.Job job:jobs)if(job.state.equals("choosing") && prompted.add(job.id)){
            handler.post(()->chooseQuality(job.id));break;
        }
    }
    private void chooseQuality(String id){
        Jobs.Job job=Jobs.find(this,id);
        if(job==null || !job.state.equals("choosing") || qualityDialog!=null || isFinishing())return;
        prompted.add(id);
        try{
            ScrollView scroll=new ScrollView(this);LinearLayout page=column();page.setPadding(dp(20),dp(12),dp(20),dp(12));scroll.addView(page);
            page.addView(text("全部可用视频画质，默认最高画质。大小为估算；需要时自动合并音轨。",13,MUTED,false));
            java.util.List<RadioGroup> selectors=new java.util.ArrayList<>();
            for(int i=0;i<job.options.length();i++){
                org.json.JSONObject group=job.options.getJSONObject(i);margin(page,text(group.getString("title"),15,INK,true),18,8);
                RadioGroup radios=new RadioGroup(this);org.json.JSONArray formats=group.getJSONArray("formats");
                for(int j=0;j<formats.length();j++){
                    RadioButton radio=new RadioButton(this);radio.setId(View.generateViewId());radio.setText(formats.getJSONObject(j).getString("label"));radio.setTextSize(13);radio.setPadding(0,dp(7),0,dp(7));radios.addView(radio);
                }
                radios.check(radios.getChildAt(0).getId());selectors.add(radios);page.addView(radios);
            }
            qualityDialog=new AlertDialog.Builder(this).setTitle("选择下载画质").setView(scroll).setNegativeButton("稍后选择",null)
                .setPositiveButton("下载所选画质",(dialog,which)->{
                    try{
                        Jobs.Job current=Jobs.find(this,id);if(current==null || !current.state.equals("choosing"))return;
                        org.json.JSONObject selected=new org.json.JSONObject();
                        for(int i=0;i<selectors.size();i++){
                            RadioGroup radios=selectors.get(i);int index=radios.indexOfChild(radios.findViewById(radios.getCheckedRadioButtonId()));
                            org.json.JSONObject group=job.options.getJSONObject(i);
                            selected.put(group.getString("id"),group.getJSONArray("formats").getJSONObject(index).getString("id"));
                        }
                        if(!Quality.valid(current.options,selected)){toast("画质列表已变化，请重新选择");return;}
                        current.selection=selected;Jobs.save(this,current);prompted.remove(id);enqueue(current.url,id);
                    }catch(Exception e){toast("无法保存画质选择，请重试");}
                }).create();
            qualityDialog.setOnDismissListener(dialog->qualityDialog=null);qualityDialog.show();
        }catch(Exception e){toast("无法显示画质列表，请重新解析");}
    }
    @Override protected void onDestroy(){if(qualityDialog!=null)qualityDialog.dismiss();super.onDestroy();}

    private void openVideos(Jobs.Job job){
        String mime=job.mediaType.equals("images")?"image/*":"video/*";
        if(job.uris.size()==1)openVideo(job.uris.get(0),mime);
        else new AlertDialog.Builder(this).setTitle(job.mediaType.equals("images")?"已保存的图片":"已保存的视频")
            .setItems(job.names.toArray(new String[0]),(d,which)->openVideo(job.uris.get(which),mime)).show();
    }
    private void openVideo(String uri,String mime) {
        try { startActivity(new Intent(Intent.ACTION_VIEW).setDataAndType(Uri.parse(uri),mime)
            .addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION)); }
        catch(Exception e) { toast("找不到文件或查看应用，请从相册查看 XSave 文件夹"); }
    }
    private void addAction(LinearLayout row,String label,Runnable action) {
        TextView v=text(label,13,GREEN,true); v.setGravity(Gravity.CENTER);
        v.setPadding(dp(6),0,dp(16),0); row.addView(v,new LinearLayout.LayoutParams(-2,dp(48)));
        v.setOnClickListener(w->action.run());
    }
    private LinearLayout column(){ LinearLayout l=new LinearLayout(this);l.setOrientation(LinearLayout.VERTICAL);return l; }
    private LinearLayout row(){ LinearLayout l=new LinearLayout(this);l.setOrientation(LinearLayout.HORIZONTAL);return l; }
    private LinearLayout card(){ LinearLayout l=column();l.setPadding(dp(18),dp(18),dp(18),dp(18));l.setBackground(shape(Color.WHITE,20));return l; }
    private TextView text(String s,int size,int color,boolean bold){
        TextView t=new TextView(this);t.setText(s);t.setTextSize(size);t.setTextColor(color);
        if(bold)t.setTypeface(Typeface.DEFAULT,Typeface.BOLD);return t;
    }
    private Button button(String s,boolean primary){
        Button b=new Button(this);b.setText(s);b.setAllCaps(false);b.setTextSize(14);
        b.setTextColor(primary?Color.WHITE:GREEN);b.setBackgroundTintList(null);
        b.setBackground(shape(primary?GREEN:0xFFE5ECE4,12));b.setElevation(0);return b;
    }
    private GradientDrawable shape(int color,int radius){ GradientDrawable d=new GradientDrawable();d.setColor(color);d.setCornerRadius(dp(radius));return d; }
    private void margin(LinearLayout parent,View view,int top,int bottom){
        LinearLayout.LayoutParams p=new LinearLayout.LayoutParams(-1,-2);p.topMargin=dp(top);p.bottomMargin=dp(bottom);parent.addView(view,p);
    }
    private int dp(int value){return Math.round(value*getResources().getDisplayMetrics().density);}
    private void toast(String s){Toast.makeText(this,s,Toast.LENGTH_LONG).show();}
}



