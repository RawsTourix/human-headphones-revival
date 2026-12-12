"""Independent checks of the first 64 bytes, S29 only. No image modification."""
from binascii import crc_hqx
from pathlib import Path
import sys
import json


def reflected(data):
    crc = 65535
    for octet in data:
        crc ^= octet
        for _ in range(8):
            crc = (crc >> 1) ^ (0x8408 if crc & 1 else 0)
    return crc


def inspect(header):
    if len(header) != 64:
        raise ValueError('expected 64 bytes')
    def mirror(data):
        return bytes(int(f'{n:08b}'[::-1], 2) for n in data)
    crc = reflected(header[:62])
    independent = crc_hqx(mirror(header[:62]), 65535)
    if mirror(independent.to_bytes(2, 'big')) != crc.to_bytes(2, 'little'):
        raise ArithmeticError('CRC disagreement')
    return dict(stored_le=hex(int.from_bytes(header[62:], 'little')), computed=hex(crc),
                residue=reflected(header), detected=sum(
                    reflected(header[:i]+bytes([v ^ (1 << k)])+header[i+1:]) != 0
                    for i, v in enumerate(header) for k in range(8)))


if __name__ == '__main__':
    print(json.dumps(inspect(Path(sys.argv[1]).read_bytes()[:64])))
