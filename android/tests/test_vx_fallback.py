"""Offline VxTwitter contract tests. No real posts or media are embedded here."""
import copy
import importlib.util
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'app/src/main/res/raw/ytdlp'))
from yt_dlp import YoutubeDL
from yt_dlp.utils import ExtractorError

PLUGIN = ROOT / 'app/src/main/assets/plugins/xsave/yt_dlp_plugins/extractor/xsave_vx.py'
spec = importlib.util.spec_from_file_location('xsave_vx', PLUGIN)
plugin = importlib.util.module_from_spec(spec)
spec.loader.exec_module(plugin)
TWEET = '123456789'


def fixture():
    return {'tweetID': TWEET, 'text': 'Fixture video', 'user_name': 'Author', 'date_epoch': 1234567890,
            'media_extended': [{'id_str': '987654321', 'type': 'video', 'duration_millis': 12340,
                'url': 'https://video.twimg.com/amplify_video/123/vid/avc1/1280x720/test.mp4',
                'thumbnail_url': 'https://pbs.twimg.com/test.jpg', 'size': {'width': 1920, 'height': 1080}}]}


class VxFallbackTest(unittest.TestCase):
    def extract(self, data):
        ie = plugin.XSaveVxIE(YoutubeDL({'quiet': True}))
        def download(url, *args, **kwargs):
            self.assertEqual(url, 'https://api.vxtwitter.com/Twitter/status/' + TWEET)
            return data
        ie._download_json = download
        return ie._real_extract('xsave-vx:' + TWEET)

    def test_single_returned_format_is_explicit_and_url_dimensions_win(self):
        entry = self.extract(fixture())['entries'][0]
        self.assertEqual(entry['duration'], 12.34)
        self.assertEqual(len(entry['formats']), 1)
        f = entry['formats'][0]
        self.assertEqual((f['width'], f['height']), (1280, 720))
        self.assertEqual(f['format_id'], 'vx-provided')
        self.assertIn('单一格式', f['format_note'])

    def test_keeps_all_videos_ignores_images(self):
        data = fixture()
        data['media_extended'].append({'type': 'image', 'url': 'https://pbs.twimg.com/photo.jpg'})
        second = copy.deepcopy(data['media_extended'][0]);second['id_str'] = '987654322'
        data['media_extended'].append(second)
        result = self.extract(data)
        self.assertEqual([v['id'] for v in result['entries']], ['987654321', '987654322'])

    def test_rejects_wrong_or_unavailable_post(self):
        for data in (None, [], {}, {'code': 404}, dict(fixture(), tweetID='111111111'),
                     dict(fixture(), media_extended=[]), dict(fixture(), media_extended={})):
            with self.assertRaises(ExtractorError):self.extract(data)

    def test_rejects_offsite_or_invalid_video_and_does_not_drop_it(self):
        for url in ('http://video.twimg.com/a.mp4', 'https://video.twimg.com.evil/a.mp4',
                    'https://user@video.twimg.com/a.mp4', 'https://video.twimg.com:444/a.mp4',
                    'file:///tmp/a.mp4', 'https://pbs.twimg.com/a.mp4', 'https://video.twimg.com/a.m3u8', None):
            data = fixture();second = copy.deepcopy(data['media_extended'][0]);second['url'] = url
            data['media_extended'].append(second)
            with self.assertRaises(ExtractorError):self.extract(data)

    def test_invalid_thumbnail_and_media_id_do_not_escape(self):
        data = fixture();video = data['media_extended'][0]
        video['thumbnail_url'] = 'https://evil.example/a.jpg';video['id_str'] = '../bad'
        entry = self.extract(data)['entries'][0]
        self.assertIsNone(entry['thumbnail']);self.assertEqual(entry['id'], TWEET + '_1')

    def test_animated_gif_and_missing_dimensions(self):
        data = fixture();video = data['media_extended'][0]
        video.update(type='animated_gif', url='https://video.twimg.com/tweet_video/fixture.mp4', size=None)
        self.assertIsNone(self.extract(data)['entries'][0]['formats'][0]['width'])

    def test_desktop_and_android_plugins_match(self):
        other = ROOT.parent / 'plugins/xsave/yt_dlp_plugins/extractor/xsave_vx.py'
        self.assertEqual(PLUGIN.read_text(encoding='utf-8'), other.read_text(encoding='utf-8'))


if __name__ == '__main__':unittest.main()
