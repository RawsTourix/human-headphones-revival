"""Local private disassembly. Never commit output (may include credentials)."""
import sys
from pathlib import Path
from zipfile import ZipFile
from loguru import logger
from androguard.core.dex import DEX

logger.remove()


def dump(path, out):
    out.mkdir(parents=True, exist_ok=True)
    with ZipFile(path) as apk:
        for name in apk.namelist():
            if not name.endswith('.dex'):
                continue
            dex = DEX(apk.read(name))
            for c in dex.get_classes():
                key = c.get_name()[1:-1].replace('/', '.')
                if not key.startswith(('com.human', 'com.airoha')):
                    continue
                with (out / (key + '.txt')).open('w', encoding='utf8') as f:
                    print(name, key, c.get_superclassname(), file=f)
                    for field in c.get_fields():
                        v = field.get_init_value()
                        print('F', field.get_name(), field.get_descriptor(),
                              repr(v.get_value()) if v else '', file=f)
                    for m in c.get_methods():
                        print('M', m.get_name(), m.get_descriptor(), hex(m.get_code_off()), file=f)
                        for off, ins in m.get_instructions_idx():
                            print(f'{off:04x}', ins.get_name(), ins.get_output(), file=f)


if __name__ == '__main__':
    dump(sys.argv[1], Path(sys.argv[2]))
