"""Check archived dex_listing.py output only. No APK execution or transport."""
from hashlib import sha256
from pathlib import Path
import sys


def check(folder):
    helper = folder / 'com.humaninc.airohalibrary.ByteUtil.txt'
    manager = folder / 'com.human.sound.data.manager.DeviceManager.txt'
    lines = helper.read_text(encoding='utf8').splitlines()
    start, = [i for i, line in enumerate(lines)
              if line.startswith('M getUint16FromBytes ([B)I ')]
    # Bind the arithmetic below to one exact nine-instruction listing.
    body = '\n'.join(lines[start + 1:start + 10]) + '\n'
    if sha256(body.encode()).hexdigest() != (
            'd2eed74fa2e67743028594c6ebbf28062b62ae7a3b8d0e62beb1f55d309b0fd7'):
        raise ValueError('Unknown helper instructions')
    code = manager.read_text(encoding='utf8').split('\nM handleNotification ')[1].split('\nM ')[0]
    for pattern in [', 12289\n', ', 12319\n', '->getUint16FromBytes([B)I',
                    'PowerDownEvent;-><init>(Z I)V', 'ClassicOffTimerChargerEvent;-><init>(I)V']:
        if pattern not in code:
            raise ValueError(f'Missing marker {pattern!r}')
    print(folder.name, lines[start], 'handler markers found')


def compare():
    outputs = set()
    matches = 0
    for pair in range(65536):
        data = pair.to_bytes(2, 'big')
        signed_high = int.from_bytes(data[:1], 'big', signed=True)
        result = (signed_high & 0xff00) | (data[1] & 0xff)
        outputs.add(result)
        matches += result == pair
    return len(outputs), matches


if __name__ == '__main__':
    root = Path(sys.argv[1])
    for version in ('407108', '653605', '1362323'):
        check(root / version)
    print('Distinct outputs, matches with unsigned big-endian:', compare())
