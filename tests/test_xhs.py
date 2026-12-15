import sys
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch, MagicMock
from urllib.parse import quote

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from xsave.core import parse_video, Cancelled, Store, Downloader
from xsave.xhs import resolve, resolve_share, target

SHORT = 'https://xhslink.com/o/Test123'
NOTE = 'http://www.xiaohongshu.com/discovery/item/0123456789abcdef01234567?track=remove&xsec_token=Ab+C%2Fde%3D=&xsec_source=app_share'
EXPECTED = 'https://www.xiaohongshu.com/explore/0123456789abcdef01234567?xsec_token=Ab+C%2Fde%3D=&xsec_source=app_share'


class XhsTests(unittest.TestCase):
    def test_first_note_stops_redirects_and_keeps_token(self):
        fetch = MagicMock(return_value=NOTE)
        self.assertEqual(resolve(SHORT, parse_video, lambda: None, fetch), EXPECTED)
        self.assertEqual(fetch.call_count, 1)
        self.assertEqual(fetch.call_args.args[0], SHORT)
        self.assertTrue(0 < fetch.call_args.args[1] <= 8)

    def test_login_unwraps_exactly_one_layer(self):
        login = 'https://www.xiaohongshu.com/login?redirectPath=' + quote(NOTE, safe='')
        self.assertEqual(target(login, parse_video), EXPECTED)
        self.assertEqual(target(login.replace('%2B', '+'), parse_video), EXPECTED)
        self.assertEqual(target('https://www.xiaohongshu.com/login?redirectPath=' + quote(NOTE[NOTE.index('/discovery'):], safe=''), parse_video), EXPECTED)

    def test_relative_and_loop_limits(self):
        fetch = MagicMock(side_effect=['/o/Next', NOTE])
        self.assertEqual(resolve(SHORT, parse_video, lambda: None, fetch), EXPECTED)
        self.assertEqual(fetch.call_args.args[0], 'https://xhslink.com/o/Next')
        for fetch in (MagicMock(return_value=SHORT), MagicMock(return_value=None),
                      MagicMock(side_effect=['/o/Next' + str(i) for i in range(5)])):
            with self.assertRaises(ValueError):
                resolve(SHORT, parse_video, lambda: None, fetch)
            self.assertLessEqual(fetch.call_count, 4)

    def test_unsafe_targets_never_requested(self):
        for value in ('https://evil.example/a', 'http://127.0.0.1/', 'file:///tmp/a',
                      'https://xhslink.com:443/o/Test', 'https://user@xhslink.com/o/Test',
                      'https://xhslink.com.evil/o/Test', 'https://www.xiaohongshu.com/login',
                      'https://www.xiaohongshu.com/login?redirectPath=%2F%2Fevil.example',
                      'https://www.xiaohongshu.com/login?redirectPath=https%3A%2F%2Fevil.example',
                      'https://www.xiaohongshu.com/login?redirectPath=a&redirectPath=b',
                      EXPECTED + '&xsec_token=duplicate'):
            fetch = MagicMock(return_value=value)
            with self.subTest(value=value), self.assertRaises(ValueError):
                resolve(SHORT, parse_video, lambda: None, fetch)
            self.assertEqual(fetch.call_count, 1)

    def test_cancel_before_and_after_response(self):
        for check in (MagicMock(side_effect=Cancelled), MagicMock(side_effect=[None, Cancelled])):
            fetch = MagicMock(return_value=NOTE)
            with self.assertRaises(Cancelled):
                resolve(SHORT, parse_video, check, fetch)
            self.assertLessEqual(fetch.call_count, 1)

    def test_deadline_and_network_timeout(self):
        fetch = MagicMock()
        with patch('xsave.xhs.time.monotonic', side_effect=[0, 31]), self.assertRaises(TimeoutError):
            resolve(SHORT, parse_video, lambda: None, fetch)
        fetch.assert_not_called()
        with self.assertRaises(TimeoutError):
            resolve(SHORT, parse_video, lambda: None, MagicMock(side_effect=TimeoutError))

    def test_http_adapter_obeys_proxy_and_disables_redirects_credentials(self):
        for proxy in ('', 'http://127.0.0.1:7890', 'socks5h://127.0.0.1:7890'):
            with patch('requests.Session') as factory:
                session = factory.return_value.__enter__.return_value
                response = session.get.return_value.__enter__.return_value
                response.status_code = 302
                response.headers = {'Location': NOTE}
                self.assertEqual(resolve_share(SHORT, proxy, parse_video, lambda: None), EXPECTED)
                self.assertFalse(session.trust_env)
                self.assertEqual(session.proxies, {'http': proxy, 'https': proxy} if proxy else {})
                self.assertFalse(session.get.call_args.kwargs['allow_redirects'])
                self.assertTrue(session.get.call_args.kwargs['stream'])
                session.cookies.clear.assert_called_once()

    def test_downloader_passes_resolved_note_to_engine_and_keeps_original(self):
        class Fake(Downloader):
            def command(self, args, on_line=None, timeout=0):
                self.args = args
                raise RuntimeError('fixture stops before download')
        with tempfile.TemporaryDirectory() as temp, patch('xsave.core.resolve_share', return_value=EXPECTED) as resolver:
            store = Store(temp)
            store.save_settings({'proxy_mode': 'direct'})
            job, _ = store.add(SHORT, temp)
            dl = Fake(store)
            dl.run(job)
            self.assertEqual(dl.args[-1], 'xsave-xhs:' + EXPECTED)
            self.assertEqual(store.get(job)['url'], SHORT)
            self.assertEqual(resolver.call_args.args[:2], (SHORT, ''))
            store.close()


if __name__ == '__main__':
    unittest.main()
