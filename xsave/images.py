"""Ordered, cancellable photo downloads. Only official XHS image CDNs are used."""
from pathlib import Path
import re
from urllib.parse import urlsplit, urljoin
import requests

MAX_BYTES = 100 * 1024 * 1024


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


def download(item, folder, proxy, check, progress=lambda *_: None):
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
    try:
        with requests.Session() as session:
            session.trust_env = False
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
                        raise ValueError('图片文件传输不完整，请重试')
                    ext = image_type(part);ready = folder / (key + '.' + ext)
                    part.replace(ready);return ready
            raise ValueError('图片跳转次数过多')
    finally:
        part.unlink(missing_ok=True)
