"""Strict structural inventory, Linux v6.12 ADSP2 subset. Never loads code."""
import hashlib
import json
from pathlib import Path
import struct
import sys
import zipfile


def inventory(data, dsp=None):
    if dsp is not None and dsp not in range(1, 8):
        raise ValueError("DSP index")
    if len(data) < 16 or data[:4] not in (b'WMFW', b'WMDR'):
        raise ValueError("header")
    pos = int.from_bytes(data[4:8], 'little')
    fw = data[:4] == b'WMFW'
    v = data[11]
    if fw and (pos != 40 or data[10] != 2 or v not in (0, 1, 2)):
        raise ValueError("unsupported ADSP2 header")
    if not fw and (v not in (1, 2) or pos < 16 or pos % 4):
        raise ValueError("unsupported coefficients")
    if pos > len(data):
        raise ValueError("short header")
    items = []
    while pos < len(data):
        start = pos
        if len(items) >= 65536 or len(data)-pos < (8 if fw else 20):
            raise ValueError("record limit or truncated header")
        item = dict(start=start)
        if fw:
            tag, n = struct.unpack_from('<II', data, pos)
            kind, off = tag >> 24, tag & 0xffffff
            pos += 8
            if dsp and kind in (2, 4, 5, 6):
                base = dsp*0x80000 + {2: 0, 4: 0x60000, 5: 0x20000, 6: 0x40000}[kind]
                item['candidate_start'] = base + off*(3 if kind == 2 else 2)
                item['outside_window'] = item['candidate_start'] >= base+0x20000
        else:
            off, kind, alg, ver, rate, n = struct.unpack_from('<HHIIII', data, pos)
            pos += 20
            item.update(algorithm=alg, version=ver >> 8, sr_raw=rate)
        end = pos+n
        pos = end if fw else (end+3) & ~3
        if pos > len(data):
            raise ValueError("short payload or padding")
        item.update(type=kind, offset=off, length=n)
        items.append(item)
    return dict(magic=data[:4].decode(), version=v, records=items,
                sha256=hashlib.sha256(data).hexdigest())


def scan(path):
    hits = []
    total = 0
    with zipfile.ZipFile(path) as z:
        for i, info in enumerate(z.infolist()):
            if info.file_size > 128*1024**2 or total+info.file_size > 512*1024**2:
                raise ValueError("scan budget exceeded")
            b = z.read(info)
            total += len(b)
            for sig in (b'WMFW', b'WMDR', b'.wmfw', b'WISCE'):
                if sig in b:
                    hits.append([i, sig.decode(), b.index(sig), b.count(sig)])
    return dict(bytes=total, hits=hits)


if __name__ == '__main__':
    for name in sys.argv[1:]:
        p = Path(name)
        print(json.dumps(scan(p) if p.suffix == '.apk' else inventory(p.read_bytes())))
