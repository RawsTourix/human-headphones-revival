"""Classify saved Airoha Notify values. An envelope never authorizes a command."""

import argparse
import json
from pathlib import Path

from tools import connect, human


def classify(raw):
    """Keep the full notification and separate format recognition from meaning."""
    result = {"raw_hex": raw.hex(), "length": len(raw)}
    if len(raw) < 2:
        return dict(result, kind="malformed", reason="short_prefix")
    result["wire_id"] = raw[:2].hex().upper()
    if raw.startswith(b"\x04\xff"):
        if len(raw) < 3 or raw[2] != len(raw) - 3:
            return dict(result, kind="malformed", candidate="hci_like_vendor",
                        reason="parameter_length_mismatch")
        return dict(result, kind="hci_like_vendor", parameter_length=raw[2],
                    parameters_hex=raw[3:].hex(), meaning="unverified")
    if raw[0] == 0x30:
        try:
            fields = connect.event(raw)
        except ValueError as exc:
            return dict(result, kind="malformed", candidate="human_event", reason=str(exc))
        return dict(result, kind="human_event", fields=fields, meaning="apk_projection")
    if raw[0] in (0x01, 0x70, 0x81):
        if len(raw) < human.HEADER.size:
            return dict(result, kind="malformed", candidate="human_response", reason="short_header")
        if raw[2]:
            return dict(result, kind="human_response", flags=raw[2],
                        packet_id=int.from_bytes(raw[3:5], "big"), payload_hex=raw[5:].hex(),
                        meaning="flags_uninterpreted", ack_candidate=raw[0] == 0x81)
        try:
            fields = human.decode(raw, "response")
        except ValueError as exc:
            return dict(result, kind="malformed", candidate="human_response", reason=str(exc))
        return dict(result, kind="human_response", fields=fields,
                    meaning="ack_candidate_only" if raw[0] == 0x81 else "apk_projection")
    # The characteristic gave one complete value. The inner format is unknown.
    return dict(result, kind="unknown", meaning="opaque_notification")


def replay(rows):
    """Yield classifications without reordering host deliveries or dropping bytes."""
    for row in rows:
        if row.get("kind") != "notification":
            continue
        data = row["data"]
        try:
            raw = bytes.fromhex(data["hex"])
        except (TypeError, ValueError):
            info = {"kind": "malformed", "reason": "invalid_trace_hex", "stored_hex": data["hex"]}
        else:
            info = classify(raw)
        yield {"order": row["order"], "utc": row["utc"], "elapsed_ms": row["elapsed_ms"],
               "source_timestamp": data.get("timestamp"), "characteristic": data.get("uuid"),
               "handle": data.get("handle"), **info}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("trace", type=Path)
    args = parser.parse_args()
    with args.trace.open(encoding="utf-8-sig") as stream:
        for event in replay(json.loads(line) for line in stream):
            print(json.dumps(event))
