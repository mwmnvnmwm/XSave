"""Exercise real yt-dlp range resume against a throttled local media server."""
import argparse
import hashlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import sys
import threading
import time
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from xsave.core import Store, Downloader

parser=argparse.ArgumentParser();parser.add_argument('--fixture',type=Path,required=True);parser.add_argument('--root',type=Path,required=True)
args=parser.parse_args();data=args.fixture.read_bytes();assert len(data)>100000
ranges=[]
class Handler(BaseHTTPRequestHandler):
    def log_message(self,*_):pass
    def do_GET(self):
        header=self.headers.get('Range','');start=int(header.split('=')[1].split('-')[0]) if header else 0;ranges.append(start)
        self.send_response(206 if header else 200);self.send_header('Content-Type','video/mp4')
        self.send_header('Content-Length',str(len(data)-start));self.send_header('Accept-Ranges','bytes')
        if header:self.send_header('Content-Range',f'bytes {start}-{len(data)-1}/{len(data)}')
        self.end_headers()
        try:
            for at in range(start,len(data),8192):self.wfile.write(data[at:at+8192]);self.wfile.flush();time.sleep(.08)
        except (BrokenPipeError,ConnectionResetError,ConnectionAbortedError):pass
server=ThreadingHTTPServer(('127.0.0.1',0),Handler);threading.Thread(target=server.serve_forever,daemon=True).start()
class Local(Downloader):
    def command(self,command,on_line=None,timeout=0):
        if '--dump-single-json' in command:
            return json.dumps({'id':'control','title':'Local control test','formats':[{'format_id':'fixture',
                'url':f'http://127.0.0.1:{server.server_port}/sample.mp4','ext':'mp4','width':320,'height':240,'vcodec':'avc1','acodec':'aac','filesize':len(data)}]})
        return super().command(command,on_line,timeout)
store=Store(args.root/'data');store.save_settings({'proxy_mode':'direct'});dl=Local(store)
def begin():
    job,_=store.add('https://x.com/i/status/123456789',args.root/'videos');dl.run(job)
    assert store.get(job)['state']=='choosing';store.choose(job,{'control':'fixture'})
    worker=threading.Thread(target=dl.run,args=(job,));worker.start()
    end=time.monotonic()+30
    while time.monotonic()<end:
        if any(p.stat().st_size>20000 for p in (store.root/'staging'/job).glob('*.part')):return job,worker
        time.sleep(.05)
    dl.cancel();worker.join(15);raise AssertionError('No partial download appeared')
try:
    job,worker=begin();dl.pause_job(job);worker.join(15);assert not worker.is_alive()
    assert store.get(job)['state']=='paused'
    assert list((store.root/'staging'/job).glob('*.part'))
    store.resume(job);dl.run(job);result=store.get(job);assert result['state']=='done',result['detail']
    saved=Path(json.loads(result['files'])[0]['path']);assert hashlib.sha256(saved.read_bytes()).digest()==hashlib.sha256(data).digest()
    assert any(start>0 for start in ranges),'Expected HTTP Range resume'
    dl.delete_job(job);assert store.get(job) is None and saved.exists()
    job,worker=begin();dl.delete_job(job);worker.join(15);assert not worker.is_alive()
    assert store.get(job) is None and not (store.root/'staging'/job).exists() and saved.exists()
    print('PASS: actual child process pause, partial retention, HTTP Range resume, byte-identical output, active deletion, saved video preservation')
finally:
    dl.cancel();store.close();server.shutdown();server.server_close()
