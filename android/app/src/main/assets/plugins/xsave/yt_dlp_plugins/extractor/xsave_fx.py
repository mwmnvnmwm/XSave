"""Opt-in FxTwitter metadata fallback. Media always comes from X's CDN."""
import re
from urllib.parse import urlsplit

from yt_dlp.extractor.common import InfoExtractor
from yt_dlp.utils import ExtractorError, int_or_none, float_or_none


def cdn_url(value, thumbnail=False):
    if not isinstance(value, str):
        return None
    try:
        parsed = urlsplit(value)
        hosts = ('video.twimg.com', 'pbs.twimg.com') if thumbnail else ('video.twimg.com',)
        if (parsed.scheme == 'https' and parsed.hostname in hosts
                and parsed.port in (None, 443) and not parsed.username and not parsed.password):
            return value
    except ValueError:
        pass
    return None


class XSaveFxIE(InfoExtractor):
    IE_NAME = 'xsave:fx'
    _VALID_URL = r'xsave-fx:(?P<id>\d{5,25})$'

    def _real_extract(self, url):
        tweet_id = self._match_id(url)
        data = self._download_json(
            f'https://api.fxtwitter.com/status/{tweet_id}', tweet_id,
            note='Fetching optional FxTwitter metadata')
        if not isinstance(data, dict) or data.get('code') != 200:
            raise ExtractorError('FxTwitter metadata unavailable', expected=True)
        tweet = data.get('tweet') or {}
        if str(tweet.get('id')) != tweet_id:
            raise ExtractorError('FxTwitter returned a different tweet', expected=True)
        videos = (tweet.get('media') or {}).get('videos') or []
        if not videos:
            raise ExtractorError('FxTwitter returned no video metadata', expected=True)
        author = tweet.get('author') or {}
        title = (tweet.get('text') or f'X video {tweet_id}')[:250]
        entries = []
        for index, video in enumerate(videos, 1):
            media_id = str(video.get('id') or f'{tweet_id}_{index}')
            if not re.fullmatch(r'[0-9_]+', media_id):
                media_id = f'{tweet_id}_{index}'
            formats, seen = [], set()
            variants = video.get('variants') or video.get('formats') or []
            for variant in variants:
                media_url = cdn_url(variant.get('url'))
                if not media_url or media_url in seen:
                    continue
                seen.add(media_url)
                path = urlsplit(media_url).path
                if path.endswith('.m3u8'):
                    # Include HLS streams as well as MP4; the common quality policy
                    # can then choose a higher-resolution or higher-frame-rate stream.
                    hls = self._extract_m3u8_formats(
                        media_url, media_id, 'mp4', m3u8_id='hls', fatal=True)
                    formats.extend(f for f in hls if cdn_url(f.get('url')))
                elif path.endswith('.mp4'):
                    size = re.search(r'/(\d+)x(\d+)/', path)
                    formats.append({
                        'format_id': f'http-{len(formats)}', 'url': media_url,
                        'ext': 'mp4', 'tbr': float_or_none(variant.get('bitrate'), scale=1000),
                        'width': int(size[1]) if size else None,
                        'height': int(size[2]) if size else None,
                    })
            # Do not silently fall back to a single preview URL: it might be lower quality.
            if not formats:
                raise ExtractorError('FxTwitter returned no usable video formats', expected=True)
            self._remove_duplicate_formats(formats)
            entries.append({
                'id': media_id, 'title': title if len(videos) == 1 else f'{title} [{index}]',
                'uploader': author.get('name'), 'uploader_id': author.get('screen_name'),
                'webpage_url': f'https://x.com/i/status/{tweet_id}',
                'thumbnail': cdn_url(video.get('thumbnail_url'), thumbnail=True),
                'duration': float_or_none(video.get('duration')),
                'timestamp': int_or_none(tweet.get('created_timestamp')),
                'formats': formats,
            })
        return self.playlist_result(entries, tweet_id, title)
