"""Interpret the small dispatch body from private listings. No APK execution."""
import json
from pathlib import Path
import re
import struct
import sys
import zipfile

try:
    from .human import battery, firmware
except ImportError:
    from human import battery, firmware

# SwitchMap order checked below. External enum and packet methods are stubs.
COMMANDS = dict(AppbleGetBatteryCmd=256, AppbleGetAiCmd=270, AppbleSetAiCmd=271,
                AppbleGetFwVersion=278, GetCurrCirrusState=257, AppbleEnablePairingCmd=260)
CASES = [256, 257, 270, 271, 270, 271, 270, 278, 260, 0x7015]


def dispatch(lines, targets, cmd, value, state):
    """Input is already parsed. Stop at sendReturnCommand(int[])."""
    regs = {'v4': state, 'v5': value}
    pos = {int(line.split()[0], 16): j for j, line in enumerate(lines)}
    pc = 0
    for _ in range(128):
        addr, op, *args = lines[pc].replace(',', '').split()
        pc += 1
        a, b, c = (args + [None]*3)[:3]
        if op.startswith('const/'):
            regs[a] = int(b)
        elif op in ('const-string', 'new-instance'):
            regs[a] = None
        elif op == 'new-array':
            regs[a] = [None]*regs[b]
        elif op == 'int-to-byte':
            regs[a] = regs[b] & 255
        elif op in ('aput', 'aput-object', 'aput-byte'):
            regs[b][regs[c]] = regs[a]
        elif op == 'sget-object':
            key = b.split('->')[1]
            if key.startswith('$SwitchMap'):
                regs[a] = {n: j for j, n in enumerate(COMMANDS.values(), 1)}
            else:
                regs[a] = {**COMMANDS, 'HEADPHONES': 3, 'FADE': 8, 'SetNewCirrusState': 0x7015}[key]
        elif op == 'aget':
            regs[a] = regs[b].get(regs[c], 0)
        elif op == 'iget-object':
            regs[a] = state['assistant']
        elif op == 'iput-object':
            state['assistant'] = regs[a]
        elif op == 'if-ltz':
            if regs[a] < 0:
                pc = pos[int(addr, 16)+2*int(b[:-1], 16)]
        elif op in ('if-ne', 'if-gt'):
            if (regs[a] != regs[b] if op == 'if-ne' else regs[a] > regs[b]):
                pc = pos[int(addr, 16)+2*int(c[:-1], 16)]
        elif op == 'if-eq':
            if regs[a] == regs[b]:
                pc = pos[int(addr, 16)+2*int(c[:-1], 16)]
        elif op == 'goto':
            pc = pos[int(addr, 16)+2*int(a[:-1], 16)]
        elif op == 'packed-switch':
            if regs[a]:
                pc = pos[targets[regs[a]-1]]
        elif op.startswith('invoke-'):
            method = ' '.join(args).split('->')[1].split('(')[0]
            if method in ('sendReturnCommand', 'sendCommand'):
                return [regs[b], regs[c]]
            if method == 'getBlendValue':
                result = value
            elif method in ('getCommandIdWithoutAck', 'getType', 'getAudioModeState'):
                result = cmd
            elif method in ('ordinal', 'getId', 'fromID'):
                result = regs[a]
            elif method == 'getPayloadByte':
                result = value
            elif method in ('toString', 'd', 'e', '<init>'):
                result = None
            else:
                raise ValueError(method)
        elif op.startswith('move-result'):
            regs[a] = result
        elif op == 'return-void':
            return None
        else:
            raise ValueError(op)
    raise ValueError('step limit')


def run(apk, root):
    path = root/'com.humaninc.airohalibrary.MockAirohaLink.txt'
    source = path.read_text(encoding='utf8')
    method = source.split('\nM handleIncomingAirohaCommand ')[1].split('\nM ')[0].splitlines()
    off = int(method[0].split()[-1], 16)
    targets = []
    with zipfile.ZipFile(apk) as z:
        dex = z.read(source.split()[0])
        if 'packed-switch' in '\n'.join(method):
            mapping = path.with_name(path.stem+'$1.txt').read_text(encoding='utf8')
            names = re.findall(r'sget-object \w+, \S+;->(\w+) ', mapping)
            if names != list(COMMANDS):
                raise ValueError(names)
            magic, count, first, *rel = struct.unpack_from('<HH7i', dex, off+16+0xf0)
            if (magic, count, first) != (256, 6, 1):
                raise ValueError('unexpected packed-switch')
            targets = [0x40+2*i for i in rel]
        dex_hits = [n for n in z.namelist() if n.endswith('.dex') and
                    b'handleIncomingAirohaCommand' in z.read(n)]
    state = {'assistant': 0}
    observations = [dispatch(method[1:], targets, n, v, state)
                    for n, v in zip(CASES, [0, 0, 0, 1, 0, 2, 0, 0, 0, 0])]
    rejected = []
    for idx, parser in ((0, battery), (7, firmware)):
        try:
            parser(bytes(observations[idx][1]))
        except ValueError:
            rejected.append(CASES[idx])
    calls = sum(p.read_text(encoding='utf8').count('->handleIncomingAirohaCommand(')
                for p in root.glob('*.txt'))
    audio = {}
    for name in ('MockAirohaLink', 'HumanAirohaLink'):
        body = (root/f'com.humaninc.airohalibrary.{name}.txt').read_text(encoding='utf8')
        setter = body.split('\nM setAudioMode ')[1].split('\nM ')[0].splitlines()
        audio[name] = [dispatch(setter[1:], [], mode, v, {})
                       for mode, v in [(3, 127), (8, -1), (8, 0), (8, 127), (8, 255), (8, 256)]]
    return dict(audio=audio, code_off=hex(off), targets=targets, results=observations,
                rejected=rejected, direct_listing_refs=calls, dex_hits=dex_hits)


if __name__ == '__main__':
    print(json.dumps(run(sys.argv[1], Path(sys.argv[2]))))
