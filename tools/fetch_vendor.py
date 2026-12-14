"""Fetch upstream executables, pinned by SHA-256. Never disables TLS verification."""
import argparse
import hashlib
from pathlib import Path
import shutil
import urllib.request
import zipfile

parser=argparse.ArgumentParser();parser.add_argument('--proxy');args=parser.parse_args()
root=Path(__file__).resolve().parents[1];dest=root/'vendor';dest.mkdir(exist_ok=True)
opener=urllib.request.build_opener(urllib.request.ProxyHandler({'http':args.proxy,'https':args.proxy})) if args.proxy else urllib.request.build_opener()

def fetch(url,name,expected):
    target=dest/name
    if target.is_file() and hashlib.sha256(target.read_bytes()).hexdigest()==expected:return target
    partial=target.with_suffix(target.suffix+'.partial')
    try:
        with opener.open(url,timeout=60) as response,partial.open('wb') as output:shutil.copyfileobj(response,output)
        if hashlib.sha256(partial.read_bytes()).hexdigest()!=expected:
            raise RuntimeError('SHA-256 mismatch: '+name+'; obtain the pinned release or review the upstream update')
        partial.replace(target);return target
    finally:partial.unlink(missing_ok=True)

fetch('https://github.com/yt-dlp/yt-dlp/releases/download/2026.12.12/yt-dlp.exe','yt-dlp.exe',
      '4ecf269cf8d492df9a1e5c8b52658a2b531bb18cb7739045229707fa3d8c76b6')
archive=fetch('https://www.gyan.dev/ffmpeg/builds/ffmpeg-release-essentials.zip','ffmpeg-release-essentials.zip',
              'b9bbbb3acece000cbeec994f856649354e52c773807841e78908374b24d658fd')
with zipfile.ZipFile(archive) as z:
    for name in z.namelist():
        if name.endswith(('/bin/ffmpeg.exe','/bin/ffprobe.exe')):(dest/Path(name).name).write_bytes(z.read(name))
        elif name.endswith(('/LICENSE','/README.txt')):(dest/('FFmpeg-'+Path(name).name)).write_bytes(z.read(name))
archive.unlink()
print('Verified yt-dlp and FFmpeg tools are ready in',dest)

archive=fetch('https://github.com/denoland/deno/releases/download/v2.9.9/deno-x86_64-pc-windows-msvc.zip',
              'deno.zip','efdeb5d780faba02b4af2dddaaae6b360c188f97f0e43774df56e0240b7aeade')
with zipfile.ZipFile(archive) as z:(dest/'deno.exe').write_bytes(z.read('deno.exe'))
archive.unlink()
print('Verified Deno runtime is ready')
