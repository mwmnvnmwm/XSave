"""Ordered, cancellable photo downloads. Only official XHS image CDNs are used."""
from pathlib import Path
import re
import time
import os
import subprocess
from urllib.parse import urlsplit, urljoin
import requests

MAX_BYTES = 100 * 1024 * 1024
MAX_ATTEMPTS = 3


class TemporaryTransferError(ValueError):
    """An interrupted response or temporary server failure may recover on reconnect."""


def retryable(error):
    message = str(error).lower()
    if 'certificate_verify_failed' in message or 'certificate verify failed' in message:
        return False
    if isinstance(error, requests.exceptions.SSLError):
        return any(part in message for part in ('unexpected_eof', 'eof occurred', 'eof occurred in violation',
                                                'ssleoferror', 'connection reset', 'connection aborted'))
    return isinstance(error, (requests.exceptions.ConnectionError, requests.exceptions.Timeout,
                              requests.exceptions.ChunkedEncodingError, TemporaryTransferError))


def retry_wait(seconds, check):
    deadline = time.monotonic() + seconds
    while True:
        check()
        remaining = deadline - time.monotonic()
        if remaining <= 0:return
        time.sleep(min(0.1, remaining))



def safe_url(value):
    try:
        p = urlsplit(value)
        if (p.scheme not in ('http', 'https') or p.username is not None or p.password is not None
                or p.port is not None or not p.hostname or '\\' in value
                or not (p.hostname.endswith('.xhscdn.com') or p.hostname == 'ci.xiaohongshu.com')):
            raise ValueError()
        return p._replace(scheme='https', fragment='').geturl()
    except (ValueError, TypeError):
        raise ValueError('图片地址不是支持的小红书图片 CDN') from None


def catalog(info):
    note = str(info.get('id') or '')
    images = info.get('xsave_images')
    if not re.fullmatch(r'[a-f0-9]{24}', note) or not isinstance(images, list) or not 1 <= len(images) <= 200:
        raise ValueError('图片列表不完整或超过单次 200 张限制')
    result = []
    for index, item in enumerate(images, 1):
        if not isinstance(item, dict) or item.get('index') != index or not re.fullmatch(r'[a-f0-9]{64}', str(item.get('key', ''))):
            raise ValueError('图片序号或标识不完整')
        result.append({'key': f"{index:03d}-{item['key']}", 'url': safe_url(item.get('url')), 'index': index})
    return note, result


def image_type(path):
    path = Path(path)
    size = path.stat().st_size
    if size < 12 or size > MAX_BYTES:
        raise ValueError('图片文件不完整或超过 100 MB')
    with path.open('rb') as f:
        head = f.read(32)
        f.seek(max(0, size - 16));tail = f.read()
    if head.startswith(b'\xff\xd8\xff') and tail.endswith(b'\xff\xd9'):
        return 'jpg'
    if head.startswith(b'\x89PNG\r\n\x1a\n') and tail[-8:-4] == b'IEND':
        return 'png'
    if head[:6] in (b'GIF87a', b'GIF89a') and tail.endswith(b';'):
        return 'gif'
    if head[:4] == b'RIFF' and head[8:12] == b'WEBP' and int.from_bytes(head[4:8], 'little') + 8 == size:
        return 'webp'
    if head[4:8] == b'ftyp' and head[8:12] in (b'avif', b'avis', b'heic', b'heix'):
        return 'avif' if head[8:12] in (b'avif', b'avis') else 'heic'
    raise ValueError('下载内容不是完整的受支持图片，请重试')


def native_curl():
    if os.name != 'nt':return None
    path = Path(os.environ.get('SystemRoot', r'C:\Windows')) / 'System32' / 'curl.exe'
    return path if path.is_file() else None


def _native_transfer(url, part, proxy, check, progress):
    executable = native_curl()
    if executable is None:raise ValueError('系统 HTTPS 下载组件不可用')
    headers = part.with_suffix('.headers')
    try:
        for hop in range(4):
            check();url = safe_url(url)
            headers.unlink(missing_ok=True);part.unlink(missing_ok=True)
            args = [str(executable), '--disable', '--silent', '--show-error', '--globoff',
                    '--proxy', proxy, '--noproxy', '' if proxy else '*',
                    '--proto', '=https', '--connect-timeout', '10', '--max-time', '120',
                    '--max-filesize', str(MAX_BYTES), '--user-agent', 'Mozilla/5.0',
                    '--referer', 'https://www.xiaohongshu.com/', '--header', 'Accept-Encoding: identity',
                    '--dump-header', str(headers), '--output', str(part), '--write-out', '%{http_code}', '--url', url]
            # No --location: inspect each redirect before connecting to its target.
            # --disable ignores .curlrc; native certificate checks remain enabled.
            process = subprocess.Popen(args, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                       creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
            started = time.monotonic()
            try:
                while process.poll() is None:
                    check()
                    size = part.stat().st_size if part.exists() else 0
                    if size > MAX_BYTES:raise ValueError('单张图片超过 100 MB')
                    if headers.exists() and headers.stat().st_size > 65536:raise ValueError('图片响应头过大')
                    if time.monotonic() - started > 125:raise requests.exceptions.Timeout('系统 HTTPS 下载超时')
                    progress(size, 0);time.sleep(0.1)
                output, errors = process.communicate(timeout=2)
                check()
                if process.returncode:
                    detail = errors.decode('utf-8', 'replace')[-1500:]
                    if process.returncode in (51, 60, 77, 83, 90):
                        raise requests.exceptions.SSLError('certificate verify failed: '+detail)
                    if process.returncode == 28:raise requests.exceptions.Timeout(detail)
                    if process.returncode in (5, 6, 7, 18, 35, 52, 55, 56):
                        raise requests.exceptions.ConnectionError('系统 HTTPS 连接中断：'+detail)
                    raise ValueError('系统 HTTPS 下载失败：'+detail)
            finally:
                if process.poll() is None:process.kill()
                process.communicate(timeout=5)
            if headers.stat().st_size > 65536:raise ValueError('图片响应头过大')
            fields = {}
            for line in headers.read_text(encoding='iso-8859-1').splitlines():
                if line.startswith('HTTP/'):fields = {}
                elif ':' in line:
                    key, value = line.split(':', 1);fields[key.strip().lower()] = value.strip()
            status = int(output.strip())
            if status in (301, 302, 303, 307, 308):
                location = fields.get('location')
                if not location:raise ValueError('图片跳转地址缺失')
                url = safe_url(urljoin(url, location));continue
            if status in (408, 500, 502, 503, 504):
                raise TemporaryTransferError(f'图片服务器暂时不可用（HTTP {status}），请稍后重试')
            if status != 200:raise ValueError(f'图片下载 HTTP {status}，请重试以刷新地址')
            size = part.stat().st_size
            if size > MAX_BYTES:raise ValueError('单张图片超过 100 MB')
            total = int(fields.get('content-length') or 0)
            if total and total != size:raise TemporaryTransferError('图片文件传输不完整，请重试')
            progress(size, total);return
        raise ValueError('图片跳转次数过多')
    finally:
        headers.unlink(missing_ok=True)


def _transfer(url, part, proxy, check, progress):
    # A fresh session reconnects after a broken TLS tunnel; never weaken TLS verification
    # or silently change the user's proxy route to work around a network failure.
    with requests.Session() as session:
        session.trust_env = False
        session.verify = True
        session.proxies = {'http': proxy, 'https': proxy} if proxy else {}
        session.resolve_redirects = lambda *a, **kw: iter(())
        for hop in range(4):
            check()
            with session.get(url, headers={'User-Agent': 'Mozilla/5.0', 'Referer': 'https://www.xiaohongshu.com/',
                                          'Accept-Encoding': 'identity'}, allow_redirects=False, stream=True, timeout=(10, 10)) as response:
                check()
                if response.status_code in (301, 302, 303, 307, 308):
                    location = response.headers.get('Location')
                    if not location:raise ValueError('图片跳转地址缺失')
                    url = safe_url(urljoin(url, location));continue
                if response.status_code in (408, 500, 502, 503, 504):
                    raise TemporaryTransferError(f'图片服务器暂时不可用（HTTP {response.status_code}），请稍后重试')
                if response.status_code != 200:
                    raise ValueError(f'图片下载 HTTP {response.status_code}，请重试以刷新地址')
                total = int(response.headers.get('Content-Length') or 0)
                if total > MAX_BYTES:raise ValueError('单张图片超过 100 MB')
                count = 0
                with part.open('wb') as out:
                    for chunk in response.iter_content(128 * 1024):
                        check();count += len(chunk)
                        if count > MAX_BYTES:raise ValueError('单张图片超过 100 MB')
                        out.write(chunk);progress(count, total)
                check()
                if total and not response.headers.get('Content-Encoding') and total != count:
                    raise TemporaryTransferError('图片文件传输不完整，请重试')
                return
        raise ValueError('图片跳转次数过多')


def download(item, folder, proxy, check, progress=lambda *_: None, on_retry=lambda *_: None):
    folder = Path(folder)
    key = item['key']
    if not re.fullmatch(r'\d{3}-[a-f0-9]{64}', key):
        raise ValueError('Invalid image cache key')
    check();folder.mkdir(parents=True, exist_ok=True)
    for ext in ('jpg', 'png', 'gif', 'webp', 'avif', 'heic'):
        ready = folder / (key + '.' + ext)
        if ready.is_file():
            try:
                if image_type(ready) == ext:return ready
            except ValueError:
                pass
    part = folder / (key + '.part')
    url = safe_url(item['url'])
    use_native = False
    try:
        for attempt in range(1, MAX_ATTEMPTS + 1):
            check()
            try:
                transfer = _native_transfer if use_native else _transfer
                transfer(url, part, proxy, check, progress)
                ext = image_type(part);ready = folder / (key + '.' + ext)
                check();part.replace(ready);return ready
            except Exception as error:
                check()
                if not retryable(error):raise
                part.unlink(missing_ok=True)
                if attempt == MAX_ATTEMPTS:
                    route = '使用代理' if proxy else '直接连接'
                    raise ValueError(f'图片连接在 {MAX_ATTEMPTS} 次尝试后仍失败（{route}）。原始错误：{error}') from error
                if isinstance(error, requests.exceptions.SSLError) and native_curl() is not None:
                    use_native = True
                on_retry(attempt + 1, MAX_ATTEMPTS)
                retry_wait(attempt, check)
    finally:
        part.unlink(missing_ok=True)
