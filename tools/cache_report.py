"""Inventory a local, already exported app directory. Never print URL values."""
import hashlib
import json
from pathlib import Path
import sys
import xml.etree.ElementTree as ET
if __package__:
    from .human import bins, boot
else:
    from human import bins, boot


def report(root):
    result = {}
    prefs = root / 'shared_prefs' / 'Human Shared Prefs.xml'
    if prefs.is_file():
        try:
            item = ET.parse(prefs).find("./string[@name='SHARED_PREFS_FIRMWARE_INFO']")
            if item is not None:
                info = json.loads(item.text or '{}')
                result['url_count'] = sum(bool(b.get('url')) for b in info.get('bins') or [])
        except (ET.ParseError, ValueError, AttributeError, TypeError):
            result['preferences'] = 'unrecognized'
    for name in ('airoha.bins', 'bsam.bins', 'lsam.bins', 'airoha.bootcode', 'device.bootcode'):
        path = root / 'files' / name
        if not path.is_file():
            continue
        data = path.read_bytes()
        entry = result[name] = dict(length=len(data), sha256=hashlib.sha256(data).hexdigest())
        if name.endswith('.bootcode'):
            entry.update(boot(data))
        if name == 'airoha.bins':
            try:
                entry.update(bins(data))
            except ValueError:
                entry['layout'] = 'unrecognized'
    return result


if __name__ == '__main__':
    print(json.dumps(report(Path(sys.argv[1])), indent=2))
