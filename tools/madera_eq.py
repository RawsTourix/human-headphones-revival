"""Read-only inspection of candidate Linux Madera EQ controls."""


def gains(first, second):
    if any(type(x) is not int or not 0 <= x <= 65535 for x in (first, second)):
        raise ValueError("expected two u16 words")
    codes = [(x >> k) & 31 for x, k in
             ((first, 11), (first, 6), (first, 1), (second, 11), (second, 6))]
    return dict(enabled=bool(first & 1), mode=bool(second & 1), codes=codes,
                db=[c-12 if c <= 24 else None for c in codes])


def accepted(mode, a, b):
    """Mathematical form of the driver's inequality, not physical validation."""
    if not all(-32768 <= v <= 32767 for v in (a, b)):
        raise ValueError("signed words")
    if mode:
        return abs(b) < 4096 and abs(a) < 4096-b
    return abs(a) < 4096


def inspect_prefix(data):
    """First 18 big-endian words of the coefficient control, not a WMDR file."""
    if len(data) < 36:
        raise ValueError("short coefficient prefix")
    w = [int.from_bytes(data[i:i+2], 'big', signed=True) for i in range(0, 36, 2)]
    modes = (bool(w[0] & 1), True, True, True, False)
    return [accepted(mode, w[i], w[i+1]) for mode, i in zip(modes, (1, 4, 8, 12, 16))]
