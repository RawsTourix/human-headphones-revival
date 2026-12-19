import unittest
from tools.connect import candidate, event, replay, require


def trace(*packets, reason="timeout"):
    items = [("start", {}), ("status", {"state": "Started"})]
    items.extend(("advertisement", p) for p in packets)
    items.append(("stop", dict(reason=reason, reports=len(packets))))
    return [dict(session="bench", kind=k, order=i, t_ns=i, data=d)
            for i, (k, d) in enumerate(items)]


class Connect(unittest.TestCase):
    def test_projection(self):
        for byte, role in [("52", "Creator"), ("4c", "Joiner"), ("00", None)]:
            h = byte+"11223344"
            self.assertEqual(candidate(dict(manufacturer=[dict(company=0xe105, hex=h)])), role)
            self.assertEqual(candidate(dict(sections=[dict(type=255, hex="05e1"+h)])), role)
        for h in ["e1055211223344", "05e152", "05e1521122334455"]:
            self.assertIsNone(candidate(dict(sections=[dict(type=255, hex=h)])))

    def test_events(self):
        for h, field, value in [("3025087f", "blend", 127), ("302902", "clasped", True),
                                ("302f02", "nfmi", None), ("300701", "on_head", 1),
                                ("300200", "charger", False), ("3001ff", "classic_seconds", 255),
                                ("301f01012c", "app_seconds", 44), ("301f00", "active", False),
                                ("301f018001", "app_seconds", 65281), ("302f00aa", "tail", "aa")]:
            self.assertEqual(event(bytes.fromhex(h))[field], value)
        for h in ["30", "3001", "301f0101", "302508"]:
            with self.assertRaises(ValueError):
                event(bytes.fromhex(h))

    def test_stop(self):
        for reason in ["cancel", "timeout", "stopped:RadioNotAvailable", "ambiguous"]:
            self.assertEqual(replay(trace(reason=reason))["reason"], reason)
        self.assertEqual(replay(trace()[:-1])["reason"], "incomplete")
        rows = trace()
        rows[-1]["data"]["reports"] = 1
        self.assertFalse(replay(rows)["count_matches"])

    def test_identity(self):
        a = dict(address="a")
        self.assertEqual(replay(trace(a, a))["reports"][1]["delta_ns"], 1)
        with self.assertRaises(ValueError):
            replay(trace(a, dict(address="b")))
        with self.assertRaises(ValueError):
            candidate(dict(manufacturer=[dict(company=0xe105, hex=h+"00000000")
                                         for h in ["52", "4c"]]))

    def test_lab(self):
        row = dict(session="mock", t_ns=0, order=0, kind="event",
                   side="?", role="?", hex="302f01")
        self.assertEqual(replay([row])[0][-1]["nfmi"], 1)
        self.assertTrue(replay([dict(row, kind="response", hex="0116010000")])[0][-1]["pending"])
        with self.assertRaises(ValueError):
            replay([row, row])

    def test_deny(self):
        for operation in [None, "connect", "GATT", "0116", "subscribe", "write"]:
            with self.assertRaises(PermissionError):
                require(operation)
