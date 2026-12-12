"""Bounded offline register slices. Abstract call stack, explicit sparse memory.
Stops before indirect calls. Only equality/Z consumers are modeled.
"""
import re
from functools import lru_cache


@lru_cache(None)
def layout(r):
    if r in ('SPX', 'DPX'):
        return (60 if r == 'SPX' else 56, 4)
    m = re.fullmatch(r'([WD]?)R(\d+)', r)
    if not m:
        raise ValueError(r)
    return int(m[2]), {'':1,'W':2,'D':4}[m[1]]


class Slice:
    def __init__(self, rows, memory):
        self.rows = rows
        self.mem = memory
        self.regs = {}
        self.seen = set()
        self.zero = None

    def put(self, r, value):
        start, width = layout(r)
        self.store(start, width, value, self.regs)

    def get(self, r):
        start, width = layout(r)
        return self.load(start, width, self.regs)

    def store(self, addr, width, value, space=None):
        space = self.mem if space is None else space
        for k in range(width):
            space[addr+k] = (value >> (8*(width-1-k))) & 255

    def load(self, addr, width, space=None):
        space = self.mem if space is None else space
        return int.from_bytes(bytes(space[addr+k] for k in range(width)), 'big')

    def address(self, arg):
        if arg.startswith('0x'):
            addr = int(arg, 16)
            if addr < 256:
                raise ValueError('unmodeled direct byte or SFR')
            return addr
        m = re.fullmatch(r'@(\w+)([+-]0x[0-9a-f]+)?', arg)
        if not m:
            raise ValueError(arg)
        x = self.get(m[1])
        if x > 0xffffff:
            raise ValueError('noncanonical base')
        return (x + int(m[2] or '0', 0)) & (65535 if m[1].startswith('W') else 0xffffff)

    def run(self, pc, limit=20000, stops=()):
        calls, saved = [], []
        for _ in range(limit):
            if pc in stops:
                return pc
            size, m, args = self.rows[pc]
            nxt = pc + size
            if m == 'ECALL' and args[0].startswith('@'):
                return pc
            self.seen.add(pc)
            if m == 'ERET':
                if not calls:
                    if saved:
                        raise ValueError('unbalanced saves')
                    return None
                nxt = calls.pop()
            elif m == 'ECALL':
                calls.append(nxt)
                nxt = int(args[0], 0)-0x800000
            elif m in ('SJMP', 'JE', 'JNE', 'JZ', 'JNZ'):
                if m in ('JE', 'JNE') and self.zero is None:
                    raise ValueError('undefined Z')
                take = (m == 'SJMP' or (m == 'JE' and self.zero)
                        or (m == 'JNE' and not self.zero)
                        or (m == 'JZ' and not self.get('R11'))
                        or (m == 'JNZ' and self.get('R11')))
                if take:
                    nxt = int(args[0], 0)-0x800000
            elif m == 'PUSH':
                saved.append((args[0], self.get(args[0])))
            elif m == 'POP':
                r, value = saved.pop()
                if r != args[0]:
                    raise ValueError('asymmetric save')
                self.put(r, value)
            elif m == 'CLR' and args == ('R11',):
                self.put('R11', 0)
            elif m == 'SWAP':
                x = self.get('R11')
                self.put('R11', (x<<4) | (x>>4))
            elif m == 'MOV' and args[0].startswith(('@','0x')):
                self.store(self.address(args[0]), layout(args[1])[1], self.get(args[1]))
            elif m in ('MOV','MOVZ','INC','DEC','ADD','SUB','CMP','XRL','ORL','ANL'):
                dst, src = args
                width = layout(dst)[1]
                if src.startswith('#'):
                    y = int(src[1:], 0)
                elif src.startswith(('@','0x')):
                    y = self.load(self.address(src), width)
                elif m == 'XRL' and src == dst:
                    y = 0
                else:
                    y = self.get(src)
                if m in ('MOV','MOVZ'):
                    self.put(dst, y)
                else:
                    x = 0 if m == 'XRL' and dst == src else self.get(dst)
                    value = {'INC':x+y, 'ADD':x+y, 'SUB':x-y, 'CMP':x-y, 'DEC':x-y,
                             'XRL':x^y, 'ORL':x|y, 'ANL':x&y}[m]
                    self.zero = (value % (1 << (width*8))) == 0
                    if m != 'CMP':
                        self.put(dst, value)
            else:
                raise ValueError(f'unsupported at {pc:x}: {m}')
            pc = nxt
        raise TimeoutError(hex(pc))
