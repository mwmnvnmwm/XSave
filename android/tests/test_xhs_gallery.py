import importlib.util
from pathlib import Path
import sys
import unittest
import copy

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'app/src/main/res/raw/ytdlp'))
from yt_dlp import YoutubeDL
from yt_dlp.utils import ExtractorError

PLUGIN=ROOT/'app/src/main/assets/plugins/xsave/yt_dlp_plugins/extractor/xsave_xhs.py'
spec=importlib.util.spec_from_file_location('xsave_xhs',PLUGIN)
plugin=importlib.util.module_from_spec(spec);spec.loader.exec_module(plugin)
NOTE='0123456789abcdef01234567'

def fixture():
    return {'noteId':NOTE,'type':'normal','title':'Gallery fixture','user':{'nickname':'Author'},'imageList':[
        {'fileId':'photo-a','url':'http://sns-webpic-qc.xhscdn.com/a!h5_1080jpg','width':3000,'height':4000},
        {'fileId':'photo-b','infoList':[{'imageScene':'H5_PRV','url':'https://sns-webpic-qc.xhscdn.com/b-small'},
                                     {'imageScene':'H5_DTL','url':'https://sns-webpic-qc.xhscdn.com/b-detail'}]}]}

class GalleryTests(unittest.TestCase):
    def test_all_images_in_order_detail_url_and_https(self):
        result=plugin.gallery(fixture(),NOTE)
        self.assertEqual([i['index'] for i in result],[1,2])
        self.assertEqual(result[0]['url'],'https://sns-webpic-qc.xhscdn.com/a!h5_1080jpg')
        self.assertTrue(result[1]['url'].endswith('b-detail'))

    def test_expiring_url_keeps_identity_and_repeated_photos_keep_positions(self):
        note=fixture();a=plugin.gallery(note,NOTE)
        note['imageList'][0]['url']='https://sns-webpic-qc.xhscdn.com/new-expiry/a'
        self.assertEqual(a[0]['key'],plugin.gallery(note,NOTE)[0]['key'])
        note['imageList'].append(copy.deepcopy(note['imageList'][0]))
        self.assertEqual(len(plugin.gallery(note,NOTE)),3)

    def test_video_cover_is_not_a_gallery_but_multiphoto_is(self):
        note=fixture();note['type']='video';note['imageList']=note['imageList'][:1]
        self.assertIsNone(plugin.gallery(note,NOTE))
        note['imageList'].append(copy.deepcopy(note['imageList'][0]))
        self.assertEqual(len(plugin.gallery(note,NOTE)),2)

    def test_missing_or_untrusted_image_fails_whole_catalog(self):
        for bad in ('https://evil.example/a','https://sns.xhscdn.com.evil/a','https://u@sns.xhscdn.com/a',
                    'https://sns.xhscdn.com:444/a','file:///tmp/a',None):
            note=fixture();note['imageList'][1]={'url':bad}
            with self.assertRaises(ExtractorError):plugin.gallery(note,NOTE)
        with self.assertRaises(ExtractorError):plugin.gallery(dict(fixture(),noteId='wrong'),NOTE)
        with self.assertRaises(ExtractorError):plugin.gallery(dict(fixture(),imageList=[]),NOTE)

    def test_empty_playlist_keeps_image_metadata_without_video_formats(self):
        ie=plugin.XSaveXhsIE(YoutubeDL({'quiet':True,'skip_download':True}))
        ie._download_webpage=lambda *a,**k:'fixture'
        ie._search_json=lambda *a,**k:{'noteData':{'data':{'noteData':fixture()}}}
        data=ie._real_extract('xsave-xhs:https://www.xiaohongshu.com/explore/'+NOTE+'?xsec_token=fixture%2B=')
        data.update(extractor='xsave:xhs',extractor_key='XSaveXhs')
        with YoutubeDL({'quiet':True,'skip_download':True}) as ydl:processed=ydl.process_ie_result(data,download=False)
        self.assertEqual(processed['xsave_media_type'],'images');self.assertEqual(len(processed['xsave_images']),2)
        self.assertEqual(processed['entries'],[])

    def test_video_and_unavailable_mobile_page_delegate_to_builtin(self):
        for state in ({},{'note':{'noteDetailMap':{NOTE:{'note':dict(fixture(),type='video',imageList=[fixture()['imageList'][0]])}}}}):
            ie=plugin.XSaveXhsIE(YoutubeDL({'quiet':True}));ie._download_webpage=lambda *a,**k:'fixture';ie._search_json=lambda *a,**k:state
            url='https://www.xiaohongshu.com/explore/'+NOTE+'?xsec_token=fixture%2B='
            result=ie._real_extract('xsave-xhs:'+url)
            self.assertEqual(result['url'],url);self.assertEqual(result['ie_key'],'XiaoHongShu')

    def test_plugins_match(self):
        self.assertEqual(PLUGIN.read_text(encoding='utf-8'),(ROOT.parent/'plugins/xsave/yt_dlp_plugins/extractor/xsave_xhs.py').read_text(encoding='utf-8'))

if __name__=='__main__':unittest.main()
