"""Private linear listings and independent structural landmarks. No emulation."""
from pathlib import Path
import json
import sys
import re
import pypcode
from bootmap import START, END, analyze


def scan(data, language, mode, short=False):
    ctx = pypcode.Context(language)
    if mode is not None:
        ctx.setVariableDefault('srcMode', mode)
    pc = START
    lines = {}
    while pc < END:
        if short and data[pc] in (0x29, 0x39, 0x69, 0x79):
            size, text = 4, 'MOV? DR+disp16 (length hypothesis only)'
        elif short and data[pc:pc+2] in (b'\x7a\xfb', b'\x7e\xfb'):
            size, text = 3, 'MOV? SPX indirect (length hypothesis only)'
        else:
            try:
                op = ctx.disassemble(data[pc:pc+8], pc if mode is None else 0x800000+pc,
                                     max_instructions=1).instructions[0]
                size, text = op.length, op.mnem+' '+op.body
            except (pypcode.BadDataError, IndexError):
                size, text = 1, 'UNKNOWN'
        if not 1 <= size <= 8:
            raise ValueError(pc)
        lines[pc] = (size, text)
        pc += size
    return lines


def project(data, out):
    idx = analyze(data)
    out.mkdir(parents=True, exist_ok=False)
    calls = {int(k, 16) for k in idx['call_sites']}
    targets = {int(v, 16)-0x800000 for v in idx['call_sites'].values()}
    scores = {}
    for label, lang, mode, short in [('51', '8051:BE:16:default', None, False),
                                     ('binary', '80251:BE:24:default', 0, False),
                                     ('source', '80251:BE:24:default', 1, False),
                                     ('disp16', '80251:BE:24:default', 1, True)]:
        lines = scan(data, lang, mode, short)
        branches = {}
        for addr, (_, text) in lines.items():
            if text.startswith(('J', 'SJMP ', 'EJMP ', 'DJNZ ', 'CJNE ', 'ECALL ')):
                m = re.search(r'0x80([0-9a-f]{4})$', text)
                if m:
                    branches[addr] = int(m[1], 16)
        scores[label] = dict(direct=len(branches),
                             misaligned=[hex(a) for a, v in branches.items() if v not in lines],
                             instructions=len(lines), calls=len(calls & lines.keys()),
                             targets=len(targets & lines.keys()),
                             unknown=sum(t == 'UNKNOWN' for _, t in lines.values()),
                             ecall=sum(t.startswith('ECALL ') for _, t in lines.values()),
                             eret=sum(t.startswith('ERET ') for _, t in lines.values()),
                             overrides=sum('hypothesis' in t for _, t in lines.values()))
        with (out/(label+'.lst')).open('x', encoding='utf8') as f:
            for i, (size, text) in lines.items():
                print(f'{i:04x} {data[i:i+size].hex():16} {text}', file=f)
    idx.update(scores=scores, pypcode=pypcode.__version__)
    (out/'project.json').write_text(json.dumps(idx, indent=2), encoding='utf8')
    return scores


if __name__ == '__main__':
    print(json.dumps(project(Path(sys.argv[1]).read_bytes(), Path(sys.argv[2]))))
