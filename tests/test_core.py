import json
from pathlib import Path
import sys
import tempfile
import threading
import time
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from xsave.core import (Store, Downloader, Cancelled, parse_tweet, flatten_info,
                        publish_file, proxy_value, friendly_error, safe_thumbnail,
                        parse_video, is_youtube, is_xiaohongshu, video_id, file_prefix, providers, thumbnail_url)


class CoreTests(unittest.TestCase):
    def test_tls_eof_and_certificate_errors_explain_network_action(self):
        self.assertIn('代理',friendly_error('[SSL: UNEXPECTED_EOF_WHILE_READING] EOF occurred in violation of protocol'))
        self.assertIn('证书',friendly_error('CERTIFICATE_VERIFY_FAILED: certificate verify failed'))

    def test_history_platform_type_status_and_search_use_same_count_and_page(self):
        with tempfile.TemporaryDirectory() as temp:
            store=Store(temp)
            fixtures=[
                ('https://x.com/i/status/12345','video','done','FxTwitter','match'),
                ('http://mobile.twitter.com/user/status/12346','video','failed','VxTwitter','match'),
                ('https://www.youtube.com/watch?v=AbCd_12-xyz','video','done','YouTube','match'),
                ('https://youtu.be/ZbCd_12-xyz','video','paused','','match'),
                ('https://www.xiaohongshu.com/explore/0123456789abcdef01234567','images','done','小红书','match'),
                ('https://xhslink.com/o/fixture','images','failed','','match'),
                ('https://www.xiaohongshu.com/explore/0123456789abcdef01234568','video','done','小红书','other'),
                ('https://x.com.evil/status/12345','video','done','','match'),
                ('https://example.org/?next=https://x.com/i/status/12345','video','done','','match'),
            ]
            ids=[]
            for url,kind,state,source,title in fixtures:
                job,_=store.add(url,temp);ids.append(job);store.update(job,media_type=kind,state=state,source=source,title=title)
            store.close();store=Store(temp)  # Existing rows classify without re-downloading or source metadata.
            for platform,expected in [('x',2),('youtube',2),('xiaohongshu',3)]:
                rows,total=store.list(platform=platform,limit=1);self.assertEqual(total,expected);self.assertEqual(len(rows),1)
            rows,total=store.list(platform='xiaohongshu',media_type='images',status='failed',search='match')
            self.assertEqual(total,1);self.assertEqual([r['id'] for r in rows],[ids[5]])
            self.assertEqual(store.list(platform='xiaohongshu',media_type='video',search='match')[1],0)
            self.assertEqual(store.list(platform='x',media_type='images')[1],0)
            self.assertEqual(store.list(media_type='images')[1],2)
            self.assertEqual(store.list()[1],len(fixtures))
            store.close()

    def test_legacy_video_history_remains_filterable(self):
        import sqlite3
        with tempfile.TemporaryDirectory() as temp:
            store=Store(temp);job,_=store.add('https://twitter.com/user/status/12345',temp)
            store.update(job,state='done');store.close()
            db=sqlite3.connect(Path(temp)/'history.sqlite3')
            db.execute('ALTER TABLE jobs DROP COLUMN media_type');db.commit();db.close()
            store=Store(temp);rows,total=store.list(platform='x',media_type='video')
            self.assertEqual(total,1);self.assertEqual(rows[0]['id'],job);store.close()

    def test_vx_is_independently_opt_in_and_only_runs_after_failures(self):
        class Fail(Downloader):
            def command(self,args,on_line=None,timeout=0):
                self.calls.append(args);raise RuntimeError('fixture unavailable')
        for fx,vx,expected in ((False,False,2),(True,False,3),(False,True,3),(True,True,4)):
            with tempfile.TemporaryDirectory() as temp:
                store=Store(temp)
                self.assertFalse(store.settings()['vx_fallback'])
                store.save_settings({'fallback':fx,'vx_fallback':vx})
                job,_=store.add('https://x.com/i/status/123456789',temp)
                dl=Fail(store);dl.calls=[];dl.run(job)
                self.assertEqual(len(dl.calls),expected)
                urls=[args[-1] for args in dl.calls]
                self.assertEqual('xsave-fx:123456789' in urls,fx)
                self.assertEqual('xsave-vx:123456789' in urls,vx)
                if vx:self.assertEqual(urls[-1],'xsave-vx:123456789')
                store.close()

    def test_vx_never_runs_after_successful_primary_metadata(self):
        class Good(Downloader):
            def command(self,args,on_line=None,timeout=0):
                self.calls.append(args)
                return json.dumps({'id':'123456789','title':'Fixture','formats':[
                    {'format_id':'http-1','url':'https://video.twimg.com/test.mp4','ext':'mp4','height':720,'width':1280}]})
        with tempfile.TemporaryDirectory() as temp:
            store=Store(temp);store.save_settings({'fallback':True,'vx_fallback':True})
            job,_=store.add('https://x.com/i/status/123456789',temp)
            dl=Good(store);dl.calls=[];dl.run(job)
            self.assertEqual(len(dl.calls),1);self.assertEqual(store.get(job)['state'],'choosing');store.close()

    def test_404_does_not_claim_post_deleted(self):
        self.assertIn('不一定已删除',friendly_error('HTTP Error 404: Not Found'))

    def test_xiaohongshu_share_preserves_signed_parameters(self):
        note='0123456789abcdef01234567'
        share='62 【测试视频 - 作者 | 小红书】 😆 code 😆 https://www.xiaohongshu.com/discovery/item/'+note+'?source=webshare&xhsshare=pc_web&xsec_token=Ab+C%2Fde=&xsec_source=pc_share'
        expected='https://www.xiaohongshu.com/explore/'+note+'?xsec_token=Ab+C%2Fde=&xsec_source=pc_share'
        for text in (share,share.replace('https://www.','https\\://www\\.'),'“'+share+'”'):
            self.assertEqual(parse_video(text),expected)
        self.assertTrue(is_xiaohongshu(expected));self.assertIsNone(parse_tweet(expected))
        self.assertEqual(video_id(expected),note);self.assertEqual(file_prefix(expected),'XiaoHongShu_')
        self.assertEqual(providers(expected),('小红书',))
        self.assertEqual(parse_video('https://xiaohongshu.com/explore/'+note),expected.split('?')[0])

    def test_xiaohongshu_short_links_and_boundaries(self):
        for path in ('m/AbCd123','a/XyZ123','o/aBc12','AbCd123'):
            self.assertEqual(parse_video('分享 http://xhslink.com/'+path+'，'),'https://xhslink.com/'+path)
        for url in ('https://xiaohongshu.com.evil/explore/0123456789abcdef01234567',
                    'https://user@www.xiaohongshu.com/explore/0123456789abcdef01234567',
                    'https://www.xiaohongshu.com:443/explore/0123456789abcdef01234567',
                    'https://www.xiaohongshu.com/user/profile/0123456789abcdef01234567',
                    'https://www.xiaohongshu.com/explore/short',
                    'https://www.xiaohongshu.com/explore/0123456789abcdef01234567?xsec_token=a&xsec_token=b',
                    'https://xhslink.com.evil/m/123','https://xhslink.com/a/b/c'):
            self.assertIsNone(parse_video(url),url)
        self.assertTrue(safe_thumbnail('https://sns-webpic-qc.xhscdn.com/cover.jpg'))
        self.assertEqual(thumbnail_url('http://sns-webpic-qc.xhscdn.com/cover.jpg'),'https://sns-webpic-qc.xhscdn.com/cover.jpg')
        for url in ('https://xhscdn.com.evil/a','https://evilxhscdn.com/a','http://sns-webpic-qc.xhscdn.com/a',
                    'https://user@sns-webpic-qc.xhscdn.com/a'):
            self.assertFalse(safe_thumbnail(url))

    def test_xiaohongshu_never_uses_x_fallback(self):
        class Fail(Downloader):
            def command(self,args,on_line=None,timeout=0):
                self.calls.append(args);raise RuntimeError('[XiaoHongShu] Unable to extract initial state')
        with tempfile.TemporaryDirectory() as temp:
            store=Store(temp);store.save_settings({'fallback':True,'vx_fallback':True})
            url='https://www.xiaohongshu.com/explore/0123456789abcdef01234567?xsec_token=fixture=&xsec_source=pc_share'
            job,_=store.add(url,temp);dl=Fail(store);dl.calls=[];dl.run(job)
            self.assertEqual(len(dl.calls),1);self.assertEqual(dl.calls[0][-1],'xsave-xhs:'+url)
            self.assertIn('--no-playlist',dl.calls[0]);self.assertIn('--plugin-dirs',dl.calls[0])
            self.assertIn('重新复制',store.get(job)['message']);store.close()

    def test_youtube_share_formats_are_single_video(self):
        expected='https://www.youtube.com/watch?v=AbCd_12-xyz'
        for link in ('https://youtu.be/AbCd_12-xyz?si=tracking',
                     'https://www.youtube.com/watch?v=AbCd_12-xyz&list=playlist&index=2',
                     'https://m.youtube.com/shorts/AbCd_12-xyz',
                     'https://youtube.com/embed/AbCd_12-xyz',
                     'https://youtube.com/live/AbCd_12-xyz'):
            self.assertEqual(parse_video('分享 ['+link+']'),expected)
        self.assertTrue(is_youtube(expected))
        self.assertEqual(video_id(expected),'AbCd_12-xyz')
        self.assertEqual(providers(expected),('YouTube',))
        self.assertIsNone(parse_tweet(expected))
        self.assertTrue(safe_thumbnail('https://i.ytimg.com/vi/test/maxresdefault.jpg'))
        self.assertFalse(safe_thumbnail('https://i.ytimg.com.evil/a.jpg'))

    def test_youtube_rejects_spoofs_playlists_and_malformed_ids(self):
        for link in ('https://youtube.com.evil/watch?v=AbCd_12-xyz',
                     'https://user@youtube.com/watch?v=AbCd_12-xyz',
                     'https://youtube.com/playlist?list=abc',
                     'https://youtube.com/watch?v=AbCd_12-xyz&v=11111111111',
                     'https://youtu.be/too-short', 'https://youtu.be/AbCd_12-xyz/more',
                     'https://youtube.com/watch?v=../../secret'):
            self.assertIsNone(parse_video(link))

    def test_youtube_never_uses_x_fallback_even_when_enabled(self):
        class Fail(Downloader):
            def command(self,args,on_line=None,timeout=0):
                self.calls.append(args)
                raise RuntimeError('Sign in to confirm')
        with tempfile.TemporaryDirectory() as temp:
            store=Store(temp);store.save_settings({'fallback':True,'vx_fallback':True})
            job,_=store.add('https://www.youtube.com/watch?v=AbCd_12-xyz',temp)
            dl=Fail(store);dl.calls=[];dl.run(job)
            self.assertEqual(len(dl.calls),1)
            self.assertIn('--no-playlist',dl.calls[0])
            self.assertNotIn('--plugin-dirs',dl.calls[0])
            self.assertEqual(store.get(job)['state'],'failed');store.close()

    def test_shared_links(self):
        self.assertEqual(parse_tweet('分享 https://x.com/example/status/1234567890123456789/video/1?s=20'),
                         'https://x.com/i/status/1234567890123456789')
        self.assertEqual(parse_tweet('https://mobile.twitter.com/user/status/123456789'), 'https://x.com/i/status/123456789')
        for value in ('https://x.com.evil.test/u/status/123456789','https://user@x.com/u/status/123456789',
                      'https://x.com/u/status/123456789/unknown','https://x.com/home','file:///x.com/u/status/123456789'):
            self.assertIsNone(parse_tweet(value))

    def test_flatten_all_nested_videos_and_reject_missing(self):
        first={'id':'one','formats':[{'url':'a'}],'requested_downloads':[{'url':'old'}]}
        second={'id':'two','url':'b'}
        self.assertEqual(flatten_info({'entries':[first,{'entries':[second]}]}),[first,second])
        for info in ({'entries':[]},{'entries':[None]},{}):
            with self.assertRaises(ValueError):flatten_info(info)

    def test_proxy_validation(self):
        self.assertEqual(proxy_value({'proxy_mode':'direct'}),'')
        self.assertEqual(proxy_value({'proxy_mode':'manual','proxy_url':'http://127.0.0.1:7890'}),'http://127.0.0.1:7890')
        for url in ('http://user:pass@localhost:80','file:///secret','localhost:80','http://localhost'):
            with self.assertRaises(ValueError):proxy_value({'proxy_mode':'manual','proxy_url':url})

    def test_error_and_thumbnail_boundaries(self):
        self.assertIn('重新复制',friendly_error('Unsupported URL: https://www.xiaohongshu.com/login'))
        self.assertNotIn('重新复制',friendly_error('[XiaoHongShu] certificate verify failed'))
        self.assertNotIn('登录',friendly_error('Unable to download webpage: site-packages/yt_dlp'))
        self.assertTrue(safe_thumbnail('https://pbs.twimg.com/a.jpg'))
        for url in ('http://pbs.twimg.com/a','https://pbs.twimg.com.evil/a','file:///secret','https://user@pbs.twimg.com/a'):
            self.assertFalse(safe_thumbnail(url))

    def test_history_restart_search_and_recovery(self):
        with tempfile.TemporaryDirectory() as temp:
            store=Store(temp)
            one,created=store.add('https://x.com/i/status/123456789',temp);self.assertTrue(created)
            same,created=store.add('https://x.com/i/status/123456789',temp);self.assertFalse(created);self.assertEqual(one,same)
            store.update(one,title='100%_课程',author='作者',cover='cover.jpg',state='downloading')
            for i in range(135):
                job,_=store.add('https://x.com/i/status/'+str(1000000000+i),temp)
                store.update(job,state='done',message='已保存')
            store.save_settings({'fallback':True,'vx_fallback':True});store.close()
            store=Store(temp);store.recover()
            self.assertTrue(store.settings()['fallback']);self.assertEqual(store.get(one)['state'],'interrupted')
            self.assertEqual(store.get(one)['cover'],'cover.jpg')
            self.assertEqual(store.list(limit=20)[1],136);self.assertEqual(len(store.list(limit=20)[0]),20)
            self.assertEqual(store.list('%_')[1],1);self.assertEqual(store.list("' OR 1=1 --")[1],0)
            self.assertEqual(store.list(status='done')[1],135);store.close()

    def test_publish_atomic_idempotent_and_no_overwrite(self):
        with tempfile.TemporaryDirectory() as temp:
            folder=Path(temp);source=folder/'source.mp4';source.write_bytes(b'new-content')
            output=folder/'out';output.mkdir();old=output/'video.mp4';old.write_bytes(b'old-content')
            target=publish_file(source,output,'video.mp4')
            self.assertNotEqual(target,old);self.assertEqual(old.read_bytes(),b'old-content')
            self.assertEqual(publish_file(source,output,'video.mp4'),target)
            self.assertFalse(list(output.glob('*.partial')))

    def test_cancel_during_publication_leaves_no_half_video(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp);source=root/'input.mp4';source.write_bytes(b'x'*2000000)
            def stop():raise Cancelled()
            with self.assertRaises(Cancelled):publish_file(source,root/'out','video.mp4',stop)
            self.assertEqual(list((root/'out').iterdir()),[])

    def test_fallback_is_opt_in_and_download_uses_flat_metadata(self):
        class Fake(Downloader):
            def command(self,args,on_line=None,timeout=0):
                self.commands.append(args)
                if '--dump-single-json' in args:
                    if args[-1].startswith('xsave-fx:'):
                        return json.dumps({'entries':[{'id':'1','title':'sample','formats':[{'format_id':'v1','url':'https://video.twimg.com/a.mp4'}]}]})
                    raise RuntimeError('No video could be found in this tweet')
                info=json.loads(Path(args[args.index('--load-info-json')+1]).read_text(encoding='utf-8'))
                assert isinstance(info,list) and info[0]['id']=='1'
                folder=Path(args[args.index('-o')+1]).parent
                path=folder/'1.mp4';path.write_bytes(b'complete-video')
                (folder/'1.info.json').write_text(json.dumps({'width':1920,'height':1080}))
                Path(args[args.index('--print-to-file')+2]).write_text(str(path),encoding='utf-8')
                return ''
            def cover_from_video(self,*args):return None
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp);store=Store(root/'db');dl=Fake(store);dl.commands=[]
            self.assertFalse(store.settings()['fallback'])
            job,_=store.add('https://x.com/i/status/123456789',root/'out');dl.run(job)
            self.assertEqual(store.get(job)['state'],'failed');self.assertEqual(len(dl.commands),2)
            store.save_settings({'fallback':True,'vx_fallback':True});store.update(job,state='queued');dl.run(job)
            self.assertEqual(store.get(job)['state'],'choosing')
            store.choose(job,{'1':'v1'});dl.run(job)
            result=store.get(job);self.assertEqual(result['state'],'done');self.assertEqual(result['source'],'FxTwitter')
            files=json.loads(result['files']);self.assertEqual(files[0]['quality'],'1920 × 1080')
            self.assertTrue(Path(files[0]['path']).exists());self.assertIn('--abort-on-unavailable-fragments',dl.commands[-1])
            store.close()

    def test_cancelled_queued_job_does_not_start(self):
        with tempfile.TemporaryDirectory() as temp:
            store=Store(temp);job,_=store.add('https://x.com/i/status/123456789',temp)
            downloader=Downloader(store);downloader.cancel_job(job);downloader.run(job)
            self.assertEqual(store.get(job)['state'],'cancelled');self.assertIsNone(downloader.process);store.close()

    def test_cancel_terminates_a_running_child_process(self):
        with tempfile.TemporaryDirectory() as temp:
            store=Store(temp);downloader=Downloader(store);result=[]
            def run():
                try:downloader.command([sys.executable,'-c','import time;time.sleep(30)'])
                except Cancelled:result.append('cancelled')
            thread=threading.Thread(target=run);thread.start()
            try:
                deadline=time.monotonic()+5
                while downloader.process is None and time.monotonic()<deadline:time.sleep(0.01)
                self.assertIsNotNone(downloader.process)
                child=downloader.process;downloader.cancel();thread.join(5)
                self.assertFalse(thread.is_alive());self.assertIsNotNone(child.poll());self.assertEqual(result,['cancelled'])
            finally:
                downloader.cancel();thread.join(5);store.close()

    def test_partial_playlist_keeps_completed_file_on_error(self):
        class Partial(Downloader):
            def command(self,args,on_line=None,timeout=0):
                if '--dump-single-json' in args:
                    return json.dumps({'entries':[{'id':str(i),'formats':[{'format_id':'v1','url':'https://video.twimg.com/a.mp4'}]} for i in (1,2)]})
                folder=Path(args[args.index('-o')+1]).parent;video=folder/'1.mp4';video.write_bytes(b'complete')
                Path(args[args.index('--print-to-file')+2]).write_text(str(video),encoding='utf-8')
                (folder/'2.mp4.part').write_bytes(b'incomplete')
                raise RuntimeError('second video failed')
            def cover_from_video(self,*_):return None
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp);store=Store(root/'data');job,_=store.add('https://x.com/i/status/123456789',root/'out')
            dl=Partial(store);dl.run(job)
            self.assertEqual(store.get(job)['state'],'choosing');store.choose(job,{'1':'v1','2':'v1'});dl.run(job);result=store.get(job)
            self.assertEqual(result['state'],'failed');self.assertEqual(len(json.loads(result['files'])),1)
            self.assertEqual(len(list((root/'out').iterdir())),1);store.close()


if __name__=='__main__':unittest.main()
