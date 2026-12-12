"""Offline structural audit of a private isa_probe disp16 listing.
No instruction execution, transport or device access. See S34 pp. 23, 68, 145-150.
"""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import random
import re

BASE, START, END = 0x800000, 0x40, 0x1aa4


def normalize(h):
    """Documented operand fields; retain raw displacement, no address semantics."""
    op, reg, dr = h[0], h[1] >> 4, 4 * (h[1] & 15)
    if op in (0x29, 0x39, 0x69, 0x79):
        if len(h) != 4 or dr not in (*range(0, 32, 4), 56, 60):
            raise ValueError("invalid displacement encoding")
        r = f"WR{2*reg}" if op in (0x69, 0x79) else f"R{reg}"
        mem = f"@DR{dr}+0x{int.from_bytes(h[2:], 'big'):04x}"
        operands = (r, mem) if op in (0x29, 0x69) else (mem, r)
        return "MOV " + ",".join(operands), "disp16"
    if h[:2] in (b"\x7a\xfb", b"\x7e\xfb"):
        if len(h) != 3 or h[2] & 15:
            raise ValueError("invalid SPX encoding")
        r = f"R{h[2] >> 4}"
        return "MOV " + (f"@SPX,{r}" if op == 0x7a else f"{r},@SPX"), "spx"
    raise ValueError("unsupported override")


def audit(b, listing):
    rows, counts = {}, Counter()
    pc = START
    for line in listing.splitlines():
        a, h, t = line.split(maxsplit=2)
        a, h = int(a, 16), bytes.fromhex(h)
        if a != pc or not h or b[a:a+len(h)] != h:
            raise ValueError("noncontiguous or mismatching listing")
        if "hypothesis" in t:
            t, k = normalize(h)
            counts[k] += 1
        rows[a] = (h, t)
        pc += len(h)
    if pc != END or len(b) != 8192:
        raise ValueError("unexpected input extent")
    ptr = lambda i: int.from_bytes(b[i:i+4], "big") - BASE
    roots = {ptr(i) for i in (0, 4)} | {
        ptr(i) for i in range(0x1ebf, 0x1fbf, 4) if START <= ptr(i) < END}
    edges, indirect, bad = [], [], []
    leaders = set(roots)
    for a, (h, t) in rows.items():
        m, n = t.split()[0], a+len(h)
        call = m in ("ECALL", "LCALL", "ACALL")
        jump = m.startswith("J") or m in ("EJMP", "LJMP", "SJMP", "DJNZ", "CJNE", "AJMP")
        ret = m in ("ERET", "RET", "RETI")
        terminal = ret or m in ("EJMP", "LJMP", "SJMP", "AJMP", "JMP")
        if call or jump:
            k = re.search(r"0x([0-9a-f]+)$", t)
            if k:
                v = int(k[1], 16)-BASE
                if v in rows:
                    edges.append((a, v, "call" if call else "jump"))
                    leaders.add(v)
                else:
                    bad.append((a, k[1], m))
            else:
                indirect.append((a, m, t))
        if (call or jump or ret) and n in rows:
            leaders.add(n)
        if not terminal and n in rows:
            edges.append((a, n, "next"))
    adj = {a: [] for a in rows}
    for a, v, _ in edges:
        adj[a].append(v)
    seen, todo = set(), list(roots)
    while todo:
        a = todo.pop()
        if a in seen or a not in rows:
            continue
        seen.add(a)
        todo.extend(adj[a])
    return {
        "instruction_count": len(rows), "normalized": dict(counts),
        "roots": [hex(a) for a in sorted(roots)],
        "direct_call_targets": len({v for a,v,k in edges if k=="call"}),
        "basic_block_leaders": len(leaders),
        "static_reachable_rows": len(seen),
        "static_reachable_bytes": sum(len(rows[a][0]) for a in seen),
        "internal_edges": dict(Counter(k for a,v,k in edges)),
        "unresolved_targets": bad, "indirect_count": len(indirect),
    }


def reverse(v, n):
    return int(f"{v:0{n}b}"[::-1], 2)


def crc8(data, seed):
    for x in data:
        seed ^= x
        for _ in range(8):
            seed = ((seed << 1) & 255) ^ (0x31 if seed & 128 else 0)
    return reverse(seed, 8)


def crc16(data, seed):
    v = reverse(seed, 16)
    for x in data:
        v ^= x
        for _ in range(8):
            v = (v >> 1) ^ (0x8408 if v & 1 else 0)
    return reverse(v, 16)


def verify_crc(b):
    def table8(d, s):
        for x in d:
            s = b[0x1aa4 + (s ^ x)]
        return reverse(s, 8)

    def table16(d, s):
        v = reverse(s, 16)
        for x in d:
            i = (v ^ x) & 255
            v = (v >> 8) ^ int.from_bytes(b[0x1bb4+2*i:0x1bb6+2*i], "big")
        return reverse(v, 16)

    rng = random.Random(1528)
    for _ in range(1024):
        d, s = rng.randbytes(rng.randrange(129)), rng.randrange(65536)
        if crc16(d, s) != table16(d, s) or crc8(d, s & 255) != table8(d, s & 255):
            raise ValueError("CRC models disagree")
    if crc16(b[:64], 65535) != 0:
        raise ValueError("header residue")
    return {"crc_model_cases_per_algorithm": 1024, "header_crc_result": "0x0"}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("boot", type=Path)
    p.add_argument("listing", type=Path)
    args = p.parse_args()
    b, listing = args.boot.read_bytes(), args.listing.read_bytes()
    out = audit(b, listing.decode("utf8"))
    out.update(verify_crc(b), boot_sha256=hashlib.sha256(b).hexdigest(),
               listing_sha256=hashlib.sha256(listing).hexdigest())
    print(json.dumps(out, indent=2))


if __name__ == "__main__":
    main()
