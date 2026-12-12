"""Offline checks of S29 flash size classification and address arithmetic.
No hardware transport. DEX listings and bootcode must remain private.
"""
import argparse
import hashlib
import json
from pathlib import Path
import re

from source251 import linear
from slice251 import Slice
from check251 import verify

SIZES = (4, 8, 16, 32, 64, 128)
CLASSES = ("FM25Q08A", "MD25D80", "MX25L8035E", "MX25R1635F",
           "MX25R3235F", "MX25U8033E", "GD25Q32C", "GD25Q64C", "GD25Q128C")
SHA = "9f069ec8afdbe122b8e13704afc0f44e69abccdd71ab3c4be1446e8c00aec736"


def address_cases(rows):
    results = []
    for k in range(256):
        a = Slice(rows, {0xf073:k})
        stop = a.run(0x1259, stops={0x129a})
        if k in SIZES[:4]:
            if stop is not None or a.load(0xf037, 4) != 0x800000+k*131072-4096:
                raise ValueError(("mapped", k))
        elif (stop, a.get("R11"), 0xf037 in a.mem) != (0x129a, 16, False):
            raise ValueError(("mapped reject", k))
        z = Slice(rows, {})
        z.put("R11", k)
        stop = z.run(0x1562, stops={0x15bc, 0x15c0})
        if k in SIZES:
            if stop != 0x15c0 or z.load(0xf037, 4) != k*131072-4096:
                raise ValueError(("offset", k))
            results.append({"mbit":k, "bytes":k*131072,
                            "mapped_tail":hex(a.load(0xf037,4)) if k in SIZES[:4] else None,
                            "offset_tail":hex(z.load(0xf037,4))})
        elif (stop, z.get("R11"), 0xf037 in z.mem) != (0x15bc, 16, False):
            raise ValueError(("offset reject", k))
    return results


def read_apk_ids(directory, keys):
    result = {}
    for name in CLASSES:
        files = list(directory.glob("*."+name+".txt"))
        if len(files) != 1:
            raise ValueError(("missing or ambiguous DEX listing", name))
        text = files[0].read_text(encoding="utf8")
        vals = []
        for method in ("MafID", "MemoryType", "MemoryDesity"):
            m = re.search(r"M "+method+r" \(\)B 0x[0-9a-f]+\n0000 const/16 v0, (-?\d+)", text)
            if not m:
                raise ValueError(("unrecognized listing", name, method))
            vals.append(int(m[1]) & 255)
        m = re.search(r'const-string v0, "(\d+)M"', text)
        if not m:
            raise ValueError(("unknown size", name))
        key = hex(int.from_bytes(bytes(vals), "big"))
        size = int(m[1])
        if keys.get(key) != size or key in result:
            raise ValueError(("classifier mismatch", name, key))
        result[key] = {"class":name, "mbit":size}
    return result


def run(boot, directory):
    digest = hashlib.sha256(boot).hexdigest()
    if digest != SHA:
        raise ValueError("not the S29 bootcode")
    rows = linear(boot, 64, 0x1aa4)
    keys = verify(rows, boot)["classifier"]
    return {"input_sha256":digest, "classifier":keys,
            "apk_exact_matches":read_apk_ids(directory, keys),
            "address_cases":512, "address_results":address_cases(rows),
            "limits":"Post-ID slices only; no external calls, hardware or epilogue execution."}


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("boot", type=Path)
    p.add_argument("listing_dir", type=Path)
    a = p.parse_args()
    print(json.dumps(run(a.boot.read_bytes(), a.listing_dir), indent=2))
