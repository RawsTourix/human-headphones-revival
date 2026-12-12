"""Offline C251 Source subset. No fallback to a reference listing."""
from typing import NamedTuple


class Op(NamedTuple):
    size: int
    name: str
    args: tuple

    def asm(self):
        return (self.name + ' ' + ','.join(self.args)).strip()


def reg(width, index):
    if not (0 <= index < 16 and width in (1, 2, 4)):
        raise ValueError('bad register')
    if width == 4 and index in (14, 15):
        return ('DPX', 'SPX')[index-14]
    if width == 4 and index > 7:
        raise ValueError('reserved dword')
    return {1: 'R', 2: 'WR', 4: 'DR'}[width] + str(width * index)


def disp(raw):
    return int.from_bytes(raw, 'big', signed=True)


def decode(buf, pc, base=0x800000):
    if not 0 <= pc < len(buf):
        raise ValueError('bad offset')
    raw = buf[pc:pc+4]
    op = raw[0]
    b, c, _ = raw[1:].ljust(3, b'\0')
    i, j = b >> 4, b & 15

    def emit(n, name, *args):
        if len(raw) < n:
            raise ValueError('short instruction')
        return Op(n, name, args)

    def branch(n, name, *args):
        return emit(n, name, *args, hex(base+pc+n+disp(raw[n-1:n])))

    def mov(n, r, mem, store):
        return emit(n, 'MOV', *((mem, r) if store else (r, mem)))

    simple = {0: 'NOP', 0xaa: 'ERET', 4: 'INC R11', 0x14: 'DEC R11',
              0x23: 'RL R11', 0xc4: 'SWAP R11', 0xe4: 'CLR R11',
              0xc3: 'CLR CY', 0xd3: 'SETB CY'}
    if op in simple:
        return emit(1, *simple[op].split())
    jumps = {0x80:'SJMP', 0x28:'JLE', 0x38:'JG', 0x40:'JC', 0x50:'JNC',
             0x60:'JZ', 0x68:'JE', 0x70:'JNZ', 0x78:'JNE'}
    if op in jumps:
        return branch(2, jumps[op])
    if op in (0x20, 0x30, 0xd5):
        return branch(3, {32:'JB',48:'JNB',213:'DJNZ'}[op],
                      hex(b) if op == 0xd5 else f'bit({hex(b)})')
    if op == 0xa5 and 0xd8 <= b <= 0xdf:
        return branch(3, 'DJNZ', reg(1, b&7))
    if op == 0xa5 and 0xb8 <= b <= 0xbf:
        return branch(4, 'CJNE', reg(1, b&7), '#'+hex(c))
    if op in (0x8a, 0x9a):
        return emit(4, 'ECALL' if op == 0x9a else 'EJMP', hex(int.from_bytes(raw[1:], 'big')))
    if op == 2:
        return emit(3, 'LJMP', hex(((base+pc+3)&0xff0000) | (b<<8) | c))
    if op == 0x99 and j == 8:
        return emit(2, 'ECALL', '@'+reg(4, i))
    if op in (0xc2, 0xd2):
        return emit(2, 'CLR' if op == 0xc2 else 'SETB', f'bit({hex(b)})')
    if op in (5, 21):
        return emit(2, 'INC' if op == 5 else 'DEC', hex(b))
    if op in (0xe5, 0xf5):
        return mov(2, 'R11', hex(b), op == 0xf5)
    if op == 0x75:
        return emit(3, 'MOV', hex(b), '#'+hex(c))
    if op in (0x24, 0x44, 0x54, 0x74):
        return emit(2, {2:'ADD',4:'ORL',5:'ANL',7:'MOV'}[op>>4], 'R11', '#'+hex(b))
    if op in (0xca, 0xda) and j in (8, 9, 11):
        return emit(2, 'PUSH' if op == 0xca else 'POP', reg(j-7, i))
    if op == 10:
        return emit(2, 'MOVZ', reg(2, i), reg(1, j))
    if op == 0x3e and j == 0:
        return emit(2, 'SLL', reg(1, i))
    if op in (11, 27):
        if j in (8, 10) and not c&15:
            return mov(3, reg(2, c>>4), '@'+reg(j-6, i), op == 27)
        if j>>2 in (0,1,3) and (j&3) < 3:
            return emit(2, 'INC' if op == 11 else 'DEC', reg(1+(j>>2), i),
                        '#'+hex(1<<(j&3)))
    if op & 15 == 9 and op < 0x80:
        addr = reg(4 if op&32 else 2, j)
        return mov(4, reg(2 if op&64 else 1, i),
                   f'@{addr}{disp(raw[2:]):+#x}', bool(op&16))
    if op in (0x7a, 0x7e):
        if j in (9, 11) and not c&15:
            return mov(3, reg(1, c>>4), '@'+reg(j-7, i), op == 0x7a)
        if j in (1, 3, 7, 15):
            n = 3 if j == 1 else 4
            return mov(n, reg({1:1,3:1,7:2,15:4}[j], i),
                       hex(int.from_bytes(raw[2:n], 'big')), op == 0x7a)
    names = {2:'ADD',4:'ORL',5:'ANL',6:'XRL',7:'MOV',8:'DIV',9:'SUB',10:'MUL',11:'CMP'}
    if op>>4 in names:
        name = names[op>>4]
        if op in (0x2e,0x4e,0x5e,0x7e,0x9e,0xbe) and j in (0,4,8,12):
            n = 3 if not j else 4
            v = int.from_bytes(raw[2:n], 'big') | (0xffff0000 if j == 12 else 0)
            return emit(n, name, reg({0:1,4:2,8:4,12:4}[j], i), '#'+hex(v))
        if op in (0x2d,0x2f,0x4c,0x4d,0x5d,0x6c,0x6d,0x7c,0x7d,0x7f,
                  0x8d,0x9d,0xac,0xad,0xbc,0xbd,0xbf):
            w = (op&3)+1
            return emit(2, name, reg(w, i), reg(w, j))
    raise ValueError(f'unsupported encoding at {pc:x}: {raw.hex()}')


def linear(buf, start, stop, base=0x800000):
    rows = {}
    while start < stop:
        row = rows[start] = decode(buf, start, base)
        start += row.size
    if start != stop:
        raise ValueError('crossed boundary')
    return rows
