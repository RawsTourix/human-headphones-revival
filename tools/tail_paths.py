"""Differential checks of S29 slices on synthetic records. Never enter callbacks."""
from hashlib import sha256
from pathlib import Path
import sys
import json

from check251 import verify
from source251 import linear
from slice251 import Slice
from check_flash251 import SHA, read_apk_ids


def check(blob, listings):
    if sha256(blob).hexdigest() != SHA:
        raise ValueError("expected original S29 boot component")
    rows = linear(blob, 64, 0x1aa4)
    cases = pages = 0
    slots = {4096: 0xff2ce8, 32768: 0xff2cfe, 65536: 0xff2d14}
    # Initialize just after record fetch. Stack locations follow the two paths.
    for base in (0x1ecf, 0x1f1f, 0x1f6f):
        for size in (*slots, 0, 4095, 4097, 16384, 65535, 65537, 0xffffffff):
            for direct in (True, False):
                vm = Slice(rows, dict(enumerate(blob, 0x800000)))
                vm.store(0xf06c, 4, 0x800000 + base)
                vm.put('SPX', 0x6000)
                record = 0x840004 if direct else 0xee60
                vm.put('DR0' if direct else 'WR12', record)
                if direct:
                    vm.store(0x5ffd, 4, record)
                src, dst = 0x123000, 0x420000
                for i, x in enumerate((size, src, dst)):
                    vm.store(record + 4*i, 4, x)
                stop = vm.run(0x1345 if direct else 0x15e9, stops={0x13be, 0x164a})
                cases += 1
                if size not in slots:
                    if stop != (0x13be if direct else 0x164a):
                        raise ValueError(('unexpected dispatch', size))
                    continue
                if rows[stop].asm() != 'ECALL @DR0' or (vm.get('DR0'), vm.get('DR4')) != (slots[size], dst):
                    raise ValueError(('dispatch', size, stop))
                vm.put('WR14', 0xef00)
                for j in range(size // 256):
                    if direct:
                        vm.put('WR12', j)
                        vm.run(0x1435, stops={0x144a})
                        count = vm.get('WR6')
                        stop = vm.run(0x13c6)
                    else:
                        vm.put('WR6', j)
                        vm.run(0x16af, stops={0x16c6})
                        count = vm.get('WR4')
                        stop = vm.run(0x1652, stops={0x166c})
                    if count != size // 256 or (vm.get('DR4'), vm.get('WR2'), vm.get('WR0')) != (src+j*256, 0xef00, 256):
                        raise ValueError(('source', size, j))
                    if direct and (stop != 0x13f2 or vm.get('DR8') != 0xff2e04):
                        raise ValueError('source callback')
                    vm.run(0x13f8 if direct else 0x1674)
                    if (vm.get('DR4'), vm.get('WR2'), vm.get('DR8')) != (dst+j*256, 0xef00, 0xff2d28):
                        raise ValueError(('destination', size, j))
                    pages += 1
    # Start after the ID acquisition call. Record the two arguments, never
    # execute the status helpers. Include unmatched classifier keys.
    pairs = {}
    keys = verify(rows, blob)["classifier"]
    for key in keys:
        pair = []
        for start, end in ((0x16df, 0x1765), (0x1774, 0x17fe)):
            vm = Slice(rows, {})
            vm.put('WR14', 0xee00)
            vm.store(0xee00, 3, int(key, 16))
            stop = vm.run(start, stops={end} | {p for p in rows
                                              if start <= p < end and rows[p].name == 'ECALL'})
            pair.append(None if stop == end else [rows[stop].args[0], vm.get('R11')])
        if (pair[0] or [None])[0] != (pair[1] or [None])[0]:
            raise ValueError(('asymmetry', key))
        pairs[key] = pair
    if {k for k, pair in pairs.items() if pair[0]} != set(read_apk_ids(listings, keys)):
        raise ValueError("status dispatch differs from Android ID set")
    return dict(status_pairs=pairs, sha256=SHA, dispatch_cases=cases, page_pairs=pages,
                expected_page_counts=[k//256 for k in slots])


if __name__ == '__main__':
    print(json.dumps(check(Path(sys.argv[1]).read_bytes(), Path(sys.argv[2])), sort_keys=True))
