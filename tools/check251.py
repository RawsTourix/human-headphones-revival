"""Exercise S29 offline slices against mathematical oracles, no device I/O."""
import binascii
from collections import Counter
import random

from boot251_audit import crc8, reverse
from slice251 import Slice

REV = bytes(reverse(n, 8) for n in range(256))


def crc(data, seed):
    return binascii.crc_hqx(data.translate(REV), seed)


def verify(rows, image):
    rng = random.Random(1528)
    seen, counts = set(), Counter()
    tables = dict(enumerate(image[0x1aa4:0x1eb4], 0x801aa4))

    def check(vm, start, expected, actual):
        if actual != expected:
            raise ValueError((hex(start), expected, actual))
        seen.update(vm.seen)
        counts[hex(start)] += 1

    for i in range(256):
        data = rng.randbytes(i % 80)
        seed = rng.randrange(65536)
        for start in (64, 155):
            vm = Slice(rows, tables | dict(enumerate(data, 0x2fff0)))
            vm.put('DR0', 0x2fff0)
            vm.put('WR4', seed)
            vm.put('WR6', len(data))
            vm.put('R11', seed)
            vm.put('R15', 0x55)
            stop = vm.run(start)
            if start == 64:
                check(vm, start, (None, crc8(data, seed&255), 85),
                      (stop, vm.get('R11'), vm.get('R15')))
            else:
                check(vm, start, (None, crc(data, seed)), (stop, vm.get('WR6')))

    for bit in range(-1, 512):
        data = bytearray(image[:64])
        if bit >= 0:
            data[bit//8] ^= 1 << (bit%8)
        vm = Slice(rows, tables | dict(enumerate(data, 0x30000)))
        vm.put('DR0', 0x30000)
        vm.put('WR6', 64)
        check(vm, 0x18c3, (None, int(bit < 0)), (vm.run(0x18c3), vm.get('R11')))

    for n in range(66):
        data = n.to_bytes(2, 'big') + rng.randbytes(n)
        vm = Slice(rows, tables | dict(enumerate(data, 0x30000)))
        vm.store(0xf037, 4, 0x30000)
        check(vm, 0x12b4, (None, int(crc(data, 65535) == 0), crc(data, 65535)),
              (vm.run(0x12b4), vm.get('R11'), vm.get('WR6')))

    for n in range(130):
        data = rng.randbytes(n)
        mem = dict(enumerate(data, 0x200))
        vm = Slice(rows, mem.copy())
        vm.put('WR2', n)
        vm.put('WR4', 0x200)
        vm.put('WR6', 0x400)
        check(vm, 0x1a49, (None, mem | dict(enumerate(data, 0x400))),
              (vm.run(0x1a49), vm.mem))
    for dst, src, stop in [(0,1,0x1a9c),(1,0,0x1aa0)]:
        vm = Slice(rows, {})
        vm.put('WR6', dst)
        vm.put('WR4', src)
        check(vm, 0x1a49, stop, vm.run(0x1a49, stops={stop}))

    for start, result in [(0x18c0,1),(0xe9c,5),(0x21c,39)]:
        vm = Slice(rows, {})
        vm.put('R11', 39)
        check(vm, start, (None, result), (vm.run(start), vm.get('R11')))

    # Supply post-validation flags as inputs. Do not run or fake the callbacks.
    for flags in range(4):
        for delta in [0,1,32767,32768,32769,65535] + [rng.randrange(65536) for _ in range(90)]:
            vm = Slice(rows, {})
            vm.put('SPX', 0x1000)
            vm.put('DR12', 0x20000)
            vm.store(0xffd, 4, 0x10000)
            vm.store(0xffc, 1, flags&1)
            vm.store(0xffb, 1, flags>>1)
            v = rng.randrange(65536)
            vm.store(0x1003c, 2, (v+delta)&65535)
            vm.store(0x2003c, 2, v)
            for addr in (0x10000, 0x20000, 0x800030):
                vm.store(addr, 4, addr+7)
            choice = flags if flags != 3 else (1 if delta < 32768 else 2)
            target = [0x800030,0x10000,0x20000][choice]
            stop = vm.run(0x19bc)
            check(vm, 0x19bc, (0x1a40, choice, target+7, (4,8) if not choice else None),
                  (stop, vm.mem[0x9613], vm.get('DR4'),
                   (vm.mem[0x960a],vm.load(0x960b,2)) if not choice else None))
    for value in (0,1,0xfffffffe,0xffffffff):
        vm = Slice(rows, {})
        vm.store(0xf037,4,0x30000)
        vm.store(0x30000,4,value)
        check(vm,0x129e,(None,int(value!=0xffffffff)),(vm.run(0x129e),vm.get('R11')))

    for index, start in enumerate((0x1928,0x1979)):
        callback, reject = [(0x1961,0x1974),(0x19a4,0x19b7)][index]
        for case in ('null','empty','bad_crc','ok'):
            addr = 0 if case == 'null' else 0x30000
            data = bytearray(image[:64])
            if case == 'empty':
                data[:4] = bytes([255])*4
            if case == 'bad_crc':
                data[15] ^= 1
            vm = Slice(rows, tables | (dict(enumerate(data,addr)) if addr else {}))
            vm.put('SPX',0x1000)
            vm.put('DR12',addr)
            vm.store(0xffd,4,addr)
            stop = vm.run(start,stops={reject})
            expected = (callback,int.from_bytes(data[4:8],'big'),addr) if case=='ok' else (reject,None,None)
            actual = (stop,vm.get('DR4'),vm.load(0xf075,4)) if stop==callback else (stop,None,None)
            check(vm,start,expected,actual)

    for code in range(256):
        vm = Slice(rows,{0xf073:code})
        stop = vm.run(0x1259,stops={0x129a})
        if code in (4,8,16,32):
            check(vm,0x1259,(None,0x800000+code*0x20000-4096),(stop,vm.load(0xf037,4)))
        else:
            check(vm,0x1259,(0x129a,16,False),(stop,vm.get('R11'),0xf037 in vm.mem))

    # Invert cumulative subtracts to obtain comparison keys. Same ISA assumptions.
    keys, acc = {}, 0
    for a, row in rows.items():
        if not 0xeb3 <= a <= 0xf27:
            continue
        if row.name in ('DEC','SUB'):
            acc = (acc + (int(row.args[1][1:],0) << (16 if row.args[0]=='WR4' else 0))) & 0xffffffff
        elif row.name in ('JE','JNE'):
            target = a+row.size if row.name=='JNE' else int(row.args[0],0)-0x800000
            keys[acc] = int(rows[target].args[1][1:],0)
    for value in sorted({k+delta for k in keys for delta in (-1,0,1)} | {0,0xffffff}):
        vm = Slice(rows,{})
        vm.put('R11',value>>16)
        vm.put('R7',value>>8)
        vm.put('R6',value)
        check(vm,0xe9f,(None,keys.get(value,0)),(vm.run(0xe9f),vm.get('R11')))
    return dict(classifier={hex(k):v for k,v in keys.items()}, cases=dict(counts), executed=sorted(seen), total=sum(counts.values()))
