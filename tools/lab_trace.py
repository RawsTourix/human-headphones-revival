"""Offline Human Lab trace comparison. One clock domain, no transport."""
import json
import sys
from pathlib import Path
try:
    from .human import decode
except ImportError:
    from human import decode


def replay(rows):
    seen = set()
    result = []
    for row in rows:
        session, side, role, kind = (row[k] for k in ('session', 'side', 'role', 'kind'))
        stamp, order = row['t_ns'], row['order']
        if not all(type(i) is int and i >= 0 for i in (stamp, order)):
            raise ValueError('bad clock')
        if (not isinstance(session, str) or not session or side not in ('L', 'R', '?')
                or role not in ('Creator', 'Joiner', '?') or kind not in ('request', 'response', 'event')):
            raise ValueError('unknown identity or kind')
        if (session, order) in seen:
            raise ValueError('duplicate source order')
        seen.add((session, order))
        raw = bytes.fromhex(row['hex'])
        decoded = decode(raw, kind)
        result.append((session, stamp, order, side, role, kind, raw.hex(), decoded))
    return sorted(result)


def compare(expected, observed, tolerance_ns=0):
    if type(tolerance_ns) is not int or tolerance_ns < 0:
        raise ValueError('bad tolerance')
    a, b = replay(expected), replay(observed)
    diffs = []
    for i in range(max(len(a), len(b))):
        if i >= min(len(a), len(b)):
            diffs.append((i, 'missing' if i >= len(b) else 'extra'))
        elif a[i][0] != b[i][0] or a[i][3:7] != b[i][3:7]:
            diffs.append((i, 'frame'))
        elif abs(a[i][1]-b[i][1]) > tolerance_ns:
            diffs.append((i, 'time'))
    return diffs


if __name__ == '__main__':
    def read(p):
        return [json.loads(line) for line in Path(p).read_text(encoding='utf8').splitlines()]
    differences = compare(read(sys.argv[1]), read(sys.argv[2]), int(sys.argv[3]))
    print(json.dumps(differences))
    sys.exit(bool(differences))
