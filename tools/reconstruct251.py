"""Export private S29 analysis into a new folder. No transport or writes to inputs."""
import argparse
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path
import re

from boot251_audit import verify_crc
from check251 import verify
from source251 import linear

BASE = 0x800000
S29 = '9f069ec8afdbe122b8e13704afc0f44e69abccdd71ab3c4be1446e8c00aec736'
UNCOND = {'EJMP','LJMP','SJMP'}
COND = {'JE','JNE','JZ','JNZ','JG','JLE','JC','JNC','JB','JNB','DJNZ','CJNE'}


def flow(rows, roots):
    edges, unknown, leaders = defaultdict(list), [], set(roots)
    for a, (length, m, args) in rows.items():
        n = a+length
        if m in UNCOND | COND | {'ECALL'}:
            if args[-1].startswith('@'):
                unknown.append(a)
            else:
                v = int(args[-1],0)-BASE
                if v not in rows:
                    raise ValueError(('target',a,v))
                edges[a].append(('call' if m == 'ECALL' else 'branch',v))
                leaders.add(v)
        if n in rows:
            if m in UNCOND | COND | {'ECALL','ERET'}:
                leaders.add(n)
            if m not in UNCOND | {'ERET'}:
                edges[a].append(('next',n))
    return edges, unknown, leaders


def walk(edges, roots, barriers=()):
    todo, seen = list(roots), set()
    while todo:
        a = todo.pop()
        if a in seen:
            continue
        seen.add(a)
        todo.extend(v for k,v in edges.get(a,[]) if v not in barriers)
    return seen


def spans(rows, addresses):
    ranges = []
    for a in sorted(addresses):
        if not ranges or ranges[-1][1] != a:
            ranges.append([a,a])
        ranges[-1][1] += rows[a].size
    return ranges


def normalized(s):
    s = re.sub(r'\b(A|ACC|AB|B|DR60|DR56)\b',
               lambda m: dict(A='R11',ACC='R11',AB='WR10',B='R10',DR60='SPX',DR56='DPX')[m[0]],s.strip())
    return re.sub(r'\+0x([0-9a-f]+)',lambda m: format(int(m[1],16) -
                  (65536 if int(m[1],16)>=32768 else 0),'+#x'),s)


def compare(rows, image, listing):
    prior, changes = {}, {}
    for line in listing.splitlines():
        off, raw, asm = line.split(maxsplit=2)
        a = int(off,16)
        if a in prior or image[a:a+rows[a].size].hex() != raw:
            raise ValueError(('listing',off))
        prior[a] = asm
        if normalized(asm) != rows[a].asm():
            changes[off] = [asm,rows[a].asm()]
    if rows.keys() != prior.keys():
        raise ValueError('different boundaries')
    return changes


def indirect(rows, sites, ptr):
    keys = list(rows)
    result = {}
    for site in sites:
        j = keys.index(site)
        pre, low, high = (rows[k] for k in keys[j-3:j])
        dst = int(rows[site].args[0][3:])
        parts = []
        for row, index in [(low,dst+2),(high,dst)]:
            match = re.fullmatch(r'@(DR\d+)(\+0x[0-9a-f]+)?',row.args[-1])
            if row.name != 'MOV' or row.args[0] != f'WR{index}' or not match:
                raise ValueError(('pair',site))
            parts.append((match[1],int(match[2] or '0',0)))
        base, slot = parts[1]
        if parts[0] != (base,slot+2):
            raise ValueError(('split pointer',site))
        origin = pre.args[-1] if pre.name == 'MOV' and pre.args[0] == base else None
        banks = []
        if origin == '0xf03b':
            banks = [0x1ebf]
        elif origin == '0xf06c' or site in (0xdbd,0xe29,0xdfd,0xe67):
            banks = [0x1ecf] if site in (0xdbd,0xe29) else [0x1ecf,0x1f1f,0x1f6f]
            if site in (0xdfd,0xe67):
                banks = banks[1:2]
        result[hex(site)] = dict(register=base, offset=slot, prior=origin,
            conditional_targets={hex(k):hex(ptr(k+slot)) for k in banks},
            window=[rows[k].asm() for k in keys[j-4:j+1]])
    return result


def export(image, listing, out):
    if hashlib.sha256(image).hexdigest() != S29:
        raise ValueError('S29 profile requires the reference image')
    rows = linear(image,64,0x1aa4)
    changes = compare(rows,image,listing)
    ptr = lambda i: int.from_bytes(image[i:i+4],'big')
    pointers = {a:ptr(a) for a in range(0x1ebf,0x1fbf,4)}
    roots = {ptr(0)-BASE,ptr(4)-BASE} | {v-BASE for v in pointers.values() if v-BASE in rows}
    edges, sites, leaders = flow(rows,roots)
    reached = walk(edges,roots)
    calls = {v for es in edges.values() for k,v in es if k=='call'}
    entries = roots | calls
    primary = entries.copy()
    # Additional hypotheses from gaps bounded by returns or terminal jumps.
    entries |= {0x1df,0x77f,0x8a5,0x8d4,0x903,0x97e,0x98f,0xaa3,0xb62,
                0xe75,0xfbc,0xfc3,0xd9f,0xc25}
    partitions = {}
    for source in sorted(entries):
        partitions[source] = walk({a:[(k,v) for k,v in es if k!='call']
                                   for a,es in edges.items()},[source],entries-{source})
    owned = Counter(a for group in partitions.values() for a in group)
    remaining = rows.keys()-owned.keys()
    refs = indirect(rows,sites,ptr)
    metrics = dict(rows=len(rows), roots=sorted(roots), reached=len(reached),
                   reached_bytes=sum(rows[a].size for a in reached), leaders=len(leaders),
                   primary=len(primary), direct_targets=len(calls), entries=len(entries), assigned=len(owned),
                   shared=sum(n>1 for n in owned.values()), unassigned=len(remaining),
                   indirect=len(sites), table_sites=sum(bool(x['conditional_targets']) for x in refs.values()),
                   changes=len(changes), **verify_crc(image))
    verification = verify(rows,image)
    out.mkdir()
    def save(name, data):
        (out/name).write_text(json.dumps(data,indent=2)+'\n',encoding='utf8')
    save('changes.json',changes)
    save('verification.json',verification)
    save('metrics.json',metrics)
    save('indirect.json',refs)
    save('pointers.json',{hex(k):hex(v) for k,v in pointers.items()})
    save('cfg.json',dict(edges=edges,leaders=sorted(leaders),indirect=sites,
                         unreached=spans(rows,rows.keys()-reached),unassigned=spans(rows,remaining)))
    (out/'source.lst').write_text(''.join(
        f'{a:04x} {image[a:a+r.size].hex():10} {r.asm()}\n' for a,r in rows.items()),encoding='utf8')
    boundaries = [(0,'header?'),(64,'candidate code'),(0x1aa4,'crc8'),(0x1ba4,'reverse4'),
                  (0x1bb4,'crc16'),(0x1db4,'reverse8'),(0x1eb4,'11 indexed bytes?'),
                  (0x1ebf,'pointer quartet?'),(0x1ecf,'table A?'),(0x1f1f,'table B?'),
                  (0x1f6f,'table C?'),(0x1fbf,'9 indexed bytes?'),(0x1fc8,'FF padding?'),(8192,'end')]
    save('map.json',[[a,b,label] for (a,label),(b,_) in zip(boundaries,boundaries[1:])])
    graph = ['digraph calls {']
    functions = {}
    for f, group in partitions.items():
        graph.append(f'f{f:04x};')
        links = []
        for a in sorted(group):
            for k,v in edges.get(a,[]):
                if k=='call' or (v in entries and v!=f):
                    tag = 'call' if k=='call' else 'tail_or_shared'
                    links.append([a,tag,v])
                    graph.append(f'f{f:04x} -> f{v:04x} [label="{tag} {a:04x}"];')
            if a in sites:
                links.append([a,'indirect',None])
                graph.append(f'f{f:04x} -> unknown{a:04x};')
        functions[f'{f:04x}'] = dict(status='HYPOTHESIS', primary=f in primary, ranges=spans(rows,group),
            links=links, saved=[rows[a].asm() for a in sorted(group) if rows[a].name in ('PUSH','POP')],
            dynamic_rows=len(group.intersection(verification['executed'])),
            signature='UNVERIFIED', effects='see listing and outgoing edges')
    save('functions.json',functions)
    (out/'calls.dot').write_text('\n'.join(graph+['}']),encoding='utf8')
    return metrics


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    for name in ('image','listing','out'):
        p.add_argument(name,type=Path)
    args = p.parse_args()
    print(export(args.image.read_bytes(),args.listing.read_text(encoding='utf8'),args.out))
