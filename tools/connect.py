"""Human Connect HC1.3. Strictly offline, JSONL from Observer or Lab."""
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
    roles = set()
    for item in data.get("manufacturer", []):
        b = bytes.fromhex(item["hex"])
        if item["company"] == 0xE105 and len(b) == 5:
            role = human.advertisement(b"\x08\xff\x05\xe1" + b)["candidate"]
            if role:
                roles.add(role)
    for section in data.get("sections", []):
        if section["type"] == 255:
            b = bytes.fromhex(section["hex"])
            if len(b) == 7:
                role = human.advertisement(b"\x08\xff" + b)["candidate"]
                if role:
                    roles.add(role)
    if len(roles) > 1:
        raise ValueError("conflicting roles")
    return next(iter(roles), None)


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


if __name__ == "__main__":
    for path in sys.argv[1:]:
        try:
            with Path(path).open(encoding="utf-8-sig") as stream:
                print(json.dumps(replay([json.loads(line) for line in stream])))
        except (KeyError, TypeError, ValueError, OSError, AttributeError, IndexError) as exc:
            sys.exit("Invalid trace: " + type(exc).__name__)
