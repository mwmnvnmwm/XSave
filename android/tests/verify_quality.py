"""Regression test the actual yt-dlp selector, entirely offline."""
from yt_dlp import YoutubeDL

def select(formats):
    info = {"id": "fixture", "title": "Quality fixture", "formats": formats}
    options = {"quiet": True, "skip_download": True, "format": "bestvideo*+bestaudio/best",
               "format_sort_force": True, "format_sort": ["res", "fps", "br"]}
    with YoutubeDL(options) as ydl:
        result = ydl.process_ie_result(info, download=False)
    return result["format_id"]

def video(name, w, h, bitrate, audio="aac", fps=30):
    return {"format_id": name, "url": f"https://video.twimg.com/{name}.mp4",
            "width": w, "height": h, "tbr": bitrate, "fps": fps, "ext": "mp4",
            "vcodec": "avc1", "acodec": audio}

audio = {"format_id": "audio", "url": "https://video.twimg.com/audio.m4a",
         "ext": "m4a", "vcodec": "none", "acodec": "aac", "abr": 128}
# Real sample's important distinction: combined MP4 beats lower-rate separate HLS.
assert select([video("low",720,900,2176),video("hls",1080,1350,2504,"none"),
               video("original",1080,1350,10368),audio]) == "original"
# A higher-resolution separate stream must still beat a combined lower-resolution file.
assert select([video("1080",1920,1080,10000),
               video("4k",3840,2160,18000,"none"),audio]) == "4k+audio"
# At equal resolution, prefer frame rate, then bitrate.
assert select([video("30fps",1920,1080,20000,fps=30),
               video("60fps",1920,1080,10000,fps=60)]) == "60fps"
# Silent videos (animated GIFs) remain downloadable without an audio stream.
assert select([video("silent",640,360,800,"none")]) == "silent"
print("PASS: combined vs HLS; 4K+audio; frame rate; silent video")

