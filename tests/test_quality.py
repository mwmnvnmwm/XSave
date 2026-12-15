import copy
import json
from pathlib import Path
import sys
import tempfile
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from xsave.core import Store, Downloader
from xsave.quality import choices, selected_info
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'android/app/src/main/res/raw/ytdlp'))
from yt_dlp import YoutubeDL


def fixture():
    return {'id':'video','title':'Quality fixture','formats':[
        {'format_id':'low','url':'https://video.twimg.com/low.mp4','ext':'mp4','width':640,'height':360,'fps':30,'tbr':400,'vcodec':'avc1','acodec':'none'},
        {'format_id':'high','url':'https://video.twimg.com/high.mp4','ext':'mp4','width':1920,'height':1080,'fps':60,'tbr':4000,'vcodec':'avc1','acodec':'none'},
        {'format_id':'audio','url':'https://video.twimg.com/audio.m4a','ext':'m4a','tbr':128,'vcodec':'none','acodec':'aac'},
        {'format_id':'drm','url':'https://video.twimg.com/drm.mp4','ext':'mp4','has_drm':True,'vcodec':'avc1'},
        {'format_id':'story','url':'https://video.twimg.com/story','ext':'mhtml','vcodec':'none'}]}


class QualityTests(unittest.TestCase):
    def test_vx_catalog_does_not_imply_complete_quality_list(self):
        info={'id':'fixture','formats':[{'format_id':'vx-provided','url':'https://video.twimg.com/test.mp4','ext':'mp4','width':1280,'height':720}]}
        group=choices([info])[0]
        self.assertEqual(len(group['formats']),1)
        self.assertIn('VxTwitter 单一格式',group['formats'][0]['label'])
        self.assertIn('1280 × 720',group['formats'][0]['label'])
    def test_pause_queued_resume_and_delete_preserve_completed_media(self):
        with tempfile.TemporaryDirectory() as temp:
            store=Store(temp);job,_=store.add('https://x.com/i/status/123456789',temp)
            dl=Downloader(store);dl.pause_job(job);self.assertEqual(store.get(job)['state'],'paused')
            store.close();store=Store(temp);store.recover();self.assertEqual(store.get(job)['state'],'paused')
            self.assertTrue(store.resume(job));self.assertEqual(store.get(job)['state'],'queued')
            folder=store.root/'staging'/job;folder.mkdir(parents=True);(folder/'video.part').write_bytes(b'partial')
            saved=store.root/'saved.mp4';saved.write_bytes(b'complete')
            store.update(job,state='done',files=json.dumps([{'path':str(saved)}]))
            Downloader(store).delete_job(job);self.assertIsNone(store.get(job));self.assertFalse(folder.exists());self.assertEqual(saved.read_bytes(),b'complete')
            store.close()

    def test_catalog_and_real_engine_selected_resolution_with_audio(self):
        info=fixture();original=copy.deepcopy(info)
        groups=choices([info]);self.assertEqual([f['id'] for f in groups[0]['formats']],['high','low'])
        self.assertIn('60 帧',groups[0]['formats'][0]['label'])
        selected=selected_info([info],{'video':'low'});self.assertEqual(info,original)
        with YoutubeDL({'quiet':True,'skip_download':True,'format':'bestvideo*+bestaudio/best','format_sort_force':True,'format_sort':['res','fps','br']}) as ydl:
            result=ydl.process_ie_result(selected[0],download=False)
        self.assertEqual(result['format_id'],'low+audio');self.assertEqual(result['height'],360)
        self.assertIsNone(selected_info([info],{'video':'missing'}))
        self.assertIsNone(selected_info([info],{}))

    def test_waits_without_download_survives_restart_and_respects_choice(self):
        class Fake(Downloader):
            calls=[]
            def command(self,args,on_line=None,timeout=0):
                self.calls.append(args)
                if '--dump-single-json' in args:return json.dumps(fixture())
                data=json.loads(Path(args[args.index('--load-info-json')+1]).read_text(encoding='utf-8'))
                assert {f['format_id'] for f in data[0]['formats']}=={'low','audio'}
                raise RuntimeError('controlled stop after checking selected metadata')
            def cover_from_url(self,*_):return None
        with tempfile.TemporaryDirectory() as temp:
            store=Store(temp);job,_=store.add('https://www.youtube.com/watch?v=AbCd_12-xyz',temp)
            dl=Fake(store);dl.calls=[];dl.run(job)
            self.assertEqual(store.get(job)['state'],'choosing');self.assertEqual(len(dl.calls),1)
            self.assertFalse(store.add('https://www.youtube.com/watch?v=AbCd_12-xyz',temp)[1])
            store.close();store=Store(temp);store.recover();self.assertEqual(store.get(job)['state'],'choosing')
            with self.assertRaises(ValueError):store.choose(job,{'video':'bad'})
            self.assertTrue(store.choose(job,{'video':'low'}));dl=Fake(store);dl.calls=[];dl.run(job)
            self.assertEqual(len(dl.calls),2);self.assertEqual(store.get(job)['state'],'failed');store.close()

    def test_changed_formats_require_confirmation_and_pending_cancel(self):
        class Fake(Downloader):
            def command(self,args,on_line=None,timeout=0):
                assert '--dump-single-json' in args
                return json.dumps(fixture())
        with tempfile.TemporaryDirectory() as temp:
            store=Store(temp);job,_=store.add('https://x.com/i/status/123456789',temp)
            store.update(job,selection=json.dumps({'video':'expired-format'}));dl=Fake(store);dl.run(job)
            self.assertEqual(store.get(job)['state'],'choosing');self.assertEqual(store.get(job)['selection'],'{}')
            dl.cancel_job(job);self.assertEqual(store.get(job)['state'],'cancelled');store.close()

    def test_multi_video_requires_every_selection_and_silent_direct(self):
        two=fixture();two['id']='second'
        self.assertIsNone(selected_info([fixture(),two],{'video':'low'}))
        selected=selected_info([fixture(),two],{'video':'low','second':'high'})
        self.assertEqual(selected[1]['formats'][0]['format_id'],'high')
        direct={'id':'direct','url':'https://video.twimg.com/direct.mp4','ext':'mp4','vcodec':'avc1','acodec':'none'}
        self.assertIn('无音轨',choices([direct])[0]['formats'][0]['label'])
        self.assertIsNotNone(selected_info([direct],{'direct':'direct'}))

if __name__=='__main__':unittest.main()
