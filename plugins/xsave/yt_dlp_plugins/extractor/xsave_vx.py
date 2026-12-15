"""Separately opted-in VxTwitter fallback; only original X CDN media is accepted."""
import re
from urllib.parse import urlsplit

from yt_dlp.extractor.common import InfoExtractor
from yt_dlp.utils import ExtractorError, float_or_none, int_or_none


def cdn_url(value, thumbnail=False):
    if not isinstance(value, str):
        return None
    try:
        parsed = urlsplit(value)
        hosts = ('pbs.twimg.com', 'video.twimg.com') if thumbnail else ('video.twimg.com',)
        if (parsed.scheme == 'https' and parsed.hostname in hosts
                and parsed.port in (None, 443) and parsed.username is None and parsed.password is None):
            return value
    except ValueError:
        pass
    return None


class XSaveVxIE(InfoExtractor):
    IE_NAME = 'xsave:vx'
    _VALID_URL = r'xsave-vx:(?P<id>\d{5,25})$'

    def _real_extract(self, url):
        tweet_id = self._match_id(url)
        data = self._download_json(
            f'https://api.vxtwitter.com/Twitter/status/{tweet_id}', tweet_id,
            note='Fetching optional VxTwitter metadata', expected_status=404)
        if not isinstance(data, dict) or str(data.get('tweetID')) != tweet_id:
            raise ExtractorError('VxTwitter metadata unavailable or returned a different tweet; this does not prove the post was deleted', expected=True)
        media = data.get('media_extended')
        if not isinstance(media, list):
            raise ExtractorError('VxTwitter returned no video metadata', expected=True)
        videos = [item for item in media if isinstance(item, dict) and item.get('type') in ('video', 'gif', 'animated_gif')]
        if not videos:
            raise ExtractorError('VxTwitter returned no video metadata', expected=True)
        entries = []
        title = str(data.get('text') or f'X video {tweet_id}')[:250]
        for index, video in enumerate(videos, 1):
            media_url = cdn_url(video.get('url'))
            if not media_url or not urlsplit(media_url).path.endswith('.mp4'):
                # Fail the playlist instead of silently losing videos or trusting an off-site preview.
                raise ExtractorError('VxTwitter returned no usable original CDN video', expected=True)
            media_id = str(video.get('id_str') or '')
            if not re.fullmatch(r'\d{5,25}', media_id):
                media_id = f'{tweet_id}_{index}'
            dimensions = re.search(r'/(\d+)x(\d+)/', urlsplit(media_url).path)
            size = video.get('size') if isinstance(video.get('size'), dict) else {}
            width = int(dimensions[1]) if dimensions else int_or_none(size.get('width'))
            height = int(dimensions[2]) if dimensions else int_or_none(size.get('height'))
            entries.append({
                'id': media_id, 'title': title if len(videos) == 1 else f'{title} [{index}]',
                'uploader': data.get('user_name'), 'uploader_id': data.get('user_screen_name'),
                'webpage_url': f'https://x.com/i/status/{tweet_id}',
                'thumbnail': cdn_url(video.get('thumbnail_url'), thumbnail=True),
                'duration': float_or_none(video.get('duration_millis'), scale=1000) or None,
                'timestamp': int_or_none(data.get('date_epoch')),
                'formats': [{'format_id': 'vx-provided', 'url': media_url, 'ext': 'mp4',
                             'width': width, 'height': height, 'format_note': 'VxTwitter 提供的单一格式'}],
            })
        return self.playlist_result(entries, tweet_id, title)
