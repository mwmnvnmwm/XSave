"""Persistent jobs and a subprocess-based downloader, independent of the GUI."""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import sqlite3
import subprocess
import sys
import threading
import time
import urllib.parse
import urllib.request
import uuid

from . import VERSION
from .quality import choices, selected_info
from .xhs import resolve_share
from . import images as photo

ACTIVE = ('queued', 'resolving', 'downloading', 'saving')
HISTORY_PLATFORMS = {
    'x': ('x.com', 'www.x.com', 'mobile.x.com', 'twitter.com', 'www.twitter.com', 'mobile.twitter.com', 'video.twimg.com'),
    'youtube': ('youtube.com', 'www.youtube.com', 'm.youtube.com', 'music.youtube.com', 'youtu.be', 'www.youtu.be'),
    'xiaohongshu': ('xiaohongshu.com', 'www.xiaohongshu.com', 'xhslink.com', 'www.xhslink.com'),
}
RESOURCE_ROOT = Path(getattr(sys, '_MEIPASS', Path(__file__).resolve().parents[1]))
NO_WINDOW = subprocess.CREATE_NO_WINDOW if os.name == 'nt' else 0


def parse_video(text: str) -> str | None:
    if not text or len(text) > 32768:
        return None
    # Pasted Markdown may escape dots/colon as in https\://www\.xiaohongshu.com.
    text = re.sub(r'\\([.:/?=&])', r'\1', text)
    for value in re.findall(r'https?://[^\s<>"“”\[\]]+', text, flags=re.I):
        try:
            parsed = urllib.parse.urlsplit(value.rstrip(').,，。；;！!'))
            if parsed.username or parsed.password or parsed.port not in (None, 80, 443):
                continue
            host = (parsed.hostname or '').lower()
            if host in ('xiaohongshu.com', 'www.xiaohongshu.com', 'xhslink.com', 'www.xhslink.com'):
                if parsed.port is not None:
                    continue
                if host.endswith('xiaohongshu.com'):
                    match = re.fullmatch(r'/(?:explore|discovery/item)/([a-fA-F0-9]{24})/?', parsed.path)
                    if not match:
                        continue
                    path = 'https://www.xiaohongshu.com/explore/' + match[1].lower()
                else:
                    if not re.fullmatch(r'/(?:[A-Za-z0-9]+/)?[A-Za-z0-9]+/?', parsed.path):
                        continue
                    path = 'https://xhslink.com' + parsed.path.rstrip('/')
                # Retain signed share parameters verbatim: '+' is not a space here.
                params = [part for part in parsed.query.split('&') if part.partition('=')[0] in ('xsec_token', 'xsec_source')]
                if len({p.partition('=')[0] for p in params}) != len(params):
                    continue
                return path + ('?' + '&'.join(params) if params else '')
            if host in ('youtube.com', 'www.youtube.com', 'm.youtube.com', 'music.youtube.com', 'youtu.be', 'www.youtu.be'):
                video_id = ''
                if host in ('youtu.be', 'www.youtu.be'):
                    video_id = parsed.path.strip('/')
                elif parsed.path == '/watch':
                    ids = urllib.parse.parse_qs(parsed.query).get('v', [])
                    if len(ids) == 1:
                        video_id = ids[0]
                else:
                    match = re.fullmatch(r'/(?:shorts|embed|live)/([A-Za-z0-9_-]{11})/?', parsed.path)
                    if match:
                        video_id = match[1]
                if re.fullmatch(r'[A-Za-z0-9_-]{11}', video_id):
                    return 'https://www.youtube.com/watch?v=' + video_id
                continue
            if host not in ('x.com', 'www.x.com', 'twitter.com', 'www.twitter.com', 'mobile.twitter.com', 'mobile.x.com'):
                continue
            match = re.fullmatch(r'/[A-Za-z0-9_]+/status/(\d{5,25})(?:/(?:video|photo)/\d+)?/?', parsed.path)
            if match:
                return 'https://x.com/i/status/' + match[1]
        except ValueError:
            pass
    return None


def parse_tweet(text: str) -> str | None:
    """Compatibility for callers that only accept X links."""
    url = parse_video(text)
    return url if url and url.startswith('https://x.com/i/status/') else None


def is_youtube(url):
    return url.startswith('https://www.youtube.com/watch?v=')


def is_xiaohongshu(url):
    return url.startswith(('https://www.xiaohongshu.com/explore/', 'https://xhslink.com/'))


def video_id(url):
    return url.split('v=', 1)[1] if is_youtube(url) else urllib.parse.urlsplit(url).path.rstrip('/').rsplit('/', 1)[-1]


def file_prefix(url):
    return 'YouTube_' if is_youtube(url) else 'XiaoHongShu_' if is_xiaohongshu(url) else 'X_'


def providers(url):
    return ('YouTube',) if is_youtube(url) else ('小红书',) if is_xiaohongshu(url) else ('X', 'X Syndication', 'FxTwitter', 'VxTwitter')


def flatten_info(info):
    """Keep every video; yt-dlp's normal info-file cleaner removes stale selections."""
    videos = []
    def collect(item, depth=0):
        if depth > 8 or not isinstance(item, dict):
            raise ValueError('解析结果中的视频列表不完整')
        if 'entries' in item:
            if not isinstance(item['entries'], list):
                raise ValueError('解析结果中的视频列表无效')
            for entry in item['entries']:
                collect(entry, depth + 1)
        elif item.get('formats') or item.get('url'):
            videos.append(item)
        else:
            raise ValueError('解析结果未包含可下载格式')
    collect(info)
    if not videos:
        raise ValueError('解析接口未返回视频信息')
    return videos


def safe_thumbnail(url):
    try:
        p = urllib.parse.urlsplit(url or '')
        host = p.hostname or ''
        allowed = host in ('pbs.twimg.com', 'video.twimg.com', 'i.ytimg.com', 'i9.ytimg.com', 'ci.xiaohongshu.com') or host.endswith('.xhscdn.com')
        return p.scheme == 'https' and allowed and not p.username and not p.password and p.port in (None, 443)
    except ValueError:
        return False


def thumbnail_url(url):
    """XHS emits HTTP covers, but its CDN serves the same path over HTTPS."""
    try:
        parsed = urllib.parse.urlsplit(url or '')
        if parsed.scheme == 'http' and (parsed.hostname or '').endswith('.xhscdn.com') and not parsed.username and not parsed.password and parsed.port is None:
            return parsed._replace(scheme='https').geturl()
    except ValueError:
        return ''
    return url


def proxy_value(settings):
    mode = settings.get('proxy_mode', 'system')
    if mode == 'direct':
        return ''
    if mode == 'manual':
        value = settings.get('proxy_url', '').strip()
        parsed = urllib.parse.urlsplit(value)
        if parsed.scheme not in ('http', 'https', 'socks5', 'socks5h') or not parsed.hostname or not parsed.port:
            raise ValueError('手动代理应类似 http://127.0.0.1:7890')
        if parsed.username or parsed.password:
            raise ValueError('此版本请使用无需账号密码的本地代理')
        return value
    proxies = urllib.request.getproxies()
    return proxies.get('https') or proxies.get('http') or proxies.get('all') or ''


def friendly_error(detail):
    text = str(detail).lower()
    if any(x in text for x in ('xiaohongshu', '小红书', 'xhslink')) and any(x in text for x in ('initial state', 'captcha', 'security verification', '/login', 'unsupported url', '403', '404', 'no video', 'no formats')):
        return '小红书帖子暂时无法解析；请从帖子重新复制完整分享链接，确认是可访问的视频帖子后重试'
    if any(x in text for x in ('no space left', 'disk full', '空间不足', 'winerror 112')):
        return '磁盘空间不足，请清理或更改保存位置'
    if any(x in text for x in ('permission denied', 'winerror 5', '拒绝访问')):
        return '无法写入保存位置，请选择可写文件夹'
    if '429' in text or 'too many requests' in text:
        return '接口请求过于频繁，请稍后重试'
    if 'certificate_verify_failed' in text or 'certificate verify failed' in text:
        return '服务器证书校验失败，请检查系统时间、代理和证书配置'
    if 'unexpected_eof' in text or 'eof occurred in violation' in text:
        return '图片 HTTPS 连接中断；请检查代理和网络，必要时在设置中选择直接连接后重试'
    if '图片连接在' in text:
        return '图片传输多次失败，请检查代理和网络，稍后重试'
    if any(x in text for x in ('timed out', 'timeout', 'connection refused', 'name resolution', 'getaddrinfo', '10061', '网络连接失败')):
        return '网络连接失败，请检查代理和网络设置'
    if any(x in text for x in ('no video', '未返回视频', 'no usable video')):
        return '解析接口未返回视频，请检查链接或查看失败详情'
    if any(x in text for x in ('log in', 'sign in', 'login required', 'private tweet', 'protected tweet', 'age-restricted')):
        return '平台要求登录、验证或内容受限；当前应用使用匿名访问'
    if '403' in text:
        return '服务器拒绝了请求（403），请查看失败详情'
    if '404' in text:
        return '当前接口未返回内容（404），不一定已删除；也可能是可见性限制或接口暂时不可用'
    return '下载未完成，请查看详情或重试'


class Store:
    def __init__(self, root):
        self.root = Path(root).resolve()
        self.root.mkdir(parents=True, exist_ok=True)
        self.lock = threading.RLock()
        self.db = sqlite3.connect(self.root / 'history.sqlite3', check_same_thread=False)
        self.db.row_factory = sqlite3.Row
        self.db.execute('PRAGMA journal_mode=WAL')
        self.db.executescript('''
            CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY, value TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS jobs (
                id TEXT PRIMARY KEY, url TEXT NOT NULL, state TEXT NOT NULL,
                title TEXT NOT NULL DEFAULT '', author TEXT NOT NULL DEFAULT '',
                message TEXT NOT NULL DEFAULT '', detail TEXT NOT NULL DEFAULT '',
                progress REAL NOT NULL DEFAULT -1, cover TEXT NOT NULL DEFAULT '',
                count INTEGER NOT NULL DEFAULT 0, source TEXT NOT NULL DEFAULT '',
                created REAL NOT NULL, finished REAL NOT NULL DEFAULT 0,
                output_dir TEXT NOT NULL, files TEXT NOT NULL DEFAULT '[]');
            CREATE INDEX IF NOT EXISTS jobs_created ON jobs(created DESC);
        ''')
        columns = {r[1] for r in self.db.execute('PRAGMA table_info(jobs)')}
        for name, default in (('options','[]'),('selection','{}'),('media_type','video')):
            if name not in columns:
                self.db.execute(f"ALTER TABLE jobs ADD COLUMN {name} TEXT NOT NULL DEFAULT '{default}'")
        self.db.commit()

    def settings(self):
        with self.lock:
            values = {'output_dir': str(Path.home() / 'Videos' / 'XSave'), 'fallback': False, 'vx_fallback': False,
                      'proxy_mode': 'system', 'proxy_url': '', 'auto_updates': True, 'update_checked': 0}
            values.update({r['key']: json.loads(r['value']) for r in self.db.execute('SELECT * FROM settings')})
            return values

    def save_settings(self, values):
        with self.lock, self.db:
            for key, value in values.items():
                self.db.execute('INSERT OR REPLACE INTO settings VALUES (?,?)', (key, json.dumps(value, ensure_ascii=False)))

    def recover(self):
        with self.lock, self.db:
            self.db.execute("UPDATE jobs SET state='interrupted', message='上次下载中断，可以重试', finished=? WHERE state IN ('queued','resolving','downloading','saving')", (time.time(),))

    def add(self, url, output_dir):
        with self.lock, self.db:
            row = self.db.execute("SELECT id FROM jobs WHERE url=? AND state IN ('queued','resolving','downloading','saving','choosing')", (url,)).fetchone()
            if row:
                return row['id'], False
            job_id = uuid.uuid4().hex
            self.db.execute('INSERT INTO jobs(id,url,state,message,created,output_dir) VALUES(?,?,?,?,?,?)',
                            (job_id, url, 'queued', '等待解析画质', time.time(), str(Path(output_dir).resolve())))
            return job_id, True

    def get(self, job_id):
        with self.lock:
            row = self.db.execute('SELECT * FROM jobs WHERE id=?', (job_id,)).fetchone()
            return dict(row) if row else None

    def update(self, job_id, **values):
        allowed = {'state','title','author','message','detail','progress','cover','count','source','finished','files','options','selection','media_type'}
        if not values or not set(values) <= allowed:
            raise ValueError('Invalid job update')
        with self.lock, self.db:
            self.db.execute('UPDATE jobs SET ' + ','.join(k + '=?' for k in values) + ' WHERE id=?', (*values.values(), job_id))

    def list(self, search='', status='', limit=30, platform='', media_type=''):
        clauses, args = [], []
        if search:
            clauses.append("instr(lower(title || ' ' || author || ' ' || url),lower(?))>0")
            args.append(search)
        if status == 'active':
            clauses.append("state IN ('queued','resolving','downloading','saving','choosing')")
        elif status == 'failed':
            clauses.append("state IN ('failed','interrupted','cancelled','paused')")
        elif status:
            clauses.append('state=?'); args.append(status)
        if platform:
            if platform not in HISTORY_PLATFORMS:raise ValueError('Invalid history platform')
            prefixes = [f'{scheme}://{host}/%' for host in HISTORY_PLATFORMS[platform] for scheme in ('https', 'http')]
            clauses.append('(' + ' OR '.join('lower(url) LIKE ?' for _ in prefixes) + ')')
            args.extend(prefixes)
        if media_type:
            if media_type not in ('video', 'images'):raise ValueError('Invalid history media type')
            clauses.append('media_type=?');args.append(media_type)
        where = ' WHERE ' + ' AND '.join(clauses) if clauses else ''
        with self.lock:
            total = self.db.execute('SELECT COUNT(*) FROM jobs' + where, args).fetchone()[0]
            rows = self.db.execute('SELECT * FROM jobs' + where + ' ORDER BY created DESC LIMIT ?', (*args, limit))
            return [dict(r) for r in rows], total

    def choose(self, job_id, selection):
        with self.lock, self.db:
            job = self.get(job_id)
            if not job or job['state'] != 'choosing': return False
            groups = json.loads(job['options'])
            if set(selection) != {g['id'] for g in groups} or any(selection[g['id']] not in {f['id'] for f in g['formats']} for g in groups):
                raise ValueError('请为每个视频选择有效画质')
            self.update(job_id, selection=json.dumps(selection), state='queued', message='等待下载所选画质', finished=0)
            return True

    def remove(self, job_id):
        if not re.fullmatch(r'[a-f0-9]{32}',job_id):raise ValueError('Invalid job ID')
        folder=self.root/'staging'/job_id
        if folder.is_dir() and folder.resolve().parent == (self.root/'staging').resolve():shutil.rmtree(folder)
        (self.root/'covers'/(job_id+'.jpg')).unlink(missing_ok=True)
        with self.lock, self.db:self.db.execute('DELETE FROM jobs WHERE id=?',(job_id,))

    def resume(self, job_id):
        with self.lock:
            job=self.get(job_id)
            if not job or job['state'] not in ('paused','cancelled','interrupted','failed'):return False
            choosing=bool(json.loads(job['options'])) and not json.loads(job['selection'])
            self.update(job_id,state='choosing' if choosing else 'queued',message='请选择画质后继续' if choosing else '等待继续下载',detail='',finished=0)
            return True

    def queued(self):
        with self.lock:
            row = self.db.execute("SELECT * FROM jobs WHERE state='queued' ORDER BY created LIMIT 1").fetchone()
            return dict(row) if row else None

    def close(self):
        with self.lock:
            self.db.close()


class Cancelled(Exception):
    pass


class Downloader:
    def __init__(self, store, notify=lambda *_: None, resources=RESOURCE_ROOT):
        self.store, self.notify = store, notify
        self.resources = Path(resources)
        self.process = None
        self.process_lock = threading.RLock()
        self.stop = threading.Event()
        self.pausing = threading.Event()
        self.deleting = threading.Event()
        self.closing = threading.Event()
        self.current = None

    def cancel(self):
        self.stop.set()
        with self.process_lock:
            proc = self.process
            if proc and proc.poll() is None:
                if os.name == 'nt':
                    subprocess.run(['taskkill', '/PID', str(proc.pid), '/T', '/F'], stdout=subprocess.DEVNULL,
                                   stderr=subprocess.DEVNULL, creationflags=NO_WINDOW, timeout=15)
                else:
                    proc.kill()

    def check(self):
        if self.stop.is_set() or self.closing.is_set():
            raise Cancelled()

    def cancel_job(self, job_id):
        with self.process_lock:
            running = self.current == job_id
            if running:
                self.stop.set()
            else:
                job = self.store.get(job_id)
                if job and job['state'] in ('queued','choosing'):
                    self.set(job_id, state='cancelled', message='已取消', finished=time.time())
        if running:
            self.cancel()

    def pause_job(self, job_id):
        with self.process_lock:
            if self.current == job_id:
                self.pausing.set();self.cancel()
            else:
                job=self.store.get(job_id)
                if job and job['state'] in ('queued','choosing'):
                    self.set(job_id,state='paused',message='已暂停，可继续',finished=0)

    def delete_job(self, job_id):
        with self.process_lock:
            if self.current == job_id:
                self.deleting.set();self.cancel()
            else:
                self.remove_job(job_id)

    def remove_job(self, job_id):
        try:self.store.remove(job_id)
        except OSError as error:self.set(job_id,state='failed',message='无法清理任务缓存，请重试删除',detail=str(error),finished=time.time())
        else:self.notify(job_id)

    def set(self, job_id, **values):
        self.store.update(job_id, **values)
        self.notify(job_id)

    def command(self, args, on_line=None, timeout=0):
        self.check()
        env = os.environ.copy()
        env['PYTHONIOENCODING'] = 'utf-8'
        env['PYTHONDONTWRITEBYTECODE'] = '1'
        with self.process_lock:
            self.check()
            proc = subprocess.Popen(args, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL,
                                    encoding='utf-8', errors='replace', creationflags=NO_WINDOW, env=env)
            self.process = proc
        timer = threading.Timer(timeout, proc.kill) if timeout else None
        if timer:
            timer.start()
        lines = []
        try:
            for line in proc.stdout:
                self.check()
                if on_line:
                    on_line(line.rstrip())
                lines.append(line)
                if len(lines) > 400:
                    del lines[:100]
            code = proc.wait()
            self.check()
            output = ''.join(lines)
            if code:
                raise RuntimeError(output[-10000:] or f'工具退出，错误码 {code}')
            return output
        finally:
            if timer:
                timer.cancel()
            if proc.poll() is None:
                proc.kill(); proc.wait()
            proc.stdout.close()
            with self.process_lock:
                if self.process is proc:
                    self.process = None

    def base_command(self, settings):
        return [str(self.resources/'vendor/yt-dlp.exe'), '--ignore-config', '--no-cache-dir',
                '--encoding', 'utf-8', '--no-colors', '--socket-timeout', '25', '--retries', '2',
                '--proxy', proxy_value(settings), '--ffmpeg-location', str(self.resources/'vendor'),
                '--js-runtimes', 'deno:' + str(self.resources/'vendor/deno.exe')]

    def run(self, job_id):
        with self.process_lock:
            job = self.store.get(job_id)
            if self.closing.is_set() or not job or job['state'] != 'queued':
                return
            self.current = job_id
            self.stop.clear();self.pausing.clear();self.deleting.clear()
            self.set(job_id, state='resolving', message='正在准备下载', progress=-1)
        attempts = []
        stage = '解析'
        folder = self.store.root/'staging'/job_id
        try:
            folder.mkdir(parents=True, exist_ok=True)
            settings = self.store.settings()
            output = Path(job['output_dir'])
            output.mkdir(parents=True, exist_ok=True)
            if min(shutil.disk_usage(folder).free, shutil.disk_usage(output).free) < 100*1024*1024:
                raise OSError('磁盘空间不足 100 MB')
            videos, provider, image_info = None, '', None
            for source in providers(job['url']):
                self.check()
                if source == 'FxTwitter' and not self.store.settings().get('fallback', False):
                    continue
                if source == 'VxTwitter' and not self.store.settings().get('vx_fallback', False):
                    continue
                self.set(job_id, state='resolving', message='正在解析可用画质 · ' + source, progress=-1)
                args = self.base_command(settings) + ['--no-playlist' if is_youtube(job['url']) or is_xiaohongshu(job['url']) else '--yes-playlist', '--skip-download', '--dump-single-json']
                url = job['url']
                if source == 'X Syndication':
                    args += ['--extractor-args', 'twitter:api=syndication']
                elif source == 'FxTwitter':
                    args += ['--plugin-dirs', str(self.resources/'plugins')]
                    url = 'xsave-fx:' + job['url'].rsplit('/', 1)[-1]
                elif source == 'VxTwitter':
                    args += ['--plugin-dirs', str(self.resources/'plugins')]
                    url = 'xsave-vx:' + job['url'].rsplit('/', 1)[-1]
                try:
                    url = resolve_share(url, proxy_value(settings), parse_video, self.check)
                    if source == '小红书':
                        args += ['--plugin-dirs', str(self.resources/'plugins')]
                        url = 'xsave-xhs:' + url
                    raw = self.command(args + [url], timeout=180)
                    line = next((line for line in reversed(raw.splitlines()) if line.lstrip().startswith('{')), None)
                    if not line:
                        raise ValueError(raw[-5000:] or '接口未返回视频信息')
                    info = json.loads(line)
                    if source == '小红书' and info.get('xsave_media_type') == 'images':
                        photo.catalog(info);image_info = info;provider = source;break
                    videos = flatten_info(info); provider = source
                    break
                except Cancelled:
                    raise
                except Exception as error:
                    attempts.append(source + '\n' + str(error)[-5000:])
            if image_info is not None:
                stage = '下载图片';self.download_images(job, image_info, folder, settings);return
            if not videos:
                raise RuntimeError('\n\n'.join(attempts) or '解析接口未返回视频信息')
            first = videos[0]
            if any(v.get('is_live') or v.get('live_status') in ('is_live', 'is_upcoming') for v in videos):
                raise ValueError('当前不支持正在直播或尚未开始的视频，请在直播结束后重试')
            self.set(job_id, media_type='video', title=str(first.get('title') or '')[:350], author=str(first.get('uploader') or ''),
                     count=len(videos), source=provider, message='解析成功，准备下载', detail='')
            cover = self.cover_from_url(first.get('thumbnail'), job_id, settings)
            if cover:
                self.set(job_id, cover=str(cover))
            self.check()
            options = choices(videos)
            selection = json.loads(job['selection'])
            selected = selected_info(videos, selection) if selection else None
            if selected is None:
                self.set(job_id, state='choosing', options=json.dumps(options, ensure_ascii=False), selection='{}',
                         message='请选择画质后开始下载' if not selection else '可用画质已变化，请重新选择', progress=-1, finished=0)
                return
            videos = selected
            info_file = folder/'resolved.json'
            info_file.write_text(json.dumps(videos, ensure_ascii=False), encoding='utf-8')
            completed = folder/'completed.txt'
            args = self.base_command(settings) + [
                '--yes-playlist', '--no-abort-on-error', '--newline', '--no-mtime',
                '--format', 'bestvideo*+bestaudio/best', '--format-sort-force', '--format-sort', 'res,fps,br',
                '--merge-output-format', 'mp4/mkv', '--write-info-json', '--no-write-playlist-metafiles',
                '--fragment-retries', '3', '--abort-on-unavailable-fragments', '--concurrent-fragments', '3',
                '--restrict-filenames', '--progress', '--progress-template',
                'download:XSAVE_PROGRESS:%(progress._percent_str)s|%(progress._speed_str)s|%(progress._eta_str)s',
                '--load-info-json', str(info_file), '-o', str(folder/'%(id)s.%(format_id)s.%(ext)s'),
                '--print-to-file', 'after_move:%(filepath)s', str(completed)]
            last = [0.0]
            def progress(line):
                if 'XSAVE_PROGRESS:' in line and time.monotonic()-last[0] > 0.25:
                    last[0] = time.monotonic()
                    text = line.split('XSAVE_PROGRESS:', 1)[1]
                    fields = text.split('|'); match = re.search(r'([\d.]+)%', fields[0])
                    value = min(100, float(match[1])) if match else -1
                    speed = fields[1].strip() if len(fields)>1 else ''
                    self.set(job_id, state='downloading', progress=value,
                             message=f'正在下载所选画质 · {fields[0].strip()}  {speed}')
            stage = '下载或合并'
            self.set(job_id, state='downloading', progress=-1, message='正在下载所选画质')
            failure = None
            try:
                self.command(args, progress)
            except Cancelled:
                raise
            except Exception as error:
                failure = error
            self.check()
            stage = '保存视频'
            files = []
            if completed.exists():
                for value in dict.fromkeys(completed.read_text(encoding='utf-8').splitlines()):
                    path = Path(value).resolve()
                    if path.is_relative_to(folder.resolve()) and path.is_file() and path.suffix.lower() in ('.mp4','.mkv','.webm','.mov') and path.stat().st_size:
                        files.append(path)
            saved = json.loads(self.store.get(job_id)['files'])
            self.set(job_id, state='saving', message='正在保存完整视频', progress=-1)
            for video in files:
                self.check()
                name = file_prefix(job['url']) + video_id(job['url']) + '_' + video.name
                old = next((item for item in saved if item['source_name']==video.name and Path(item['path']).is_file()), None)
                if old:
                    continue
                destination = publish_file(video, output, name, self.check)
                quality = ''
                meta = video.with_suffix('.info.json')
                if meta.is_file():
                    data = json.loads(meta.read_text(encoding='utf-8'))
                    if data.get('width') and data.get('height'):
                        quality = f"{data['width']} × {data['height']}"
                saved.append({'path':str(destination), 'source_name':video.name, 'quality':quality})
                self.set(job_id, files=json.dumps(saved, ensure_ascii=False))
                if not self.store.get(job_id)['cover']:
                    cover = self.cover_from_video(video, job_id)
                    if cover:
                        self.set(job_id, cover=str(cover))
            if failure:
                stage = '下载或合并'; raise failure
            if not saved:
                raise RuntimeError('引擎没有生成完整的视频文件')
            quality = ' · ' + saved[0]['quality'] if len(saved)==1 and saved[0]['quality'] else ''
            self.set(job_id, state='done', message=f'已保存 {len(saved)} 个视频{quality}', progress=100, finished=time.time(), detail='')
            # Only the known per-job staging directory is removed after publication.
            if folder.parent.resolve() == (self.store.root/'staging').resolve() and folder.name == job_id:
                try:
                    shutil.rmtree(folder)
                except OSError:
                    pass  # Completed media must stay successful if temporary cleanup fails.
        except Cancelled:
            saved = json.loads(self.store.get(job_id)['files'])
            self.set(job_id, state='paused' if self.pausing.is_set() else 'cancelled', message=('已暂停，可继续' if self.pausing.is_set() else '已取消') + (f'，已保留 {len(saved)} 个文件' if saved else ''), progress=-1, finished=0 if self.pausing.is_set() else time.time())
        except Exception as error:
            saved = json.loads(self.store.get(job_id)['files'])
            detail = f'XSave Windows {VERSION}\n{job["url"]}\n阶段：{stage}\n匿名访问，不读取浏览器账号\n\n'
            if stage != '解析' and attempts:
                detail += '\n\n'.join(attempts) + '\n\n'
            detail += str(error)[-16000:]
            message = friendly_error(error) + (f'（已保留 {len(saved)} 个文件）' if saved else '')
            self.set(job_id, state='failed', message=message, detail=detail, progress=-1, finished=time.time())
        finally:
            with self.process_lock:
                if self.deleting.is_set():
                    self.remove_job(job_id)
                self.current = None

    def download_images(self, job, info, folder, settings):
        note_id, images = photo.catalog(info)
        job_id = job['id'];output = Path(job['output_dir']) / ('XiaoHongShu_' + note_id)
        output.mkdir(parents=True, exist_ok=True)
        self.set(job_id, media_type='images', title=str(info.get('title') or '')[:350],
                 author=str(info.get('uploader') or ''), count=len(images), source='小红书', options='[]', selection='{}', detail='')
        cover = self.cover_from_url(info.get('thumbnail'), job_id, settings)
        if cover:self.set(job_id, cover=str(cover))
        saved = json.loads(job['files'])
        for index, item in enumerate(images):
            self.check()
            source_name = 'image-' + item['key']
            if any(f['source_name'] == source_name and Path(f['path']).is_file() for f in saved):continue
            self.set(job_id, state='downloading', progress=index*100/len(images), message=f'正在下载图片 {index+1} / {len(images)}')
            last = [0.0]
            def progress(count, total):
                if time.monotonic() - last[0] > 0.5:
                    last[0] = time.monotonic()
                    value = (index + (min(1, count/total) if total else 0))*100/len(images)
                    self.set(job_id, progress=value, message=f'正在下载图片 {index+1} / {len(images)}')
            def on_retry(attempt, total):
                self.set(job_id, progress=index*100/len(images),
                         message=f'图片 {index+1} / {len(images)} 连接中断，正在重试（第 {attempt}/{total} 次）')
            image = photo.download(item, folder/'images', proxy_value(settings), self.check, progress, on_retry)
            self.check()
            self.set(job_id, state='saving', message=f'正在保存图片 {index+1} / {len(images)}')
            destination = publish_file(image, output, f"{index+1:03d}.{photo.image_type(image)}", self.check)
            saved.append({'path':str(destination), 'source_name':source_name, 'quality':'图片', 'kind':'image'})
            self.set(job_id, files=json.dumps(saved, ensure_ascii=False))
        self.check()
        self.set(job_id, state='done', message=f'已保存 {len(images)} 张图片', progress=100, finished=time.time(), detail='')
        if folder.parent.resolve() == (self.store.root/'staging').resolve() and folder.name == job_id:
            try:shutil.rmtree(folder)
            except OSError:pass

    def cover_from_url(self, url, job_id, settings):
        url = thumbnail_url(url)
        if not safe_thumbnail(url):
            return None
        class Redirect(urllib.request.HTTPRedirectHandler):
            def redirect_request(self, req, fp, code, msg, headers, newurl):
                newurl = thumbnail_url(newurl)
                if not safe_thumbnail(newurl):
                    raise ValueError('Invalid thumbnail redirect')
                return super().redirect_request(req,fp,code,msg,headers,newurl)
        try:
            proxy = proxy_value(settings)
            if proxy.startswith('socks'):
                return None  # Local frame extraction will provide a cover after download.
            opener = urllib.request.build_opener(urllib.request.ProxyHandler({'http':proxy,'https':proxy} if proxy else {}), Redirect())
            with opener.open(urllib.request.Request(url, headers={'User-Agent':'XSave/1.0'}), timeout=10) as response:
                if not response.headers.get('Content-Type','').startswith('image/'):
                    return None
                data = response.read(6*1024*1024 + 1)
            if len(data) > 6*1024*1024:
                return None
            folder = self.store.root/'covers'; folder.mkdir(exist_ok=True)
            path = folder/(job_id+'.jpg'); path.write_bytes(data)
            return path
        except Exception:
            return None

    def cover_from_video(self, video, job_id):
        try:
            folder = self.store.root/'covers'; folder.mkdir(exist_ok=True)
            path = folder/(job_id+'.jpg')
            self.command([str(self.resources/'vendor/ffmpeg.exe'), '-hide_banner', '-loglevel', 'error',
                          '-nostdin', '-y', '-ss', '0', '-i', str(video), '-frames:v', '1', '-vf',
                          'scale=480:480:force_original_aspect_ratio=decrease', str(path)], timeout=20)
            return path if path.is_file() else None
        except Cancelled:
            raise
        except Exception:
            return None


def publish_file(source, folder, name, check=lambda: None):
    """Write beside destination and atomically publish without clobbering prior files."""
    source, folder = Path(source), Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    if Path(name).name != name:
        raise ValueError('Invalid output filename')
    partial = folder/('.xsave-' + uuid.uuid4().hex + '.partial')
    try:
        with source.open('rb') as inp, partial.open('xb') as out:
            while chunk := inp.read(1024*1024):
                check(); out.write(chunk)
            out.flush(); os.fsync(out.fileno())
        if partial.stat().st_size != source.stat().st_size:
            raise OSError('文件校验失败')
        check()
        for index in range(10000):
            suffix = '' if index==0 else f'_{index+1}'
            dest = folder/(Path(name).stem+suffix+Path(name).suffix)
            if dest.exists():
                # Makes publication idempotent if the process stopped just before
                # the SQLite commit; distinct same-name files are preserved.
                if dest.is_file() and dest.stat().st_size==source.stat().st_size:
                    def digest(p):
                        h=hashlib.sha256()
                        with p.open('rb') as f:
                            while b:=f.read(1024*1024):check();h.update(b)
                        return h.digest()
                    if digest(dest)==digest(source):
                        return dest
                continue
            try:
                if os.name == 'nt':
                    os.rename(partial, dest)  # Windows rename refuses an existing target.
                else:
                    os.link(partial, dest); partial.unlink()
                return dest
            except FileExistsError:
                continue
        raise OSError('同名文件过多，请更改保存目录')
    finally:
        partial.unlink(missing_ok=True)
