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
        for response in (self.response(b'<html>not an image</html>'),self.response(length=len(PNG)+20),
                         self.response(status=302,location='http://127.0.0.1/private')):
            with tempfile.TemporaryDirectory() as temp,patch('xsave.images.requests.Session') as factory:
                session=factory.return_value.__enter__.return_value;session.get.return_value=response
                with self.assertRaises(ValueError):images.download(item,temp,'',lambda:None)
                self.assertEqual(list(Path(temp).iterdir()),[]);session.get.assert_called_once()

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
            def transfer(item,folder,proxy,check,progress):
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
