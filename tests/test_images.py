import base64
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch,MagicMock

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from xsave import images
from xsave.core import Store,Downloader,Cancelled

PNG=base64.b64decode('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAusB9Wl6dS8AAAAASUVORK5CYII=')
NOTE='0123456789abcdef01234567'
URL='https://sns-webpic-qc.xhscdn.com/photo'
def info():return {'id':NOTE,'title':'Photo fixture','xsave_media_type':'images','xsave_images':[
    {'index':i,'key':str(i)*64,'url':URL+str(i)} for i in (1,2,3)],'entries':[]}

class ImageTests(unittest.TestCase):
    def setUp(self):
        self.native_patch=patch('xsave.images.native_curl',return_value=None)
        self.native_patch.start();self.addCleanup(self.native_patch.stop)

    def test_eof_can_use_native_https_with_same_route_and_verified_image(self):
        item=images.catalog(info())[1][0];proxy='http://127.0.0.1:7890'
        with tempfile.TemporaryDirectory() as temp,patch('xsave.images.requests.Session') as factory,patch('xsave.images.retry_wait'),patch('xsave.images.native_curl',return_value=Path('curl.exe')):
            factory.return_value.__enter__.return_value.get.side_effect=images.requests.exceptions.SSLError('SSLEOFError')
            def native(url,part,route,check,progress):
                self.assertEqual(route,proxy);self.assertEqual(url,item['url']);part.write_bytes(PNG)
            with patch('xsave.images._native_transfer',side_effect=native) as fallback:
                file=images.download(item,temp,proxy,lambda:None)
            self.assertEqual(file.read_bytes(),PNG);self.assertEqual(factory.call_count,1);fallback.assert_called_once()

    def test_native_redirect_cannot_contact_official_domain_spoofs(self):
        with tempfile.TemporaryDirectory() as temp,patch('xsave.images.native_curl',return_value=Path('curl.exe')):
            part=Path(temp)/'file.part';commands=[]
            def spawn(args,**kwargs):
                commands.append(args)
                Path(args[args.index('--dump-header')+1]).write_text('HTTP/1.1 302 Found\r\nLocation: https://xhscdn.com.evil/private\r\n\r\n',encoding='ascii')
                part.write_bytes(b'')
                proc=MagicMock();proc.poll.return_value=0;proc.returncode=0;proc.communicate.return_value=(b'302',b'');return proc
            with patch('xsave.images.subprocess.Popen',side_effect=spawn):
                with self.assertRaises(ValueError):images._native_transfer(URL,part,'http://127.0.0.1:7890',lambda:None,lambda *_:None)
            self.assertEqual(len(commands),1);args=commands[0]
            self.assertEqual(args[1],'--disable');self.assertNotIn('--insecure',args);self.assertNotIn('--location',args)
            self.assertEqual(args[args.index('--proxy')+1],'http://127.0.0.1:7890');self.assertEqual(args[args.index('--noproxy')+1],'')
            self.assertFalse(part.with_suffix('.headers').exists())

    def test_native_certificate_failure_stops_without_another_attempt(self):
        item=images.catalog(info())[1][0]
        with tempfile.TemporaryDirectory() as temp,patch('xsave.images.native_curl',return_value=Path('curl.exe')),patch('xsave.images.requests.Session') as factory,patch('xsave.images.retry_wait'),patch('xsave.images.subprocess.Popen') as spawn:
            factory.return_value.__enter__.return_value.get.side_effect=images.requests.exceptions.SSLError('SSLEOFError')
            proc=spawn.return_value;proc.poll.return_value=60;proc.returncode=60;proc.communicate.return_value=(b'000',b'certificate verification failed')
            with self.assertRaises(images.requests.exceptions.SSLError):images.download(item,temp,'',lambda:None)
            self.assertEqual(factory.call_count,1);self.assertEqual(spawn.call_count,1)
            self.assertEqual(list(Path(temp).iterdir()),[])

    def test_native_process_is_stopped_on_pause(self):
        with tempfile.TemporaryDirectory() as temp,patch('xsave.images.native_curl',return_value=Path('curl.exe')),patch('xsave.images.subprocess.Popen') as spawn:
            proc=spawn.return_value;proc.poll.return_value=None;proc.communicate.return_value=(b'',b'');checks=[0]
            def check():
                checks[0]+=1
                if checks[0]>1:raise Cancelled()
            with self.assertRaises(Cancelled):images._native_transfer(URL,Path(temp)/'file.part','',check,lambda *_:None)
            proc.kill.assert_called_once();proc.communicate.assert_called_once()

    def test_tls_eof_reconnects_with_same_proxy_and_verification(self):
        item=images.catalog(info())[1][0];proxy='http://127.0.0.1:7890'
        first,second=MagicMock(),MagicMock();s1=first.__enter__.return_value;s2=second.__enter__.return_value
        s1.get.side_effect=images.requests.exceptions.SSLError('[SSL: UNEXPECTED_EOF_WHILE_READING] EOF occurred in violation of protocol')
        s2.get.return_value=self.response();events=[]
        with tempfile.TemporaryDirectory() as temp,patch('xsave.images.requests.Session',side_effect=[first,second]) as factory,patch('xsave.images.retry_wait'):
            file=images.download(item,temp,proxy,lambda:None,on_retry=lambda *event:events.append(event))
            self.assertEqual(file.read_bytes(),PNG);self.assertEqual(factory.call_count,2);self.assertEqual(events,[(2,3)])
            for session in (s1,s2):
                self.assertTrue(session.verify);self.assertFalse(session.trust_env)
                self.assertEqual(session.proxies,{'http':proxy,'https':proxy})
                self.assertFalse(session.get.call_args.kwargs['allow_redirects'])
            first.__exit__.assert_called_once();second.__exit__.assert_called_once()

    def test_interrupted_body_restarts_only_unfinished_photo(self):
        item=images.catalog(info())[1][0];broken=self.response()
        def chunks():
            yield PNG[:24]
            raise images.requests.exceptions.ChunkedEncodingError('Connection broken: IncompleteRead')
        broken.iter_content.side_effect=lambda *_:chunks()
        with tempfile.TemporaryDirectory() as temp,patch('xsave.images.requests.Session') as factory,patch('xsave.images.retry_wait'):
            session=factory.return_value.__enter__.return_value;session.get.side_effect=[broken,self.response()]
            file=images.download(item,temp,'',lambda:None)
            self.assertEqual(file.read_bytes(),PNG);self.assertEqual(len(list(Path(temp).iterdir())),1)
            self.assertEqual(session.get.call_count,2)

    def test_persistent_eof_stops_after_three_attempts_and_removes_partial(self):
        item=images.catalog(info())[1][0]
        with tempfile.TemporaryDirectory() as temp,patch('xsave.images.requests.Session') as factory,patch('xsave.images.retry_wait'):
            session=factory.return_value.__enter__.return_value
            session.get.side_effect=images.requests.exceptions.SSLError('SSLEOFError: EOF occurred in violation of protocol')
            with self.assertRaisesRegex(ValueError,'3 次尝试后仍失败'):images.download(item,temp,'',lambda:None)
            self.assertEqual(factory.call_count,3);self.assertEqual(list(Path(temp).iterdir()),[])

    def test_certificate_failure_and_permanent_http_errors_do_not_retry(self):
        item=images.catalog(info())[1][0]
        for error in (images.requests.exceptions.SSLError('CERTIFICATE_VERIFY_FAILED'),images.requests.exceptions.ProxyError('certificate verify failed')):
            with tempfile.TemporaryDirectory() as temp,patch('xsave.images.requests.Session') as factory:
                session=factory.return_value.__enter__.return_value;session.get.side_effect=error
                with self.assertRaises(type(error)):images.download(item,temp,'',lambda:None)
                self.assertEqual(factory.call_count,1);self.assertTrue(session.verify)
        for status in (403,404,429):
            with tempfile.TemporaryDirectory() as temp,patch('xsave.images.requests.Session') as factory:
                session=factory.return_value.__enter__.return_value;session.get.return_value=self.response(status=status)
                with self.assertRaisesRegex(ValueError,str(status)):images.download(item,temp,'',lambda:None)
                self.assertEqual(factory.call_count,1)

    def test_pause_during_backoff_stops_before_next_connection(self):
        item=images.catalog(info())[1][0];paused=[False]
        def check():
            if paused[0]:raise Cancelled()
        with tempfile.TemporaryDirectory() as temp,patch('xsave.images.requests.Session') as factory:
            factory.return_value.__enter__.return_value.get.side_effect=images.requests.exceptions.Timeout('timed out')
            with self.assertRaises(Cancelled):images.download(item,temp,'',check,on_retry=lambda *_:paused.__setitem__(0,True))
            self.assertEqual(factory.call_count,1);self.assertEqual(list(Path(temp).iterdir()),[])

    def test_temporary_server_failure_retries_with_bounded_attempts(self):
        item=images.catalog(info())[1][0]
        with tempfile.TemporaryDirectory() as temp,patch('xsave.images.requests.Session') as factory,patch('xsave.images.retry_wait'):
            factory.return_value.__enter__.return_value.get.side_effect=[self.response(status=503),self.response()]
            self.assertEqual(images.download(item,temp,'',lambda:None).read_bytes(),PNG)
            self.assertEqual(factory.call_count,2)

    def test_catalog_validates_all_images_and_preserves_order(self):
        note,items=images.catalog(info());self.assertEqual(note,NOTE);self.assertEqual([i['index'] for i in items],[1,2,3])
        for bad in ('https://evil.example/a','file:///tmp/a','https://user@sns.xhscdn.com/a','https://sns.xhscdn.com:443/a'):
            data=info();data['xsave_images'][2]['url']=bad
            with self.assertRaises(ValueError):images.catalog(data)
        data=info();data['xsave_images'][1]['index']=4
        with self.assertRaises(ValueError):images.catalog(data)

    def response(self,data=PNG,length=None,status=200,location=None):
        r=MagicMock();r.__enter__.return_value=r;r.status_code=status
        r.headers={'Content-Length':str(len(data) if length is None else length)}
        if location:r.headers['Location']=location
        r.iter_content.return_value=[data];return r

    def test_download_checks_actual_type_and_reuses_complete_cache(self):
        item=images.catalog(info())[1][0]
        with tempfile.TemporaryDirectory() as temp,patch('xsave.images.requests.Session') as factory:
            session=factory.return_value.__enter__.return_value;session.get.return_value=self.response()
            file=images.download(item,temp,'',lambda:None)
            self.assertEqual(file.suffix,'.png');self.assertEqual(file.read_bytes(),PNG)
            self.assertEqual(images.download(item,temp,'',lambda:None),file);session.get.assert_called_once()
            self.assertFalse(session.trust_env);self.assertFalse(session.get.call_args.kwargs['allow_redirects'])

    def test_rejects_html_truncation_and_offsite_redirect(self):
        item=images.catalog(info())[1][0]
        for response,attempts in ((self.response(b'<html>not an image</html>'),1),(self.response(length=len(PNG)+20),3),
                         (self.response(status=302,location='http://127.0.0.1/private'),1)):
            with tempfile.TemporaryDirectory() as temp,patch('xsave.images.requests.Session') as factory,patch('xsave.images.retry_wait'):
                session=factory.return_value.__enter__.return_value;session.get.return_value=response
                with self.assertRaises(ValueError):images.download(item,temp,'',lambda:None)
                self.assertEqual(list(Path(temp).iterdir()),[]);self.assertEqual(session.get.call_count,attempts)

    def test_cancel_during_transfer_removes_unfinished_file(self):
        item=images.catalog(info())[1][0]
        with tempfile.TemporaryDirectory() as temp,patch('xsave.images.requests.Session') as factory:
            factory.return_value.__enter__.return_value.get.return_value=self.response()
            def cancel(*args):raise Cancelled()
            with self.assertRaises(Cancelled):images.download(item,temp,'',lambda:None,cancel)
            self.assertEqual(list(Path(temp).iterdir()),[])

    def test_pause_resume_auto_images_and_delete_keep_published_files(self):
        class Photos(Downloader):
            def command(self,*a,**kw):return json.dumps(info())
            def cover_from_url(self,*a):return None
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp);store=Store(root/'db');store.save_settings({'proxy_mode':'direct'})
            job,_=store.add('https://www.xiaohongshu.com/explore/'+NOTE,root/'out');dl=Photos(store);calls=[];paused=[False]
            def transfer(item,folder,proxy,check,progress,on_retry):
                calls.append(item['index'])
                if item['index']==2 and not paused[0]:
                    paused[0]=True;dl.pausing.set();dl.stop.set();raise Cancelled()
                folder.mkdir(parents=True,exist_ok=True);p=folder/(item['key']+'.png');p.write_bytes(PNG);return p
            with patch('xsave.core.photo.download',side_effect=transfer):
                dl.run(job);r=store.get(job);self.assertEqual(r['state'],'paused');self.assertEqual(len(json.loads(r['files'])),1)
                self.assertTrue(store.resume(job));dl.run(job)
            r=store.get(job);self.assertEqual(r['state'],'done');self.assertEqual(r['media_type'],'images')
            paths=[Path(f['path']) for f in json.loads(r['files'])]
            self.assertEqual([p.name for p in paths],['001.png','002.png','003.png']);self.assertEqual(calls,[1,2,2,3])
            self.assertEqual(r['options'],'[]');self.assertFalse(list(root.rglob('*.zip')))
            dl.delete_job(job);self.assertIsNone(store.get(job));self.assertTrue(all(p.is_file() for p in paths));store.close()

if __name__=='__main__':unittest.main()
