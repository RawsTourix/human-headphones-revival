"""Passive offline decoders. No radio, device writes or network access."""
import argparse
import hashlib
import json
from pathlib import Path
from struct import Struct, unpack_from

HEADER = Struct('>HBH')
BOOT_SHA = '9f069ec8afdbe122b8e13704afc0f44e69abccdd71ab3c4be1446e8c00aec736'


def advertisement(data):
    """Recognize only the unambiguous five-byte form, without displaying the ID."""
    offset = 0
    while offset < len(data):
        length = data[offset]
        if not length:
            break
        end = offset + 1 + length
        if end > len(data):
            raise ValueError('truncated AD structure')
        if length == 8 and data[offset+1:offset+4] in (b'\xff\x05\xe1', b'\xff\xe1\x05'):
            role = {0x52: 'Creator', 0x4c: 'Joiner'}.get(data[offset+4])
            if role:
                return dict(candidate=role)
        offset = end
    return dict(candidate=None)


def boot_capture(pairs):
    """Validate 32 ordered, already correlated ACL request/response pairs."""
    if len(pairs) != 32:
        raise ValueError('expected 32 pairs')
    blocks = []
    group = None
    for i, (req, resp) in enumerate(pairs):
        if (len(req) != 12 or req[:6] != bytes.fromhex('02000f070009')
                or req[6] not in (4, 5) or group not in (None, req[6])
                or int.from_bytes(req[7:10], 'big') != i * 256
                or req[10:] != b'\x01\x00' or len(resp) != 267
                or resp[5:7] != req[5:7] or resp[7] != 0):
            raise ValueError(f'inconsistent pair {i}')
        group = req[6]
        blocks.append(resp[11:])
    return boot(b''.join(blocks))


def battery(p):
    if len(p) == 2:
        return list(p)
    if len(p) >= 10:
        return [p[4], p[9]]
    raise ValueError('invalid battery length')


def firmware(p):
    if len(p) not in (6, 10):
        raise ValueError('unsupported version layout')
    parts = p[2:] if len(p) == 6 else p[3::2]
    return dict(major=p[0], software=p[1] & 127, high_bit=bool(p[1] & 128),
                **dict(zip(('airoha', 'bsam', 'lsam', 'nxp'), parts)))


def decode(raw, kind):
    """One complete characteristic value. Kind is supplied, never guessed."""
    if len(raw) < (2 if kind == 'event' else HEADER.size):
        raise ValueError('short frame')
    code = int.from_bytes(raw[:2], 'big')
    info = dict(kind=kind, wire_id=f'{code:04X}')
    if kind == 'event':
        payload = raw[2:]
        if code == 0x302c:
            info['battery'] = battery(payload)
    elif kind in ('request', 'response', 'xsam'):
        _, flags, seq = HEADER.unpack_from(raw)
        info.update(flags=flags, seq=seq)
        payload = raw[5:]
        if kind == 'xsam':
            if code not in (0xf09b, 0xb09b) or flags not in (5, 13) or len(payload) < 3:
                raise ValueError('unsupported XSAM frame')
            payload, trailer = payload[:-2], payload[-2:]
            if sum(payload) & 0xffff != int.from_bytes(trailer, 'big'):
                raise ValueError('bad XSAM sum')
            info['final'] = bool(flags & 8)
        else:
            info.update(id=f'{code & 0x7fff:04X}', ack_bit=bool(code & 0x8000))
            if kind == 'response' and not flags & 1:
                if code & 0x7fff == 0x129:
                    if len(payload) < 6:
                        raise ValueError('short multipass')
                    info['multipass'] = dict(assistant=payload[0], prompts=payload[1] == 1,
                                             auto_pause=payload[2] == 1, clasped=payload[-3] == 1,
                                             mode=payload[-2], mode_arg=payload[-1])
                if code & 0x7fff == 0x116:
                    info['version'] = firmware(payload)
                if code & 0x7fff == 0x100:
                    info['battery'] = battery(payload)
                if code & 0x7fff == 0x101 and payload:
                    info['mode'] = payload[0]
                    if payload[0] == 8:
                        if len(payload) < 2:
                            raise ValueError('missing FADE value')
                        info['blend'] = payload[1]
    else:
        raise ValueError('unknown kind')
    return dict(info, payload=payload.hex())


def bins(data):
    """Conservative recognition of the versioned Airoha variant only."""
    if not data.startswith(b'AIROHA') or len(data) < 514 or len(data) % 257:
        raise ValueError('expected header and whole 257-byte records')
    pages = [data[n:n+257] for n in range(257, len(data), 257)]
    return dict(version=unpack_from('<BBHH', data, 7), pages=len(pages),
                blank=sum(p[1:] == b'\xff'*256 for p in pages),
                sha256=hashlib.sha256(data).hexdigest())


def boot(data):
    digest = hashlib.sha256(data).hexdigest()
    return dict(length=len(data), sha256=digest, matches_653605=digest == BOOT_SHA)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('kind', choices=['ad', 'capture', 'request', 'event', 'response', 'xsam', 'bins', 'boot'])
    parser.add_argument('value', help='hex frame, or path for bins/boot/capture')
    args = parser.parse_args()
    if args.kind == 'ad':
        result = advertisement(bytes.fromhex(args.value))
    elif args.kind == 'capture':
        pairs = json.loads(Path(args.value).read_text())
        result = boot_capture([(bytes.fromhex(q), bytes.fromhex(r)) for q, r in pairs])
    elif args.kind in ('bins', 'boot'):
        result = (bins if args.kind == 'bins' else boot)(Path(args.value).read_bytes())
    else:
        result = decode(bytes.fromhex(args.value), args.kind)
    print(json.dumps(result))
