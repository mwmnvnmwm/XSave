"""List all playable video variants and constrain downloads to the chosen ones."""
import copy


def video_formats(info):
    formats = info.get('formats') or ([dict(info, format_id='direct')] if info.get('url') else [])
    return [f for f in formats if f.get('url') and f.get('format_id') and not f.get('has_drm')
            and f.get('vcodec') != 'none' and f.get('ext') not in ('mhtml', 'jpg', 'png', 'm4a', 'mp3', 'ogg', 'opus', 'aac', 'wav')]


def rank(f):
    w, h = f.get('width') or 0, f.get('height') or 0
    return (min(w, h) if w and h else h or w, f.get('fps') or 0, f.get('tbr') or f.get('vbr') or 0)


def label(f, info):
    w, h = f.get('width'), f.get('height')
    parts = [f'{w} × {h}' if w and h else f.get('format_note') or '分辨率未知']
    if f.get('format_id') == 'vx-provided':
        parts.append('VxTwitter 单一格式')
    if info.get('extractor_key') == 'XiaoHongShu' and str(f.get('format_id', '')).isdigit():
        parts.append('线路 ' + str(int(f['format_id']) + 1))
    if f.get('fps'): parts.append(f"{f['fps']:g} 帧/秒")
    codec = str(f.get('vcodec') or '')
    codec = next((name for prefix, name in [('avc','H.264'),('h264','H.264'),('vp9','VP9'),('vp09','VP9'),('av01','AV1'),('hev','HEVC'),('hvc','HEVC')] if codec.startswith(prefix)), codec)
    if codec: parts.append(codec)
    if f.get('ext'): parts.append(f['ext'].upper())
    if f.get('tbr'): parts.append(f"{f['tbr']/1000:.2f} Mbps")
    size = f.get('filesize') or f.get('filesize_approx') or 0
    audio = [a for a in info.get('formats', []) if a.get('vcodec') == 'none' and a.get('acodec') != 'none' and a.get('url') and not a.get('has_drm')]
    if f.get('acodec') == 'none':
        parts.append('自动合并音轨' if audio else '无音轨')
        if audio:
            a = max(audio, key=lambda a: a.get('abr') or a.get('tbr') or 0)
            audio_size = a.get('filesize') or a.get('filesize_approx') or 0
            size = size + audio_size if size and audio_size else 0
    parts.append(('约 %.1f %s' % (size / (1024**3 if size >= 1024**3 else 1024**2), 'GB' if size >= 1024**3 else 'MB')) if size else '大小未知')
    return ' · '.join(parts)


def choices(videos):
    groups = []
    for index, info in enumerate(videos):
        formats = sorted(video_formats(info), key=rank, reverse=True)
        seen = set(); options = []
        for f in formats:
            key = str(f['format_id'])
            if key in seen: continue
            seen.add(key); options.append({'id':key, 'label':label(f, info)})
        if not options: raise ValueError('没有可供选择的视频画质')
        groups.append({'id':str(info.get('id') or index), 'title':str(info.get('title') or f'视频 {index+1}'), 'formats':options})
    return groups


def selected_info(videos, selection):
    """None means choices expired/changed: require a new user selection."""
    groups = choices(videos)
    if set(selection) != {g['id'] for g in groups}: return None
    result = []
    for info, group in zip(videos, groups):
        selected = next((f for f in video_formats(info) if str(f['format_id']) == selection[group['id']]), None)
        if selected is None: return None
        item = copy.deepcopy(info)
        item['formats'] = [copy.deepcopy(selected)] + [copy.deepcopy(f) for f in info.get('formats', [])
            if f.get('vcodec') == 'none' and f.get('acodec') != 'none' and f.get('url') and not f.get('has_drm')]
        result.append(item)
    return result
