"""Offline structural index of S29. No execution or transport. Offsets are file bytes."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import sys

REF = '9f069ec8afdbe122b8e13704afc0f44e69abccdd71ab3c4be1446e8c00aec736'
START, END = 0x40, 0x1aa4


def tables():
    def reverse(i, bits):
        return int(f'{i:0{bits}b}'[::-1], 2)

    def crc8(v):
        for _ in range(8):
            v = ((v << 1) ^ (0x31 if v & 128 else 0)) & 255
        return v

    def crc16(v):
        for _ in range(8):
            v = (v >> 1) ^ (0x8408 if v & 1 else 0)
        return v.to_bytes(2, 'big')

    return {0x1aa4: bytes(map(crc8, range(256))),
            0x1ba4: bytes(reverse(i, 4) for i in range(16)),
            0x1bb4: b''.join(map(crc16, range(256))),
            0x1db4: bytes(reverse(i, 8) for i in range(256))}


def candidates(data, op):
    return {i: int.from_bytes(data[i+1:i+4], 'big')
            for i in range(START, END-3) if data[i] == op}


def analyze(data):
    if len(data) != 8192 or sha256(data).hexdigest() != REF:
        raise ValueError('S29 fingerprint required')
    checks = {}
    for offset, table in tables().items():
        checks[hex(offset)] = {
            'size': len(table), 'exact': data[offset:offset+len(table)] == table,
            'literal_be16': [hex(i) for i in range(START, END-1)
                             if data[i:i+2] == offset.to_bytes(2, 'big')]}
    calls = candidates(data, 0x9a)
    jumps = candidates(data, 0x8a)
    # Same opcode positions, different byte orders / address windows.
    scores = {}
    for order in ['big', 'little']:
        for base in (0, 0x800000, 0xff0000):
            scores[f'{order}:{base:06x}'] = sum(
                START <= int.from_bytes(data[i+1:i+4], order)-base < END for i in calls)
    def fmt(d):
        return {f'{i:04x}': f'{v:06x}' for i, v in d.items()}
    tail = {i: int.from_bytes(data[i:i+4], 'big') for i in range(0x1ebf, 0x1fbf, 4)}
    return dict(sha256=REF, region_end_exclusive=hex(END), tables=checks,
                call_scores=scores, call_sites=fmt(calls),
                distinct_targets=len(set(calls.values())),
                jumps_unfiltered=fmt(jumps),
                target_counts={f'{v:06x}': n for v, n in Counter(calls.values()).most_common()},
                prefixed_calls=sum(data[i-1] == 0xa5 for i in calls),
                eret_bytes=data[START:END].count(0xaa),
                header_be32=fmt({i: int.from_bytes(data[i:i+4], 'big')
                                 for i in range(0, START, 4)}),
                tail_be32=fmt(tail), tail_banks=dict(Counter(hex(v >> 16) for v in tail.values())),
                padding_ff=len(data)-len(data.rstrip(b'\xff')))


if __name__ == '__main__':
    print(json.dumps(analyze(Path(sys.argv[1]).read_bytes()), indent=2))
