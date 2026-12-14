"""Offline regression tests using the bundled engine and production plugin."""
import copy
import importlib.util
import json
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'app/src/main/res/raw/ytdlp'))
from yt_dlp import YoutubeDL
from yt_dlp.utils import ExtractorError

spec = importlib.util.spec_from_file_location('xsave_fx', ROOT / 'app/src/main/assets/plugins/xsave/yt_dlp_plugins/extractor/xsave_fx.py')
plugin = importlib.util.module_from_spec(spec)
spec.loader.exec_module(plugin)
TWEET = '123456789'
BASE = 'https://video.twimg.com/amplify_video/123/vid/avc1/'


def fixture():
    return {'code': 200, 'tweet': {'id': TWEET, 'text': 'Fixture', 'author': {'name': 'Author'},
        'media': {'videos': [{'id': '987654321', 'thumbnail_url': 'https://pbs.twimg.com/a.jpg',
            'variants': [
                {'url': BASE + '640x360/a.mp4', 'bitrate': 500000},
                {'url': BASE + '1920x1080/b.mp4', 'bitrate': 5000000},
                {'url': 'https://video.twimg.com/test.m3u8'},
            ]}]}}}


class FallbackTest(unittest.TestCase):
    def extract(self, data, hls=None):
        ie = plugin.XSaveFxIE(YoutubeDL({'quiet': True}))
        ie._download_json = lambda *a, **kw: data
        ie._extract_m3u8_formats = lambda *a, **kw: hls or []
        result = ie._real_extract('xsave-fx:' + TWEET)
        result.update(extractor='xsave:fx', extractor_key='XSaveFx')
        return result

    def test_url_boundaries(self):
        for value in ('http://video.twimg.com/a.mp4', 'https://video.twimg.com.evil.test/a',
                      'https://evil.test/a', 'https://user@video.twimg.com/a',
                      'https://video.twimg.com:444/a', 'file:///etc/passwd', None):
            self.assertIsNone(plugin.cdn_url(value))
        self.assertIsNotNone(plugin.cdn_url(BASE + 'a.mp4'))
        self.assertIsNone(plugin.cdn_url('https://pbs.twimg.com/a.mp4'))
        self.assertIsNotNone(plugin.cdn_url('https://pbs.twimg.com/a.jpg', thumbnail=True))

    def test_multi_video_and_metadata(self):
        data = fixture()
        second = copy.deepcopy(data['tweet']['media']['videos'][0])
        second['id'] = '987654322'
        data['tweet']['media']['videos'].append(second)
        result = self.extract(data)
        self.assertEqual(len(result['entries']), 2)
        self.assertEqual(result['entries'][1]['id'], '987654322')
        self.assertEqual(result['entries'][0]['thumbnail'], 'https://pbs.twimg.com/a.jpg')
        self.assertEqual(result['entries'][0]['uploader'], 'Author')

    def test_hls_can_win_quality_selection(self):
        result = self.extract(fixture(), [{'format_id': 'hls-4k',
            'url': 'https://video.twimg.com/4k.m3u8', 'width': 3840, 'height': 2160,
            'ext': 'mp4', 'vcodec': 'avc1', 'acodec': 'aac'}])
        with YoutubeDL({'quiet': True, 'skip_download': True, 'format': 'bestvideo*+bestaudio/best',
                        'format_sort_force': True, 'format_sort': ['res', 'fps', 'br']}) as ydl:
            selected = ydl.process_ie_result(result, download=False)['entries'][0]
        self.assertEqual(selected['format_id'], 'hls-4k')

    def test_reject_mismatched_tweet_and_missing_formats(self):
        data = fixture(); data['tweet']['id'] = '222222'
        with self.assertRaises(ExtractorError): self.extract(data)
        data = fixture(); data['tweet']['media']['videos'][0]['variants'] = []
        with self.assertRaises(ExtractorError): self.extract(data)

    def test_ignores_untrusted_media_urls(self):
        data = fixture()
        data['tweet']['media']['videos'][0]['variants'].append({'url': 'https://evil.test/a.mp4'})
        result = self.extract(data, [{'url': 'https://evil.test/index.m3u8'}])
        self.assertEqual(len(result['entries'][0]['formats']), 2)

    def test_saved_playlist_survives_download_reload(self):
        # VideoMetadata.downloadInfo flattens entries before --load-info-json.
        # Default cleaning then removes stale selected formats, retaining all videos.
        data = self.extract(fixture())
        data['entries'].append(copy.deepcopy(data['entries'][0]))
        data['entries'][1]['id'] = '987654322'
        with tempfile.TemporaryDirectory(dir=ROOT / 'tests') as folder:
            path = Path(folder) / 'resolved.json'
            for entry in data['entries']:
                entry['requested_downloads'] = [{'url': 'https://invalid.test/stale'}]
            path.write_text(json.dumps(data['entries']), encoding='utf-8')
            with YoutubeDL({'quiet': True, 'simulate': True}) as ydl:
                processed = []
                ydl.process_info = lambda info: processed.append(info['id'])
                self.assertEqual(ydl.download_with_info_file(str(path)), 0)
                self.assertEqual(processed, ['987654321', '987654322'])


if __name__ == '__main__': unittest.main()
