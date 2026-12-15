"""S29 offline descriptor proof. Never accesses an external bus."""
import hashlib
import json
from pathlib import Path
import sys
from check_flash251 import SHA
from slice251 import Slice
from source251 import linear


def verify(blob):
    if hashlib.sha256(blob).hexdigest() != SHA:
        raise ValueError('unknown input')
    rows = linear(blob, 64, 0x1aa4)
    vm = Slice(rows, dict(enumerate(blob, 0x800000)))
    vm.run(0x2a9, stops={0x2b5})
    sites = []
    for pc, op in rows.items():
        if op.asm() == 'MOV DR0,0xf03b':
            stop = vm.run(pc)
            if rows[stop].asm() != 'ECALL @DR4' or vm.get('DR4') != 0x8002f0:
                raise ValueError(hex(pc))
            sites.append(hex(stop))
    # Model the caller-local stack before the copy loop. The three bytes
    # above the copied descriptor are an explicit call-frame hypothesis.
    descriptors = []
    for pc, stop, lens in [(0x3a3, 0x3dd, (1, 3)), (0x5da, 0x614, (2, 0)),
                           (0xc40, 0xc83, (4, 0))]:
        v = Slice(rows, {})
        v.put('SPX', 0x6000)
        v.put('DR12', 0)
        v.run(pc, stops={stop})
        words = [v.load(0x5ff3+i*2, 2) for i in range(7)]
        if tuple(words[:2]) != lens:
            raise ValueError(words)
        descriptors.append(words)
    # Follow decoded register aliases, log indexed byte pairs, no SFR model.
    expected = [0xa2, 0xa8, 0xa0, 0xa6, 0x9e, 0xa4, 0x8a]
    for j in range(113):
        data = (1 << j-1 if j else 0).to_bytes(14, 'big')
        v = Slice(rows, dict(enumerate(data, 0x6000-16)))
        v.put('SPX', 0x6000)
        trace = {}
        for pc, op in rows.items():
            if 0x308 <= pc < 0x386:
                dst, src = op.args
                if dst == '0xc1':
                    index = int(src[1:], 0)
                elif dst == '0xe2':
                    trace[index] = v.get(src)
                else:
                    v.run(pc, stops={pc+op.size})
        if bytes(trace[k+i] for k in expected for i in range(2)) != data:
            raise ValueError(j)
    # Treat the status read as an unknown byte, stop before every helper.
    results = {}
    for arg in (7, 0):
        for status in range(256):
            v = Slice(rows, {})
            v.put('R15', arg)
            v.put('R11', status)
            pairs = []
            for pc, op in rows.items():
                if not 0xbfb <= pc < 0xc22:
                    continue
                if op.name == 'ECALL' and op.args == ('0x8005bf',):
                    pairs.append((v.get('R11'), v.get('R7')))
                elif op.name == 'SLL':
                    reg, = op.args
                    v.put(reg, v.get(reg)*2)
                else:
                    v.run(pc, stops={pc+op.size})
            if pairs != [(1, (status & 128) + arg*4 + 3), (49, 64), (17, 0)]:
                raise ValueError((status, arg))
            results[str(arg)] = (pairs[0][1] >> 2) & 31
    return dict(status_cases=512, bp=results, sites=sites, descriptors=descriptors, vectors=113)


if __name__ == '__main__':
    print(json.dumps(verify(Path(sys.argv[1]).read_bytes())))
