"""Human Connect HC1.4.1. Strictly offline, JSONL from Observer or Lab."""
import json
import sys
from pathlib import Path
from tools import human, lab_trace


def require(operation):
    if operation not in ("replay", "decode"):
        raise PermissionError("no active operations")


def event(raw):
    info = human.decode(raw, "event")
    code, p = info["wire_id"], raw[2:]
    fields = {"3025": "mode", "3029": "clasped", "302F": "nfmi",
              "3007": "on_head", "3002": "charger", "3001": "classic_seconds",
              "301F": "active"}
    if code not in fields:
        return info
    if not p:
        raise ValueError("missing event payload")
    value = p[0]
    used = 1
    if code in ("3029", "3002", "301F"):
        value = bool(value)
    if code in ("302F", "3007") and value > 1:
        value = None
    if code == "3025" and value == 8:
        if len(p) < 2:
            raise ValueError("missing Blend")
        info["blend"] = p[1]
        used = 2
    if code == "301F":
        info["app_seconds"] = 0
        if value:
            if len(p) < 3:
                raise ValueError("short sleep timer")
            info["app_seconds"] = (65280 if p[1] >= 128 else 0) | p[2]
            info["hypothesis_be"] = int.from_bytes(p[1:3], "big")
            used = 3
    info[fields[code]] = value
    info["tail"] = p[used:].hex()
    return info


def candidate(data):
    # Rebuild only one AD field for the legacy parser, never an air packet.
    fields = set()
    for item in data.get("manufacturer", []):
        company = item["company"]
        if company in (0x05E1, 0xE105):
            fields.add(company.to_bytes(2, "little") + bytes.fromhex(item["hex"]))
    for section in data.get("sections", []):
        if section["type"] == 255:
            b = bytes.fromhex(section["hex"])
            if b[:2] in (b"\x05\xe1", b"\xe1\x05"):
                fields.add(b)
    if len(fields) > 1:
        raise ValueError("inconsistent projections")
    if fields:
        field = fields.pop()
        if field.startswith(b"\xe1\x05") and not data.get("service"):
            return None
        if len(field) == 7:
            return human.advertisement(b"\x08\xff" + field)["candidate"]
    return None


def replay(rows):
    require("replay")
    if not rows:
        raise ValueError("empty trace")
    if rows[0]["kind"] != "start":
        result = []
        for session, stamp, order, side, role, kind, body, info in lab_trace.replay(rows):
            if kind == "event":
                info = event(bytes.fromhex(body))
            elif info["flags"]:
                info = dict(wire_id=info["wire_id"], flags=info["flags"],
                            seq=info["seq"], pending=True, payload=body[10:])
            result.append([session, stamp, order, side, role, kind, info])
        return result
    if rows[0].get("data", {}).get("version") in ("HC1.4", "HC1.4.1"):
        return discovery(rows)
    reports = []
    previous = -1
    roles, addresses = set(), set()
    status = None
    for i, row in enumerate(rows):
        t = row["t_ns"]
        if (row["session"] != rows[0]["session"] or not row["session"]
                or row["order"] != i or type(t) is not int or t < max(previous, 0)):
            raise ValueError("bad session, order or clock")
        previous = t
        data, kind = row["data"], row["kind"]
        if kind == "advertisement":
            addresses.add(data["address"])
            role = candidate(data)
            if role:
                roles.add(role)
            if len(addresses) > 1 or len(roles) > 1:
                raise ValueError("ambiguous")
            reports.append(dict(t_ns=t, rssi=data.get("rssi"), candidate=role,
                                delta_ns=t-reports[-1]["t_ns"] if reports else None))
        elif kind == "status":
            status = data["state"]
        elif not ((i == 0 and kind == "start") or (i == len(rows)-1 and kind == "stop")):
            raise ValueError("unexpected row")
    stop = rows[-1]["kind"] == "stop"
    return dict(session=rows[0]["session"], status=status, reports=reports,
                reason=data["reason"] if stop else "incomplete",
                count_matches=stop and data.get("reports") == len(reports),
                identity="candidate" if reports else "unknown")


def discovery(rows):
    """Retain repeats. A session label never becomes a connection target."""
    session = rows[0]["session"]
    labels = {}
    previous = -1
    counts = dict(reports=0, responses=0)
    status = stop = None
    for i, row in enumerate(rows):
        stamp, kind, d = row["t_ns"], row["kind"], row["data"]
        if (not session or row["session"] != session or row["order"] != i
                or type(stamp) is not int or stamp < max(previous, 0) or stop is not None):
            raise ValueError("invalid discovery timeline")
        previous = stamp
        if kind == "start" and i == 0:
            continue
        if kind == "status" and status is None:
            status = d["state"]
            continue
        if kind == "stop":
            stop = d
            continue
        if kind != "sample" or type(d["response"]) is not bool:
            raise ValueError("invalid sample")
        counts["reports"] += 1
        counts["responses"] += int(d["response"])
        a = labels.setdefault(d["label"], dict(first=stamp, last=stamp, n=0, responses=0,
            flags=[], roles=[], shapes=[], peak=None, response_rssi=[], gaps_ns=[], address_type=d["address_type"]))
        if a["address_type"] != d["address_type"]:
            raise ValueError("label collision")
        if a["n"]:
            a["gaps_ns"].append(stamp-a["last"])
        if d["response"]:
            a["response_rssi"].append(d["rssi"])
        a["n"] += 1
        a["last"] = stamp
        a["responses"] += int(d["response"])
        if d["rssi"] != -127:
            a["peak"] = max(a["peak"] if a["peak"] is not None else -128, d["rssi"])
        for flag in ("known", "named", "service", "vendor", "manufacturer", "sections"):
            if d.get(flag) and flag not in a["flags"]:
                a["flags"].append(flag)
        try:
            role = candidate(d)
        except ValueError:
            role = "conflict"
        if role and role not in a["roles"]:
            a["roles"].append(role)
        shape = [d["response"], d["nameLength"], d["uuidCount"], d["shape"]]
        if shape not in a["shapes"]:
            a["shapes"].append(shape)
    counts.update(labels=len(labels), callbacks=counts["reports"])
    return dict(session=session, status=status, labels=labels, counts=counts,
                reason=stop["reason"] if stop else "incomplete",
                count_matches=bool(stop) and all(stop.get(k) == n for k, n in counts.items()))


if __name__ == "__main__":
    for path in sys.argv[1:]:
        try:
            with Path(path).open(encoding="utf-8-sig") as stream:
                print(json.dumps(replay([json.loads(line) for line in stream])))
        except (KeyError, TypeError, ValueError, OSError, AttributeError, IndexError) as exc:
            sys.exit("Invalid trace: " + type(exc).__name__)
