"""Resolve official share redirects without navigating into the login page."""
import time
from urllib.parse import urlsplit, urljoin, unquote


def target(value, parse):
    for depth in range(2):
        try:
            p = urlsplit(value)
            note_host = p.hostname in ('www.xiaohongshu.com', 'xiaohongshu.com')
            if (len(value) > 32768 or '\\' in value or any(c.isspace() or ord(c) < 32 for c in value)
                    or p.scheme not in ('http', 'https') or p.username is not None
                    or p.password is not None or p.port is not None
                    or not (note_host or p.hostname in ('xhslink.com', 'www.xhslink.com'))):
                raise ValueError()
            if depth == 0 and note_host and p.path == '/login':
                nested = [part[13:] for part in p.query.split('&') if part.startswith('redirectPath=')]
                if len(nested) != 1:
                    raise ValueError()
                # One decode only. Unlike parse_qs, this preserves a literal '+'.
                value = unquote(nested[0], errors='strict')
                if value.startswith('/') and not value.startswith('//'):
                    value = 'https://www.xiaohongshu.com' + value
                continue
            canonical = parse(value)
            if not canonical or not canonical.startswith(('https://www.xiaohongshu.com/explore/', 'https://xhslink.com/')):
                raise ValueError()
            if depth == 1 and not canonical.startswith('https://www.xiaohongshu.com/explore/'):
                raise ValueError()
            return canonical
        except (ValueError, UnicodeError):
            raise ValueError('小红书短链接跳转地址无效，请重新复制分享链接') from None
    raise ValueError('小红书短链接跳转地址无效，请重新复制分享链接')


def resolve(url, parse, check, fetch):
    seen = set()
    deadline = time.monotonic() + 30
    for hop in range(5):
        check()
        url = target(url, parse)
        if url.startswith('https://www.xiaohongshu.com/explore/'):
            return url
        if url in seen or hop == 4:
            raise ValueError('小红书短链接跳转循环或次数过多')
        seen.add(url)
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise TimeoutError('小红书短链接解析 timeout，请稍后重试')
        location = fetch(url, min(8, remaining))
        check()
        if not location:
            raise ValueError('小红书短链接未返回帖子地址，请重新复制分享链接')
        url = urljoin(url, location)


def resolve_share(url, proxy, parse, check):
    if not url.startswith('https://xhslink.com/'):
        return url
    import requests
    with requests.Session() as session:
        # Use only the app's selected proxy; do not read .netrc or ambient credentials.
        session.trust_env = False
        session.proxies = {'http': proxy, 'https': proxy} if proxy else {}
        # Requests otherwise prepares response.next and drains redirect bodies,
        # even with allow_redirects=False. We only need the Location header.
        session.resolve_redirects = lambda *args, **kwargs: iter(())

        def fetch(current, timeout):
            session.cookies.clear()
            try:
                with session.get(current, headers={'User-Agent': 'Mozilla/5.0'},
                                 allow_redirects=False, stream=True, timeout=timeout) as response:
                    if response.status_code not in (301, 302, 303, 307, 308):
                        raise ValueError(f'小红书短链接未返回帖子地址（HTTP {response.status_code}），请重新复制分享链接')
                    return response.headers.get('Location')
            except requests.RequestException as error:
                check()
                reason = error.args[0] if error.args else error
                reason = getattr(reason, 'reason', reason)
                cause = getattr(reason, '__cause__', None)
                diagnostic = '/'.join(type(e).__name__ for e in (error, reason, cause) if e is not None)
                code = getattr(cause, 'winerror', None) or getattr(cause, 'errno', None)
                raise RuntimeError('小红书短链接网络连接失败，请检查网络和代理后重试（' + diagnostic +
                                   (':' + str(code) if code else '') + '）') from None

        return resolve(url, parse, check, fetch)
