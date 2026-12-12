"""Print DEX declaration crosswalk (not a list of working device features)."""
from collections import defaultdict
from pathlib import Path
import re
import sys


def enum_values(lines):
    # Straight-line Kotlin enum initializer in 653605, last argument = wire ID.
    regs = {}
    for line in lines:
        if line.startswith('M <init>'):
            break
        m = re.match(r'\w+ const(?:/\d+|-string)? (v\d+), (.*)', line)
        if m:
            regs[m[1]] = m[2].strip('"')
        if 'invoke-direct ' in line and '-><init>(Ljava/lang/String; I I)V' in line:
            _, name, _, value, _ = line.split('invoke-direct ')[1].split(', ')
            yield regs[name], int(regs[value])


def catalog(paths):
    table = defaultdict(lambda: [''] * len(paths))
    for i, root in enumerate(paths):
        for section in ('CommonDefines', 'Constants$DeviceCommands',
                        'Constants$DeviceEvents', 'Constants$BLECommandType'):
            p = Path(root) / ('com.humaninc.airohalibrary.' + section + '.txt')
            if section.endswith('BLECommandType'):
                if not p.exists():
                    continue
                pairs = list(enum_values(p.read_text().splitlines()))
                if len(pairs) != 69:
                    raise ValueError('unexpected enum size')
            else:
                pairs = re.findall(r'^F (\w+) I (-?\d+)$', p.read_text(), re.M)
            for name, val in pairs:
                table[section, name][i] = f'{int(val):04X}'
    return table


if __name__ == '__main__':
    if len(sys.argv) != 4:
        sys.exit('expected private listing directories in ascending versionCode order')
    print('class,name,407108,653605,1362323')
    for (section, name), cols in sorted(catalog(sys.argv[1:]).items()):
        print(','.join([section, name, *cols]))
