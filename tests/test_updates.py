import hashlib
import json
from pathlib import Path
import sys
import tempfile
import unittest
import zipfile
from unittest.mock import patch, MagicMock
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from xsave import updates


def release(number='1.6.0',content=b'package'):
    return {'tag_name':'v'+number,'draft':False,'prerelease':False,'body':'Update notes','assets':[
        {'name':f'XSave-Windows-{number}-x64.zip','state':'uploaded','size':len(content),
         'digest':'sha256:'+hashlib.sha256(content).hexdigest(),
         'browser_download_url':updates.BASE+f'v{number}/XSave-Windows-{number}-x64.zip'}]}


class UpdateTests(unittest.TestCase):
    def test_selects_only_newer_stable_windows_release_with_verified_asset(self):
        old=release('1.5.1');android=release('9.0.0');android['tag_name']='android-v9.0.0'
        preview=release('8.0.0');preview['prerelease']=True
        draft=release('7.0.0');draft['draft']=True
        unsigned=release('6.0.0');unsigned['assets'][0]['digest']=None
        spoof=release('5.0.0');spoof['assets'][0]['browser_download_url']='https://evil.example/update.zip'
        rows=[old,android,preview,draft,unsigned,spoof,release('1.9.0'),release('1.10.0')]
        self.assertEqual(updates.choose_release(rows,'1.5.1')['version'],'1.10.0')
        self.assertIsNone(updates.choose_release(rows,'1.10.0'))

    def test_bad_versions_and_redirect_domains_are_rejected(self):
        for number in ('1.2','v1.2.3','1.2.3-beta','../1.2.3'):
            with self.assertRaises(ValueError):updates.version(number)
        for url in ('http://github.com/a','https://github.com.evil/a','https://user@github.com/a','https://github.com:443/a','file:///a'):
            with self.assertRaises(ValueError):updates.safe_url(url)

    def test_download_checks_size_hash_and_reuses_cached_package(self):
        data=b'fixture package';item=updates.choose_release([release(content=data)],'1.0.0')
        response=MagicMock();response.__enter__.return_value=response;response.iter_content.return_value=[data]
        with tempfile.TemporaryDirectory() as temp,patch('xsave.updates.get',return_value=response) as get:
            result=updates.download(item,temp,'http://localhost:7890',lambda:None,lambda *_:None)
            self.assertEqual(result.read_bytes(),data)
            self.assertEqual(updates.download(item,temp,'',lambda:None,lambda *_:None),result);get.assert_called_once()
        with tempfile.TemporaryDirectory() as temp,patch('xsave.updates.get',return_value=response):
            bad=dict(item,sha256='0'*64)
            with self.assertRaises(ValueError):updates.download(bad,temp,'',lambda:None,lambda *_:None)
            self.assertFalse(list(Path(temp).glob('*.part')));self.assertFalse(list(Path(temp).glob('*.zip')))

    def test_download_cancel_removes_partial_file(self):
        item=updates.choose_release([release()],'1.0.0');response=MagicMock();response.__enter__.return_value=response;response.iter_content.return_value=[b'package']
        with tempfile.TemporaryDirectory() as temp,patch('xsave.updates.get',return_value=response):
            with self.assertRaises(RuntimeError):updates.download(item,temp,'',lambda:None,lambda *_:(_ for _ in ()).throw(RuntimeError('cancel')))
            self.assertFalse(list(Path(temp).iterdir()))

    def bundle(self,path,extra=()):
        with zipfile.ZipFile(path,'w') as z:
            z.writestr('XSave/XSave.exe',b'new-exe');z.writestr('XSave/_internal/library.dll',b'new-lib')
            for name in extra:z.writestr(name,b'unexpected')

    def test_extract_rejects_traversal_unknown_files_and_duplicates(self):
        for extra in ('XSave/../escape','XSave/_internal/../../escape','XSave/C:/escape','Other/XSave.exe','XSave/history.sqlite3','XSave/xsave.exe'):
            with tempfile.TemporaryDirectory() as temp:
                root=Path(temp);self.bundle(root/'update.zip',[extra])
                with self.assertRaises(ValueError):updates.extract(root/'update.zip',root/'stage')
                self.assertFalse((root/'escape').exists())

    def test_plan_and_replacement_preserve_history_and_user_files(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp);target=root/'app';target.mkdir();(target/'XSave.exe').write_bytes(b'old');(target/'_internal').mkdir();(target/'_internal/old.dll').write_bytes(b'old-lib')
            (target/'user-notes.txt').write_text('keep',encoding='utf-8');data=root/'profile';data.mkdir();(data/'history.sqlite3').write_bytes(b'history')
            self.bundle(root/'update.zip');plan,stage=updates.make_plan(root/'update.zip',{'version':'1.6.0'},data,target)
            metadata=json.loads(plan.read_text(encoding='utf-8'));self.assertEqual(metadata['files']['XSave.exe'],updates.digest(stage/'XSave.exe'))
            updates.replace_files(stage,target,root/'backup')
            self.assertEqual((target/'XSave.exe').read_bytes(),b'new-exe');self.assertEqual((root/'backup/XSave.exe').read_bytes(),b'old')
            self.assertEqual((data/'history.sqlite3').read_bytes(),b'history');self.assertTrue((target/'user-notes.txt').is_file())

    def test_copy_failure_rolls_back_old_program(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp);target=root/'app';target.mkdir();(target/'XSave.exe').write_bytes(b'old');(target/'_internal').mkdir();(target/'_internal/old.dll').write_bytes(b'keep')
            self.bundle(root/'update.zip');stage=updates.extract(root/'update.zip',root/'stage')
            with patch('xsave.updates.shutil.copytree',side_effect=OSError('disk full')):
                with self.assertRaises(OSError):updates.replace_files(stage,target,root/'backup')
            self.assertEqual((target/'XSave.exe').read_bytes(),b'old');self.assertEqual((target/'_internal/old.dll').read_bytes(),b'keep')

    def test_plan_rejects_changed_added_files_and_moved_install(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp);target=root/'app';target.mkdir();(target/'XSave.exe').write_bytes(b'old');(target/'_internal').mkdir()
            self.bundle(root/'update.zip');plan,stage=updates.make_plan(root/'update.zip',{'version':'1.6.0'},root/'data',target)
            self.assertEqual(updates.validate_plan(plan,target)['version'],'1.6.0')
            with self.assertRaises(ValueError):updates.validate_plan(plan,root/'other')
            (stage/'_internal/extra.dll').write_bytes(b'extra')
            with self.assertRaises(ValueError):updates.validate_plan(plan)
            (stage/'_internal/extra.dll').unlink();(stage/'XSave.exe').write_bytes(b'tampered')
            with self.assertRaises(ValueError):updates.validate_plan(plan)


if __name__=='__main__':unittest.main()
