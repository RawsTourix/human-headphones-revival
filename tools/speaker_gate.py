"""Exercise one Android UI branch on private dex_listing output. No device I/O."""
from collections import Counter
import json
from pathlib import Path
import sys


def gate(lines, level, clasp, dock):
    regs = dict(v0=level, v1=dock, v2=clasp, v4=1)
    pc = 0x1c2
    for _ in range(32):
        op, args = lines[pc].split(' ', 1)
        parts = args.split(', ')
        a = parts[0]
        if op == 'const/4':
            regs[a] = int(parts[1])
        elif op.startswith('if-'):
            x = regs[a]
            y = 0 if op == 'if-eqz' else regs[parts[1]]
            if {'if-eqz': x == y, 'if-ne': x != y, 'if-gt': x > y}[op]:
                pc += 2*int(parts[-1].removesuffix('h'), 16)
                continue
        elif op == 'sget-object' and '->OnCharger ' in args:
            regs[a] = True
        elif op == 'sget-object' and '->SPEAKER ' in args:
            regs[a] = 'speaker'
        elif op == 'iget-object':
            regs[a] = True  # controller exists in this slice
        elif op.startswith('invoke-'):
            if '->batteryLowForSpeakerMode(' in args:
                return 'low'
            if '->showSpeakerInstructionView(' in args:
                return 'instruction'
            if '->setAudioMode(' in args:
                return regs[parts[1]]
            if '->cancelCountDown(' not in args:
                raise ValueError(args)
        else:
            raise ValueError((pc, op))
        pc = min(k for k in lines if k > pc)
    raise ValueError("unexpected flow")


def verify(root):
    counts = Counter()
    for build in ('407108', '653605', '1362323'):
        f = root/build/'com.human.sound.ui.main.HomeFragmentViewModel.txt'
        body = f.read_text(encoding='utf8').split('M onSpeakerModePressed ()V ')[1].split('\nM ')[0]
        lines = {int(s[:4], 16): s[5:] for s in body.splitlines()[1:] if s}
        for level in range(101):
            for clasp in (False, True):
                for dock in (False, True):
                    expected = 'low' if level <= (4 if clasp and dock else 6) else (
                        'speaker' if clasp else 'instruction')
                    actual = gate(lines, level, clasp, dock)
                    if expected != actual:
                        raise ValueError((build, level, clasp, dock, actual))
                    counts[actual] += 1
    return counts


if __name__ == '__main__':
    print(json.dumps(verify(Path(sys.argv[1])), sort_keys=True))
