"""XHS gallery metadata for XSave; videos retain the built-in extractor."""
import hashlib
from urllib.parse import urlsplit

from yt_dlp.extractor.common import InfoExtractor
from yt_dlp.utils import ExtractorError, js_to_json


def image_url(value):
    if not isinstance(value, str) or len(value) > 16384:
        return None
    if value.startswith('//'):
        value = 'https:' + value
    try:
        p = urlsplit(value)
        if (p.scheme not in ('https', 'http') or p.username is not None or p.password is not None
                or p.port is not None or not p.hostname
                or not (p.hostname.endswith('.xhscdn.com') or p.hostname == 'ci.xiaohongshu.com')):
            return None
        return p._replace(scheme='https', fragment='').geturl()
    except ValueError:
        return None


def gallery(note, note_id):
    if not isinstance(note, dict) or str(note.get('noteId')) != note_id:
        raise ExtractorError('小红书返回的帖子信息不完整或编号不匹配', expected=True)
    images = note.get('imageList')
    # Video posts also contain a cover. It is not a photo gallery.
    if note.get('type') == 'video' and (not isinstance(images, list) or len(images) <= 1):
        return None
    if note.get('type') not in ('normal', 'video') or not isinstance(images, list) or not images:
        raise ExtractorError('小红书帖子没有可下载的图片或视频', expected=True)
    if len(images) > 200:
        raise ExtractorError('小红书图片数量超过单次 200 张限制', expected=True)
    result = []
    for index, image in enumerate(images, 1):
        if not isinstance(image, dict):
            raise ExtractorError(f'小红书第 {index} 张图片信息缺失', expected=True)
        info = image.get('infoList') if isinstance(image.get('infoList'), list) else []
        # Use provided detail URLs; never invent a higher-resolution or unsigned URL.
        candidates = [image.get('urlDefault')]
        candidates += [v.get('url') for v in info if isinstance(v, dict) and v.get('imageScene') in ('WB_DFT', 'H5_DTL')]
        candidates += [image.get('url')]
        selected = next((safe for value in candidates if (safe := image_url(value))), None)
        if not selected:
            raise ExtractorError(f'小红书第 {index} 张图片没有有效的原站地址，请重新复制分享链接', expected=True)
        identity = image.get('fileId') or urlsplit(selected).path.rsplit('/', 1)[-1].split('!')[0]
        key = hashlib.sha256(str(identity).encode('utf-8')).hexdigest()
        result.append({'index': index, 'key': key, 'url': selected})
    return result


class XSaveXhsIE(InfoExtractor):
    IE_NAME = 'xsave:xhs'
    _VALID_URL = r'xsave-xhs:(?P<url>https://www\.xiaohongshu\.com/explore/(?P<id>[a-f0-9]{24})(?:\?[^\s]*)?)$'

    def _real_extract(self, url):
        match = self._match_valid_url(url)
        note_id, original = match.group('id', 'url')
        mobile = original.replace('/explore/', '/discovery/item/', 1)
        webpage = self._download_webpage(mobile, note_id, fatal=False, headers={
            'User-Agent': 'Mozilla/5.0 (Linux; Android 13) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Mobile Safari/537.36',
            'Referer': 'https://www.xiaohongshu.com/',
        })
        state = self._search_json(r'window\.__INITIAL_STATE__\s*=', webpage or '', 'initial state', note_id, transform_source=js_to_json, fatal=False, default={})
        note = ((state.get('noteData') or {}).get('data') or {}).get('noteData')
        if not isinstance(note, dict):
            note = (((state.get('note') or {}).get('noteDetailMap') or {}).get(note_id) or {}).get('note')
        if not isinstance(note, dict):
            return self.url_result(original, ie='XiaoHongShu', video_id=note_id)
        images = gallery(note, note_id)
        if images is None:
            return self.url_result(original, ie='XiaoHongShu', video_id=note_id)
        user = note.get('user') if isinstance(note.get('user'), dict) else {}
        return self.playlist_result(
            [], note_id, str(note.get('title') or note.get('desc') or f'小红书图片 {note_id}')[:350],
            xsave_media_type='images', xsave_images=images,
            uploader=str(user.get('nickname') or user.get('nickName') or ''), thumbnail=images[0]['url'])
