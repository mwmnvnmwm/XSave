from __future__ import annotations

import json
import os
import sys
import subprocess
from pathlib import Path
import threading
import time

from PySide6.QtCore import Qt, QThread, Signal, QTimer, QUrl, QSize
from PySide6.QtGui import QIcon, QPixmap, QDesktopServices, QKeySequence, QShortcut, QPainter, QColor, QFont
from PySide6.QtWidgets import (QApplication, QMainWindow, QWidget, QFrame, QLabel, QPushButton,
    QVBoxLayout, QHBoxLayout, QStackedWidget, QPlainTextEdit, QLineEdit, QCheckBox, QComboBox,
    QFileDialog, QMessageBox, QDialog, QDialogButtonBox, QProgressBar, QScrollArea,
    QSystemTrayIcon, QMenu, QInputDialog, QListWidget, QProgressDialog)

from . import VERSION
from . import updates
from .core import Store, Downloader, ACTIVE, RESOURCE_ROOT, parse_video, proxy_value, video_id

STYLE = '''
QWidget {font-family:'Microsoft YaHei UI','Segoe UI'; font-size:13px; color:#21362f;}
QMainWindow, #main {background:#f5f6f2;}
#sidebar {background:#173b30; border:0;}
#brand {color:#f4fff6; font-size:26px; font-weight:700;}
#brandSub {color:#a6c9b7; font-size:11px;}
#nav {text-align:left; padding:13px 18px; border-radius:9px; background:transparent; color:#b9d2c4; font-size:14px;}
#nav:checked {background:#2b5141; color:#ecffd6; font-weight:600;}
#nav:hover {background:#254a3d;}
#sidebarFoot {color:#a8c2b2; font-size:11px;}
#heading {font-size:26px; font-weight:700; color:#193e30;}
#subtitle {color:#728077; font-size:12px;}
#card {background:white; border:1px solid #e3e9df; border-radius:13px;}
#section {font-size:16px; font-weight:600;}
#muted {color:#78857b; font-size:12px;}
#hint {color:#67816f; font-size:11px;}
#status {color:#28694e; font-size:12px;}
#badge {background:#eaf2e1; color:#47733c; border-radius:5px; padding:4px 8px; font-size:11px;}
QPushButton {background:#eaf0e5; border:0; border-radius:7px; padding:9px 16px; color:#2b5941;}
QPushButton:hover {background:#dce9d6;}
QPushButton:disabled {color:#9da69f; background:#edf0e9;}
#primary {background:#276747; color:white; font-weight:600;}
#primary:hover {background:#1b5738;}
#link {background:transparent; padding:5px 9px; color:#357451; font-size:12px;}
#link:hover {background:#edf4e9;}
QLineEdit, QPlainTextEdit {background:#f9faf7; border:1px solid #dce4d7; border-radius:8px; padding:10px; selection-background-color:#c9e2bc;}
QLineEdit:focus, QPlainTextEdit:focus {border:1px solid #6e9b71;}
QComboBox {border:1px solid #dce4d7; border-radius:7px; padding:8px 12px; background:white; min-width:100px;}
QComboBox::drop-down {border:0; width:24px;}
QComboBox QAbstractItemView {background:white; selection-background-color:#e2eddc;}
QScrollArea {background:transparent; border:0;}
QScrollBar:vertical {background:transparent; width:8px; margin:0;}
QScrollBar::handle:vertical {background:#cbd7c6; border-radius:4px; min-height:30px;}
QScrollBar::add-line:vertical,QScrollBar::sub-line:vertical {height:0;}
QScrollBar::add-page:vertical,QScrollBar::sub-page:vertical {background:transparent;}
QCheckBox {spacing:10px;}
QCheckBox::indicator {width:17px; height:17px;}
QProgressBar {border:0; background:#eaf0e5; border-radius:3px; height:5px; max-height:5px;}
QProgressBar::chunk {background:#7aaf69; border-radius:3px;}
QDialog {background:#f6f7f3;}
QToolTip {background:#173b30; color:white; border:0; padding:7px;}
'''


def label(text='', name='', wrap=False):
    widget=QLabel(text); widget.setTextFormat(Qt.TextFormat.PlainText)
    if name:widget.setObjectName(name)
    widget.setWordWrap(wrap)
    return widget


def button(text, callback, name=''):
    widget=QPushButton(text); widget.setCursor(Qt.CursorShape.PointingHandCursor)
    if name:widget.setObjectName(name)
    widget.clicked.connect(callback)
    return widget


def app_icon():
    path=RESOURCE_ROOT/'assets/xsave.ico'
    if path.exists():return QIcon(str(path))
    pixmap=QPixmap(64,64);pixmap.fill(QColor('#1c573b'))
    painter=QPainter(pixmap);painter.setPen(QColor('#e4ffcf'));painter.setFont(QFont('Segoe UI',35,QFont.Weight.Bold))
    painter.drawText(pixmap.rect(),Qt.AlignmentFlag.AlignCenter,'↓');painter.end()
    return QIcon(pixmap)


class QueueWorker(QThread):
    changed=Signal(str)
    completed=Signal(str)
    fatal=Signal(str)

    def __init__(self, store):
        super().__init__();self.store=store
        self.downloader=Downloader(store,self.changed.emit)
        self.wake=threading.Event()

    def run(self):
        while not self.isInterruptionRequested():
            job=self.store.queued()
            if job:
                try:
                    self.downloader.run(job['id']);self.completed.emit(job['id'])
                except Exception as error:
                    self.fatal.emit(str(error));break
            else:
                self.wake.wait(0.5);self.wake.clear()

    def stop(self):
        self.requestInterruption();self.downloader.closing.set();self.downloader.cancel();self.wake.set()


class JobCard(QFrame):
    def __init__(self, job, window):
        super().__init__();self.setObjectName('card');self.window=window;self.job_id=job['id'];self.cover_path=''
        outer=QVBoxLayout(self);outer.setContentsMargins(16,14,16,12);outer.setSpacing(7)
        top=QHBoxLayout();top.setSpacing(16);outer.addLayout(top)
        self.cover=label('封面');self.cover.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.cover.setFixedSize(112,84);self.cover.setStyleSheet('background:#e9eee3;border-radius:8px;color:#8b9b86;font-size:11px;')
        top.addWidget(self.cover)
        text=QVBoxLayout();text.setSpacing(5);top.addLayout(text,1)
        self.title=label('',wrap=False);self.title.setStyleSheet('font-size:14px;font-weight:600;');text.addWidget(self.title)
        self.author=label('','muted');text.addWidget(self.author)
        self.status=label('','status',True);text.addWidget(self.status)
        self.stamp=label('','hint');text.addWidget(self.stamp)
        self.progress=QProgressBar();self.progress.setTextVisible(False);outer.addWidget(self.progress)
        bottom=QHBoxLayout();bottom.setSpacing(4);outer.addLayout(bottom)
        self.buttons={}
        for key,title,callback in [
            ('play','播放视频',lambda:window.open_video(self.job_id)),
            ('folder','打开文件夹',lambda:window.open_folder(self.job_id)),
            ('pause','暂停',lambda:window.pause(self.job_id)),
            ('resume','继续',lambda:window.resume(self.job_id)),
            ('delete','删除',lambda:window.delete_job(self.job_id)),
            ('quality','选择画质',lambda:window.choose_quality(self.job_id)),
            ('retry','重试',lambda:window.retry(self.job_id)),
            ('cancel','取消',lambda:window.cancel(self.job_id)),
            ('detail','失败详情',lambda:window.details(self.job_id)),
            ('tweet','原链接',lambda:window.open_tweet(self.job_id))]:
            b=button(title,callback,'link');bottom.addWidget(b);self.buttons[key]=b
        bottom.addStretch();self.source=label('','hint');bottom.addWidget(self.source)
        self.update_job(job)

    def update_job(self,job):
        title=job['title'].replace('\n',' ').strip() or '视频 '+video_id(job['url'])
        self.title.setText(title[:76]+('…' if len(title)>76 else ''));self.title.setToolTip(title)
        self.author.setText(job['author'] or '视频收藏');self.status.setText(job['message'])
        self.status.setStyleSheet('color:#a2543e;' if job['state'] in ('failed','interrupted') else 'color:#28694e;')
        self.stamp.setText(time.strftime('%Y-%m-%d %H:%M',time.localtime(job['created'])) + (f"  ·  {job['count']}" + (' 张图片' if job.get('media_type')=='images' else ' 个视频') if job['count']>1 else ''))
        self.source.setText(job['source'])
        active=job['state'] in ACTIVE;self.progress.setVisible(active)
        if job['progress']<0:self.progress.setRange(0,0)
        else:self.progress.setRange(0,100);self.progress.setValue(int(job['progress']))
        files=json.loads(job['files'])
        self.buttons['play'].setText('查看图片' if job.get('media_type')=='images' else '播放视频')
        self.buttons['play'].setVisible(bool(files));self.buttons['folder'].setVisible(bool(files))
        self.buttons['pause'].setVisible(active)
        self.buttons['resume'].setVisible(job['state']=='paused')
        self.buttons['quality'].setVisible(job['state']=='choosing')
        self.buttons['retry'].setVisible(not active and job['state'] not in ('done','choosing','paused'))
        self.buttons['cancel'].setVisible(active or job['state']=='choosing');self.buttons['detail'].setVisible(bool(job['detail']))
        if job['cover'] and job['cover']!=self.cover_path:
            pixmap=QPixmap(job['cover'])
            if not pixmap.isNull():
                pixmap=pixmap.scaled(self.cover.size(),Qt.AspectRatioMode.KeepAspectRatioByExpanding,Qt.TransformationMode.SmoothTransformation)
                x=(pixmap.width()-112)//2;y=(pixmap.height()-84)//2
                self.cover.setPixmap(pixmap.copy(x,y,112,84));self.cover_path=job['cover']


class JobList(QWidget):
    def __init__(self,window):
        super().__init__();self.window=window;self.cards={};self.ids=[]
        layout=QVBoxLayout(self);layout.setContentsMargins(0,0,0,0)
        scroll=QScrollArea();scroll.setWidgetResizable(True);layout.addWidget(scroll)
        self.content=QWidget();self.content.setStyleSheet('background:transparent;');scroll.setWidget(self.content)
        self.items=QVBoxLayout(self.content);self.items.setContentsMargins(0,0,7,0);self.items.setSpacing(10);self.items.setAlignment(Qt.AlignmentFlag.AlignTop)
        self.empty=label('还没有下载任务\n粘贴一条 X、YouTube 链接或小红书帖子，开始你的第一份收藏。','muted',True)
        self.empty.setAlignment(Qt.AlignmentFlag.AlignCenter);self.empty.setMinimumHeight(150);self.items.addWidget(self.empty)

    def refresh(self,jobs,history=False):
        ids=[job['id'] for job in jobs]
        if ids!=self.ids:
            for card in self.cards.values():self.items.removeWidget(card);card.deleteLater()
            self.cards={};self.ids=ids
            for job in jobs:
                card=JobCard(job,self.window);self.cards[job['id']]=card;self.items.addWidget(card)
        else:
            for job in jobs:self.cards[job['id']].update_job(job)
        self.empty.setVisible(not jobs)
        self.empty.setText('没有符合条件的历史记录' if history else '还没有下载任务\n粘贴一条 X、YouTube 链接或小红书帖子，开始你的第一份收藏。')


class AppUpdateWorker(QThread):
    result=Signal(object)
    failure=Signal(str)
    progress=Signal(int)
    phase=Signal(str)
    def __init__(self,store,release=None):
        super().__init__();self.store=store;self.release=release
    def check(self):
        if self.isInterruptionRequested():raise RuntimeError('已取消更新')
    def run(self):
        try:
            proxy=proxy_value(self.store.settings())
            if self.release is None:
                result=updates.check_release(VERSION,proxy,self.check)
                self.store.save_settings({'update_checked':time.time()});self.result.emit(result)
            else:
                archive=updates.download(self.release,self.store.root/'updates',proxy,self.check,
                                         lambda count,total:self.progress.emit(int(count*100/total)))
                self.phase.emit('下载完成，正在校验并准备安装文件…')
                self.check();plan,stage=updates.make_plan(archive,self.release,self.store.root,Path(sys.executable).resolve().parent,self.check)
                self.check();self.result.emit({'plan':str(plan),'stage':str(stage),'version':self.release['version']})
        except Exception as error:self.failure.emit(str(error))


class MainWindow(QMainWindow):
    def __init__(self,store,start_worker=True,enable_updates=None):
        super().__init__();self.store=store;self.worker=QueueWorker(store);self.history_limit=30;self.exiting=False
        self.update_thread=None;self.update_dialog=None;self.pending_update=self.store.settings().get('pending_update');self.apply_plan=None
        try:
            stale=self.pending_update and updates.version(self.pending_update.get('version','0.0.0'))<=updates.version(VERSION)
        except (ValueError,AttributeError,TypeError):stale=True
        if stale:
            self.pending_update=None;self.store.save_settings({'pending_update':None})
        self.auto_prompt=start_worker;self.prompted=set();self.quality_dialog_open=False
        self.setWindowTitle('XSave · X / YouTube / 小红书 视频与图片下载');self.setWindowIcon(app_icon());self.resize(1120,830);self.setMinimumSize(930,690)
        self.setAcceptDrops(True)
        central=QWidget();central.setObjectName('main');self.setCentralWidget(central)
        root=QHBoxLayout(central);root.setContentsMargins(0,0,0,0);root.setSpacing(0)
        side=QFrame();side.setObjectName('sidebar');side.setFixedWidth(196);root.addWidget(side)
        left=QVBoxLayout(side);left.setContentsMargins(20,32,20,24);left.setSpacing(8)
        left.addWidget(label('↓  XSave','brand'));left.addWidget(label('YOUR MOMENTS, SAVED.','brandSub'));left.addSpacing(40)
        self.nav=[]
        for index,title in enumerate(('↓   下载任务','▤   下载历史','⚙   设置')):
            item=button(title,lambda checked=False,i=index:self.show_page(i),'nav');item.setCheckable(True);left.addWidget(item);self.nav.append(item)
        left.addStretch();self.total_label=label('本机收藏','sidebarFoot');left.addWidget(self.total_label)
        left.addWidget(label('最高可用画质\n原始音轨 · 本地保存','sidebarFoot',True));left.addSpacing(16)
        about=button('关于 XSave  '+VERSION,self.about,'nav');left.addWidget(about)
        self.pages=QStackedWidget();root.addWidget(self.pages,1)
        self.pages.addWidget(self.download_page());self.pages.addWidget(self.history_page());self.pages.addWidget(self.settings_page())
        self.nav[0].setChecked(True)
        self.statusBar().setStyleSheet('background:#edf0e8;color:#74816e;border:0;font-size:11px;')
        self.statusBar().showMessage('就绪 · 支持 X / YouTube / 小红书链接和分享文字')
        self.worker.changed.connect(lambda _:None)
        self.worker.completed.connect(self.on_completed)
        self.worker.fatal.connect(lambda e:QMessageBox.critical(self,'下载服务停止',e))
        self.timer=QTimer(self);self.timer.timeout.connect(self.refresh);self.timer.start(650)
        self.tray=QSystemTrayIcon(self.windowIcon(),self);self.tray.setToolTip('XSave · X / YouTube / 小红书 视频与图片下载')
        menu=QMenu();menu.addAction('打开 XSave',self.restore);menu.addAction('退出',self.request_exit);self.tray.setContextMenu(menu)
        self.tray.activated.connect(lambda reason:self.restore() if reason==QSystemTrayIcon.ActivationReason.DoubleClick else None)
        if QSystemTrayIcon.isSystemTrayAvailable():self.tray.show()
        QShortcut(QKeySequence('Ctrl+Return'),self,self.enqueue)
        QShortcut(QKeySequence('Ctrl+L'),self,lambda:(self.show_page(0),self.input.setFocus()))
        self.refresh()
        if start_worker:self.worker.start()
        if (enable_updates if enable_updates is not None else start_worker):
            QTimer.singleShot(2500,self.auto_check_update)

    def page_base(self,title,subtitle):
        page=QWidget();layout=QVBoxLayout(page);layout.setContentsMargins(30,30,28,20);layout.setSpacing(14)
        layout.addWidget(label(title,'heading'));layout.addWidget(label(subtitle,'subtitle'))
        return page,layout

    def download_page(self):
        page,layout=self.page_base('把喜欢的瞬间，留在本地。','粘贴 X、YouTube 或小红书链接；视频先选画质，小红书图文逐张保存。')
        card=QFrame();card.setObjectName('card');box=QVBoxLayout(card);box.setContentsMargins(20,18,20,18);box.setSpacing(12)
        row=QHBoxLayout();row.addWidget(label('添加下载','section'));row.addStretch();row.addWidget(label('视频选画质 · 图文存图片','badge'))
        self.clear_button=button('清除',self.clear_input,'link');self.clear_button.setAccessibleName('清除链接输入框');self.clear_button.setToolTip('清空输入框，方便粘贴新链接');row.addWidget(self.clear_button);box.addLayout(row)
        self.input=QPlainTextEdit();self.input.setObjectName('tweetInput');self.input.setPlaceholderText('粘贴 X / YouTube 链接或小红书帖子，或将浏览器中的链接拖到这里…');self.input.setFixedHeight(80);box.addWidget(self.input)
        row=QHBoxLayout();row.addWidget(button('粘贴链接',self.paste));row.addStretch();row.addWidget(label('Ctrl + Enter 快速开始','hint'))
        self.download_button=button('解析链接  ↓',self.enqueue,'primary');self.download_button.setMinimumWidth(180);row.addWidget(self.download_button);box.addLayout(row)
        layout.addWidget(card)
        self.save_hint=label('','hint');self.save_hint.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse);layout.addWidget(self.save_hint)
        row=QHBoxLayout();row.addWidget(label('最近任务','section'));row.addStretch();row.addWidget(button('查看全部历史 →',lambda:self.show_page(1),'link'));layout.addLayout(row)
        self.recent=JobList(self);layout.addWidget(self.recent,1)
        self.fallback_hint=button('部分推文解析失败？在设置中启用备用解析 →',lambda:self.show_page(2),'link');layout.addWidget(self.fallback_hint)
        return page

    def history_page(self):
        page,layout=self.page_base('下载历史','封面、下载结果和原链接，都留在这里。')
        row=QHBoxLayout();self.search=QLineEdit();self.search.setPlaceholderText('搜索标题、作者或帖子编号');row.addWidget(self.search,1)
        self.filter=QComboBox()
        for title,value in (('全部任务',''),('已完成','done'),('进行中','active'),('未完成','failed')):self.filter.addItem(title,value)
        row.addWidget(self.filter);layout.addLayout(row)
        filters=QHBoxLayout()
        filters.addWidget(label('平台','hint'));self.platform_filter=QComboBox();self.platform_filter.setAccessibleName('按平台筛选下载历史')
        for title,value in (('全部平台',''),('X / Twitter','x'),('YouTube','youtube'),('小红书','xiaohongshu')):self.platform_filter.addItem(title,value)
        filters.addWidget(self.platform_filter)
        filters.addWidget(label('类型','hint'));self.type_filter=QComboBox();self.type_filter.setAccessibleName('按类型筛选下载历史')
        for title,value in (('全部类型',''),('视频','video'),('图片','images')):self.type_filter.addItem(title,value)
        filters.addWidget(self.type_filter);filters.addStretch();layout.addLayout(filters)
        self.history_count=label('','muted');layout.addWidget(self.history_count)
        self.history=JobList(self);layout.addWidget(self.history,1)
        self.more=button('加载更多',self.load_more);layout.addWidget(self.more)
        self.search.textChanged.connect(self.reset_history);self.filter.currentIndexChanged.connect(self.reset_history)
        self.platform_filter.currentIndexChanged.connect(self.reset_history);self.type_filter.currentIndexChanged.connect(self.reset_history)
        return page

    def settings_page(self):
        page,outer=self.page_base('按你的习惯保存。','设置保存在这台电脑上，无需 X 账号。')
        scroll=QScrollArea();scroll.setWidgetResizable(True);outer.addWidget(scroll,1)
        content=QWidget();layout=QVBoxLayout(content);layout.setContentsMargins(0,0,8,0);layout.setSpacing(16);scroll.setWidget(content)
        def section(title):
            card=QFrame();card.setObjectName('card');box=QVBoxLayout(card);box.setContentsMargins(20,18,20,18);box.setSpacing(12)
            box.addWidget(label(title,'section'));layout.addWidget(card);return box
        update=section('软件更新')
        self.auto_updates=QCheckBox('启动时自动检查新版（每天最多一次）');self.auto_updates.setChecked(self.store.settings().get('auto_updates',True));update.addWidget(self.auto_updates)
        self.auto_updates.toggled.connect(lambda enabled:self.store.save_settings({'auto_updates':enabled}))
        self.update_status=label('当前版本 '+VERSION+' · 从本项目 GitHub 正式发行版更新','muted',True);update.addWidget(self.update_status)
        update.addWidget(button('检查软件更新',lambda:self.check_update(True)))
        self.install_button=button('安装已下载的更新',self.install_update,'primary');self.install_button.setVisible(bool(self.pending_update));update.addWidget(self.install_button)
        out=section('保存位置');row=QHBoxLayout();self.output=QLineEdit();row.addWidget(self.output,1);row.addWidget(button('选择文件夹',self.browse_output));out.addLayout(row)
        out.addWidget(label('更改后用于新任务；已有任务重试时仍保存到原目录。','hint',True))
        net=section('网络连接');self.proxy_mode=QComboBox()
        for title,value in (('使用系统代理','system'),('直接连接','direct'),('手动设置代理','manual')):self.proxy_mode.addItem(title,value)
        net.addWidget(self.proxy_mode);self.proxy_input=QLineEdit();self.proxy_input.setPlaceholderText('例如 http://127.0.0.1:7890');net.addWidget(self.proxy_input)
        net.addWidget(label('电脑需要能够访问 X 和视频 CDN。系统代理模式读取系统静态代理；使用 PAC 时可手动填写本地代理端口。','hint',True))
        self.proxy_mode.currentIndexChanged.connect(lambda _:self.proxy_input.setEnabled(self.proxy_mode.currentData()=='manual'))
        fallback=section('备用解析');self.fallback=QCheckBox('X 解析失败时使用 FxTwitter');fallback.addWidget(self.fallback)
        fallback.addWidget(label('默认关闭。开启后，会将推文编号发送给第三方 api.fxtwitter.com，对方可见请求 IP。视频和封面仍从 X 的 CDN 下载；不发送账号、Cookie 或本地历史。','muted',True))
        fallback.addWidget(label('第三方服务可能不可用或缺少部分格式；最高画质以实际可访问的格式为准。','hint',True))
        self.vx_fallback=QCheckBox('X 解析失败时使用 VxTwitter（独立开关）');fallback.addWidget(self.vx_fallback)
        fallback.addWidget(label('默认关闭。开启后，前面的可用接口都失败时，将推文编号发送给 api.vxtwitter.com，对方可见请求 IP；不发送账号、Cookie 或历史。视频仍来自 X CDN。此接口通常只返回一个格式，画质列表会明确标注。','muted',True))
        layout.addWidget(button('保存设置',self.save_settings,'primary'));layout.addWidget(label('网络设置用于之后开始的任务。关闭备用解析后，不再发起新的备用请求。','hint',True));layout.addStretch()
        self.load_settings();return page

    def auto_check_update(self):
        settings=self.store.settings()
        if settings.get('auto_updates',True) and time.time()-settings.get('update_checked',0)>86400:
            self.store.save_settings({'update_checked':time.time()});self.check_update(False)
        result=self.store.root/'update-result.json'
        if result.is_file():
            try:
                data=json.loads(result.read_text(encoding='utf-8'));result.unlink()
                self.update_status.setText('已更新至 '+VERSION if data.get('ok') else '更新未完成：'+data.get('error',''))
            except Exception:pass

    def check_update(self,manual=True):
        if self.update_thread and self.update_thread.isRunning():
            if manual:QMessageBox.information(self,'软件更新','正在检查或下载更新，请稍候。')
            return
        self.update_status.setText('正在检查软件更新…')
        worker=AppUpdateWorker(self.store);self.update_thread=worker
        worker.result.connect(lambda release:self.offer_update(release,manual))
        worker.failure.connect(lambda error:self.update_failed(error,manual));worker.start()

    def offer_update(self,release,manual):
        if not release:
            self.update_status.setText('当前已是最新版 '+VERSION)
            if manual:QMessageBox.information(self,'软件更新','当前已是最新版 '+VERSION)
            return
        self.update_status.setText('发现新版 '+release['version'])
        box=QMessageBox(self);box.setWindowTitle('发现新版 '+release['version']);box.setTextFormat(Qt.TextFormat.PlainText)
        box.setText('下载后可在应用内安装，无需手动解压。\n\n'+release['notes'][:1200]);box.setStandardButtons(QMessageBox.StandardButton.Yes|QMessageBox.StandardButton.No)
        box.button(QMessageBox.StandardButton.Yes).setText('下载更新');box.button(QMessageBox.StandardButton.No).setText('稍后')
        if box.exec()==QMessageBox.StandardButton.Yes:QTimer.singleShot(100,lambda:self.download_update(release))

    def download_update(self,release):
        if not getattr(sys,'frozen',False):
            QMessageBox.information(self,'开发运行模式','自动安装仅在发行版 EXE 中可用。');return
        if self.update_thread and self.update_thread.isRunning():return
        dialog=QProgressDialog('正在下载更新包…','取消',0,100,self);dialog.setWindowTitle('更新 XSave');dialog.setAutoClose(False);dialog.setAutoReset(False)
        worker=AppUpdateWorker(self.store,release);self.update_thread=worker;self.update_dialog=dialog
        dialog.canceled.connect(worker.requestInterruption);worker.progress.connect(dialog.setValue)
        worker.phase.connect(dialog.setLabelText)
        worker.result.connect(self.update_ready);worker.failure.connect(lambda error:self.update_failed(error,True))
        dialog.show();worker.start()

    def update_failed(self,error,manual):
        if self.update_dialog:self.update_dialog.close();self.update_dialog=None
        self.update_status.setText('更新未完成：'+error[:300])
        if manual:QMessageBox.information(self,'软件更新',error)

    def update_ready(self,result):
        if self.update_dialog:self.update_dialog.close();self.update_dialog=None
        self.pending_update=result;self.store.save_settings({'pending_update':result});self.install_button.show();self.update_status.setText('新版 '+result['version']+' 已下载并校验，可重启安装')
        QMessageBox.information(self,'更新已准备好','新版已下载并校验。请在设置中点击“安装已下载的更新”，程序会重启完成更新。')

    def install_update(self):
        if not self.pending_update:return
        rows,_=self.store.list(status='active',limit=100000)
        if any(row['state'] in ACTIVE for row in rows):
            QMessageBox.information(self,'等待下载任务','请先完成或暂停当前下载，再安装更新。');return
        if QMessageBox.question(self,'重启更新','现在关闭程序并安装更新？历史记录和已保存文件会保留。')!=QMessageBox.StandardButton.Yes:return
        self.apply_plan=self.pending_update;self.exiting=True;self.close();self.exiting=False

    def load_settings(self):
        values=self.store.settings();self.output.setText(values['output_dir']);self.fallback.setChecked(values['fallback'])
        self.vx_fallback.setChecked(values['vx_fallback'])
        self.proxy_mode.setCurrentIndex(max(0,self.proxy_mode.findData(values['proxy_mode'])))
        self.proxy_input.setText(values['proxy_url']);self.proxy_input.setEnabled(values['proxy_mode']=='manual')

    def save_settings(self):
        folder=self.output.text().strip()
        if not folder or not Path(folder).is_absolute():
            QMessageBox.warning(self,'保存位置','请选择绝对路径的保存文件夹。');return
        values={'output_dir':folder,'fallback':self.fallback.isChecked(),'vx_fallback':self.vx_fallback.isChecked(),'proxy_mode':self.proxy_mode.currentData(),'proxy_url':self.proxy_input.text().strip()}
        try:
            proxy_value(values);Path(folder).mkdir(parents=True,exist_ok=True);self.store.save_settings(values)
        except Exception as error:
            QMessageBox.warning(self,'设置未保存',str(error));return
        self.statusBar().showMessage('设置已保存',5000);self.refresh()

    def browse_output(self):
        folder=QFileDialog.getExistingDirectory(self,'选择保存位置',self.output.text())
        if folder:self.output.setText(folder)

    def show_page(self,index):
        self.pages.setCurrentIndex(index)
        for i,item in enumerate(self.nav):item.setChecked(i==index)
        self.refresh()

    def paste(self):
        self.input.setPlainText(QApplication.clipboard().text());self.input.setFocus()

    def clear_input(self):
        self.input.clear();self.input.setFocus()

    def enqueue(self):
        url=parse_video(self.input.toPlainText())
        if not url:
            QMessageBox.warning(self,'没有找到支持的链接','请粘贴完整的 X、YouTube 链接或小红书帖子。也可以粘贴包含链接的分享文字。');return
        _,created=self.store.add(url,self.store.settings()['output_dir'])
        self.statusBar().showMessage('已加入下载队列' if created else '这个链接已在下载队列中',5000)
        if created:self.input.clear()
        self.worker.wake.set();self.show_page(0)

    def retry(self,job_id):
        job=self.store.get(job_id)
        if not job or job['state'] in ACTIVE:return
        rows,_=self.store.list(status='active',limit=100000)
        if any(x['url']==job['url'] for x in rows):
            self.statusBar().showMessage('这个链接已在下载队列中',5000);return
        self.store.update(job_id,state='queued',message='等待重试',detail='',progress=-1,finished=0)
        self.worker.wake.set();self.refresh()

    def pause(self,job_id):
        self.worker.downloader.pause_job(job_id);self.refresh()

    def resume(self,job_id):
        self.prompted.discard(job_id)
        if self.store.resume(job_id):self.worker.wake.set()
        self.refresh()

    def delete_job(self,job_id):
        answer=QMessageBox.question(self,'删除任务','删除此任务的记录和未完成缓存？已保存的图片和视频会保留。',QMessageBox.StandardButton.Yes|QMessageBox.StandardButton.No,QMessageBox.StandardButton.No)
        if answer==QMessageBox.StandardButton.Yes:
            self.worker.downloader.delete_job(job_id);self.prompted.discard(job_id);self.refresh()

    def cancel(self,job_id):
        self.worker.downloader.cancel_job(job_id);self.refresh()

    def refresh(self):
        rows,total=self.store.list(limit=12);self.total_label.setText(f'本机共 {total} 条记录')
        settings=self.store.settings();self.save_hint.setText('保存到  '+settings['output_dir'])
        self.fallback_hint.setText('备用解析已启用 · 可在设置中关闭 →' if settings['fallback'] or settings['vx_fallback'] else '部分推文解析失败？在设置中启用备用解析 →')
        if self.pages.currentIndex()==0:self.recent.refresh(rows)
        if self.pages.currentIndex()==1:
            rows,total=self.store.list(self.search.text().strip(),self.filter.currentData(),self.history_limit,
                                       platform=self.platform_filter.currentData(),media_type=self.type_filter.currentData())
            self.history.refresh(rows,True);self.history_count.setText(f'共 {total} 条记录 · 已显示 {len(rows)} 条');self.more.setVisible(len(rows)<total)

        if self.auto_prompt and self.isVisible() and not self.quality_dialog_open:
            pending,_=self.store.list(status='choosing')
            for job in pending:
                if job['id'] not in self.prompted:
                    self.prompted.add(job['id']);QTimer.singleShot(0,lambda key=job['id']:self.choose_quality(key));break

    def choose_quality(self, job_id):
        job=self.store.get(job_id)
        if not job or job['state']!='choosing' or self.quality_dialog_open:return
        self.prompted.add(job_id);self.quality_dialog_open=True
        dialog=QDialog(self);dialog.setWindowTitle('选择下载画质');dialog.resize(860,560)
        layout=QVBoxLayout(dialog);layout.addWidget(label('所有可用视频画质 · 默认选中最高画质　大小为估算，音轨会自动合并',wrap=True))
        scroll=QScrollArea();scroll.setWidgetResizable(True);content=QWidget();groups_layout=QVBoxLayout(content);scroll.setWidget(content);layout.addWidget(scroll)
        groups=json.loads(job['options']);selectors=[]
        for group in groups:
            groups_layout.addWidget(label(group['title'],wrap=True))
            variants=QListWidget();variants.setObjectName('qualityVariants')
            for option in group['formats']:variants.addItem(option['label'])
            variants.setCurrentRow(0);variants.setMinimumHeight(180);groups_layout.addWidget(variants);selectors.append(variants)
        controls=QHBoxLayout();controls.addWidget(button('稍后选择',dialog.reject));controls.addStretch()
        def confirm():
            selection={g['id']:g['formats'][widget.currentRow()]['id'] for g,widget in zip(groups,selectors)}
            if self.store.choose(job_id,selection):self.worker.wake.set()
            dialog.accept()
        controls.addWidget(button('下载所选画质',confirm,'primary'));layout.addLayout(controls)
        try:dialog.exec()
        finally:self.quality_dialog_open=False
        self.refresh()

    def reset_history(self,*_):self.history_limit=30;self.refresh()
    def load_more(self):self.history_limit+=30;self.refresh()

    def open_video(self,job_id):
        job=self.store.get(job_id);files=json.loads(job['files'])
        if not files:return
        chosen=files[0]
        if len(files)>1:
            names=[Path(item['path']).name for item in files]
            name,ok=QInputDialog.getItem(self,'选择文件','该任务保存了多个文件',names,0,False)
            if not ok:return
            chosen=files[names.index(name)]
        path=Path(chosen['path'])
        if not path.is_file():QMessageBox.information(self,'文件不存在','文件可能已被移动或删除。');return
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(path)))

    def open_folder(self,job_id):
        job=self.store.get(job_id);files=json.loads(job['files'])
        path=Path(files[0]['path']).parent if job.get('media_type')=='images' and files else Path(job['output_dir'])
        if path.is_dir():QDesktopServices.openUrl(QUrl.fromLocalFile(str(path)))
        else:QMessageBox.information(self,'文件夹不存在','保存文件夹可能已被移动或删除。')

    def open_tweet(self,job_id):QDesktopServices.openUrl(QUrl(self.store.get(job_id)['url']))

    def details(self,job_id):
        job=self.store.get(job_id);dialog=QDialog(self);dialog.setWindowTitle('下载详情');dialog.resize(720,430)
        layout=QVBoxLayout(dialog);text=QPlainTextEdit(job['detail']);text.setReadOnly(True);layout.addWidget(text)
        row=QHBoxLayout();row.addWidget(button('复制详情',lambda:QApplication.clipboard().setText(job['detail'])));row.addStretch();row.addWidget(button('关闭',dialog.accept));layout.addLayout(row);dialog.exec()

    def about(self):
        QMessageBox.information(self,'关于 XSave',f'XSave Windows {VERSION}\n\n粘贴 X / YouTube 链接或小红书帖子，视频保存可用画质；小红书图文批量保存图片，不重新压缩。\n封面、设置和历史记录保存在本机。\n\n无广告、统计或自建后端。X 的可选备用解析使用 FxTwitter / VxTwitter，分别开启。当前不导入登录凭据，不支持私密推文及直播。\n\n开源组件：PySide6 / Qt、yt-dlp、FFmpeg、Python、PyInstaller、Deno。应用为 GPL-3.0，源码及各组件许可随交付包提供。\n\n请仅保存你有权下载的内容。')

    def on_completed(self,job_id):
        self.prompted.discard(job_id)
        self.refresh();job=self.store.get(job_id)
        if not job:return
        if not self.isVisible() and self.tray.isVisible():
            self.tray.showMessage('XSave',job['message'],QSystemTrayIcon.MessageIcon.Information,5000)

    def restore(self):self.showNormal();self.raise_();self.activateWindow()

    def request_exit(self):
        self.exiting=True;self.close();self.exiting=False

    def closeEvent(self,event):
        tasks,_=self.store.list(status='active')
        active=any(job['state'] in ACTIVE for job in tasks)
        if active and not self.exiting and self.tray.isVisible():
            self.hide();self.tray.showMessage('XSave 正在后台下载','双击托盘图标可重新打开窗口；在托盘菜单选择“退出”可停止任务。',QSystemTrayIcon.MessageIcon.Information,3500);event.ignore();return
        if active:
            answer=QMessageBox.question(self,'退出 XSave','还有下载任务。退出会停止当前下载，未完成的任务下次可手动重试。',QMessageBox.StandardButton.Yes|QMessageBox.StandardButton.No,QMessageBox.StandardButton.No)
            if answer!=QMessageBox.StandardButton.Yes:event.ignore();return
        if self.update_thread and self.update_thread.isRunning():
            self.update_thread.requestInterruption()
            if not self.update_thread.wait(16000):
                QMessageBox.information(self,'正在停止更新','正在等待更新网络请求结束，请稍后退出。');event.ignore();return
        self.timer.stop();self.worker.stop()
        if not self.worker.wait(15000):
            self.timer.start();QMessageBox.information(self,'正在停止','正在等待网络请求结束，请稍后再退出。');event.ignore();return
        if self.apply_plan:
            try:
                plan_path=Path(self.apply_plan['plan']).resolve()
                if plan_path.parent!=(self.store.root/'updates').resolve():raise ValueError('更新计划目录不正确')
                plan=json.loads(plan_path.read_text(encoding='utf-8'));plan['pid']=os.getpid()
                if Path(plan['target']).resolve()!=Path(sys.executable).resolve().parent:raise ValueError('程序位置已改变，请重新下载更新')
                stage=Path(plan['stage']).resolve()
                if stage.parent!=plan_path.parent or stage!=Path(self.apply_plan['stage']).resolve() or Path(plan['data']).resolve()!=self.store.root.resolve():raise ValueError('更新目录不正确，请重新下载更新')
                plan_path.write_text(json.dumps(plan),encoding='utf-8')
                subprocess.Popen([str(Path(self.apply_plan['stage'])/'XSave.exe'),'--apply-update',self.apply_plan['plan']],
                                 cwd=self.apply_plan['stage'],creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
            except Exception as error:
                self.apply_plan=None;self.timer.start();self.worker.downloader.closing.clear();self.worker.start()
                QMessageBox.warning(self,'无法安装更新',str(error));event.ignore();return
        self.store.recover();self.tray.hide();event.accept();QApplication.instance().quit()

    def dragEnterEvent(self,event):
        text=event.mimeData().text()
        if parse_video(text):event.acceptProposedAction()

    def dropEvent(self,event):
        url=parse_video(event.mimeData().text())
        if url:self.show_page(0);self.input.setPlainText(url);self.input.setFocus();event.acceptProposedAction()
