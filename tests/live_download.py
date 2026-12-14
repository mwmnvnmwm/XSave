"""Explicit live integration test; uses isolated data, never the user's history."""
import argparse,json,sys,subprocess
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from xsave.core import Store,Downloader,RESOURCE_ROOT,NO_WINDOW,parse_video

parser=argparse.ArgumentParser();parser.add_argument('--root',required=True,type=Path)
parser.add_argument('--resources',type=Path,default=RESOURCE_ROOT)
parser.add_argument('--proxy',help='Optional proxy; otherwise uses system settings')
parser.add_argument('--url',required=True,action='append',help='X or YouTube video URL; repeat for multiple videos')
parser.add_argument('--fallback',action='store_true',help='Allow sending tweet IDs to FxTwitter if X parsing fails')
args=parser.parse_args()
urls=[parse_video(url) for url in args.url]
if any(url is None for url in urls):parser.error('Each --url must be a valid X or YouTube video URL')
store=Store(args.root/'data')
store.save_settings({'output_dir':str((args.root/'videos').resolve()),'proxy_mode':'manual' if args.proxy else 'system','proxy_url':args.proxy or '', 'fallback':args.fallback})
downloader=Downloader(store,resources=args.resources)
for url in urls:
    job,_=store.add(url,args.root/'videos')
    downloader.run(job);result=store.get(job)
    if result['state']=='choosing':
        store.choose(job,{g['id']:g['formats'][0]['id'] for g in json.loads(result['options'])})
        downloader.run(job);result=store.get(job)
    print(result['state'],result['message'],'via',result['source'],flush=True)
    if result['state']!='done':print(result['detail'],flush=True);raise SystemExit(1)
    file=Path(json.loads(result['files'])[0]['path'])
    raw=subprocess.check_output([str(args.resources/'vendor/ffprobe.exe'),'-v','error','-show_entries','stream=codec_type,width,height','-of','json',str(file)],creationflags=NO_WINDOW)
    tracks=json.loads(raw)['streams'];video=next(s for s in tracks if s['codec_type']=='video')
    assert video['width']>0 and video['height']>0
    assert result['cover'] and Path(result['cover']).is_file()
print('PASS: actual downloads, video tracks and covers',flush=True)
store.close()
