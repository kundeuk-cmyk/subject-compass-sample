#!/usr/bin/env python3
"""HWP 5.0(OLE) 문서에서 문단 텍스트를 뽑아낸다 (표 셀 텍스트 포함, 행 구분은 유지되지 않음)."""
import re, struct, zlib

try:
    import olefile
except ImportError:  # pragma: no cover
    olefile = None

TAG_PARA_TEXT = 67
HWPTAG_BEGIN = 0x10


def _records(stream):
    """HWP5 레코드 스트림을 (tag, level, payload)로 순회"""
    i, n = 0, len(stream)
    while i + 4 <= n:
        hdr = struct.unpack('<I', stream[i:i + 4])[0]
        tag = hdr & 0x3FF
        level = (hdr >> 10) & 0x3FF
        size = (hdr >> 20) & 0xFFF
        i += 4
        if size == 0xFFF:
            if i + 4 > n:
                break
            size = struct.unpack('<I', stream[i:i + 4])[0]
            i += 4
        payload = stream[i:i + size]
        i += size
        yield tag, level, payload


def _para_text(payload):
    out = []
    i, n = 0, len(payload)
    while i + 1 < n:
        ch = struct.unpack('<H', payload[i:i + 2])[0]
        i += 2
        if ch < 32:
            if ch in (1, 2, 3, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20, 21, 22, 23):
                continue
        out.append(chr(ch))
    return ''.join(out)


def extract(path):
    if olefile is None:
        raise RuntimeError('olefile 미설치')
    ole = olefile.OleFileIO(path)
    sections = [p for p in ole.listdir() if len(p) == 2 and p[0] == 'BodyText']
    texts = []
    for sec in sorted(sections):
        raw = ole.openstream(sec).read()
        if ole.exists('FileHeader'):
            pass
        try:
            data = zlib.decompress(raw, -15)
        except Exception:
            data = raw
        for tag, level, payload in _records(data):
            if tag == TAG_PARA_TEXT:
                t = _para_text(payload)
                if t.strip():
                    texts.append(t)
    ole.close()
    return '\n'.join(texts)


if __name__ == '__main__':
    import sys
    print(extract(sys.argv[1])[:3000])
