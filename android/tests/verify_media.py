"""Inspect MP4 container metadata without decoding or altering the video."""
import json, struct, sys
from pathlib import Path

def boxes(data, start=0, end=None):
    end = len(data) if end is None else end
    while start + 8 <= end:
        size, kind = struct.unpack_from(">I4s", data, start)
        header = 8
        if size == 1:
            size = struct.unpack_from(">Q", data, start + 8)[0]
            header = 16
        if size == 0:
            size = end - start
        if size < header or start + size > end:
            raise ValueError("Truncated or invalid MP4")
        yield kind.decode("ascii", "replace"), start + header, start + size
        start += size

def inspect(path):
    data = Path(path).read_bytes()
    top = list(boxes(data))
    assert any(k == "mdat" for k, _, _ in top), "Missing video payload"
    tracks = []
    for kind, start, end in top:
        if kind != "moov":
            continue
        for k, s, e in boxes(data, start, end):
            if k != "trak":
                continue
            track = {}
            for k2, s2, e2 in boxes(data, s, e):
                if k2 == "tkhd":
                    width, height = struct.unpack_from(">II", data, e2 - 8)
                    track.update(width=width // 65536, height=height // 65536)
                if k2 == "mdia":
                    for k3, s3, e3 in boxes(data, s2, e2):
                        if k3 == "hdlr":
                            track["type"] = data[s3+8:s3+12].decode("ascii")
            tracks.append(track)
    assert any(t.get("type") == "vide" for t in tracks)
    return {"file": str(path), "bytes": len(data), "tracks": tracks}

if __name__ == "__main__":
    print(json.dumps(inspect(sys.argv[1]), ensure_ascii=False, indent=2))

