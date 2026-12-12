"""Interpret only the 653605 XSAM closure on synthetic data. No Android I/O."""
import operator
from pathlib import Path
import sys
from human import decode

OPS = {'add': operator.add, 'sub': operator.sub, 'mul': operator.mul,
       'and': operator.and_, 'shr': operator.rshift}


def run(lines, data, size, index, code):
    # Model Kotlin Ref.IntRef objects, AtomicBoolean and a stub send sink.
    fields = {'$payload': data, '$packetSize': size, '$command': code, 'this$0': None,
              '$isFinalPacket': {}, '$payloadPosIndex': {'element': index * size},
              '$packetNumber': {'element': index}, '$checksum': {}, '$packetPayloadSize': {}}
    regs = {'v9': fields}
    pos = {int(line.split()[0], 16): i for i, line in enumerate(lines)}
    pc = 0
    for _ in range(20000):
        addr, op, *args = lines[pc].replace(',', '').split()
        pc += 1
        a, b, c = (args + [None]*3)[:3]
        if op.startswith('const'):
            regs[a] = int(b)
        elif op in ('iget', 'iget-object', 'iput'):
            key = c.split('->')[1]
            if op == 'iput':
                regs[b][key] = regs[a]
            else:
                regs[a] = regs[b][key]
        elif op == 'array-length':
            regs[a] = len(regs[b])
        elif op == 'new-array':
            if not 0 <= regs[b] <= 4096:
                raise ValueError('unexpected array size')
            regs[a] = bytearray(regs[b])
        elif op == 'aget-byte':
            x = regs[b][regs[c]]
            regs[a] = x if x < 128 else x - 256
        elif op == 'aput-byte':
            regs[b][regs[c]] = regs[a] & 255
        elif op == 'int-to-byte':
            regs[a] = ((regs[b] + 128) & 255) - 128
        elif op.startswith(('if-', 'goto')):
            if (op == 'goto' or (op == 'if-eqz' and not regs[a]) or
                    (op == 'if-ge' and regs[a] >= regs[b]) or
                    (op == 'if-lt' and regs[a] < regs[b])):
                pc = pos[int(addr, 16) + 2*int(args[-1][:-1], 16)]
        elif op.startswith('invoke-'):
            method = lines[pc-1].split('->')[1].split('(')[0]
            if method == 'set':
                regs[a]['value'] = regs[b]
            elif method == 'get':
                result = regs[a]['value']
            elif method == 'copyOfRange':
                result = regs[a][regs[b]:regs[c]]
            elif method == 'constructor-impl':
                result = regs[a]
            elif method == 'sendXSAMOTAPacket':
                return bytes(regs[b])
            else:
                raise ValueError(method)
        elif op.startswith('move-result'):
            regs[a] = result
        elif op.split('-')[0] in OPS:
            left = regs[a if '/2addr' in op else b]
            right = int(c) if '/lit' in op else regs[b if '/2addr' in op else c]
            regs[a] = OPS[op.split('-')[0]](left, right)
        else:
            raise ValueError(op)
    raise RuntimeError('step limit')


def check(root):
    src = next(Path(root).glob('*.AtmelOTAOperation$sendNewFirmwareData$sendData$1.txt'))
    body = src.read_text().split('M invoke ()V 0x221f58\n')[1].splitlines()
    count = 0
    for code in (0xf09b, 0xb09b):
        for width in (1, 17, 245, 300):
            for length in (width, width+1, width*2, width*2+1):
                data = bytes((i*47+129) % 256 for i in range(length)) if width < 300 else b'\xff'*length
                for index, offset in enumerate(range(0, length, width)):
                    frame = run(body, data, width, index, code)
                    d = decode(frame, 'xsam')
                    if (d['seq'], d['wire_id'], d['payload'], d['final']) != (
                            index, f'{code:04X}', data[offset:offset+width].hex(), offset+width >= length):
                        raise ValueError(d)
                    count += 1
    print(count, 'synthetic frames OK')


if __name__ == '__main__':
    check(sys.argv[1])
