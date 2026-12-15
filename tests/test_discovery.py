import unittest
from tools.connect import replay, candidate


def trace():
    def sample(label, h, response):
        return ("sample", dict(label=label, response=response, address_type="Random",
            manufacturer=[dict(company=0xe105, hex=h+"00000000")], nameLength=0,
            rssi=-50, shape=["M5"], uuidCount=0))
    seq = [("start", {"version":"HC1.4"}), ("status", {"state":"Started"}),
           sample(1, "52", False), sample(1, "52", False), sample(2, "4c", True),
           ("stop", dict(reason="timeout", reports=3, callbacks=3, labels=2, responses=1))]
    return [dict(session="demo", order=i, kind=k, t_ns=i, data=d) for i,(k,d) in enumerate(seq)]


class Discovery(unittest.TestCase):
    def test_repeat_and_two_roles(self):
        d = replay(trace())
        self.assertTrue(d["count_matches"])
        self.assertEqual(d["labels"][1]["n"], 2)
        self.assertEqual(d["labels"][2]["roles"], ["Joiner"])
        self.assertEqual(d["labels"][1]["roles"], ["Creator"])

    def test_truncated_and_clock(self):
        rows = trace()
        self.assertFalse(replay(rows[:-1])["count_matches"])
        rows[-1]["t_ns"] = 1
        with self.assertRaises(ValueError):
            replay(rows)

    def test_unknown_and_counter(self):
        rows = trace()
        rows[4]["data"].pop("manufacturer")
        rows[-1]["data"]["responses"] = 0
        d = replay(rows)
        self.assertEqual(d["labels"][2]["flags"], [])
        self.assertFalse(d["count_matches"])

    def test_observed_company(self):
        for prefix, role in [("52", "Creator"), ("4c", "Joiner"), ("01", None)]:
            h = prefix+"01020304"
            m = dict(company=0x05e1, hex=h)
            s = dict(type=255, hex="e105"+h)
            self.assertIsNone(candidate(dict(manufacturer=[m])))
            self.assertEqual(candidate(dict(service=True, sections=[s])), role)
            self.assertEqual(candidate(dict(service=True, manufacturer=[m], sections=[s])), role)
            s["hex"] = "e105"+prefix+"01020305"
            with self.assertRaises(ValueError):
                candidate(dict(service=True, manufacturer=[m], sections=[s]))

    def test_java_sign_byte(self):
        from tools.human import advertisement
        def signed_hex(h):
            n = int(h, 16)
            return n.to_bytes((n.bit_length()+8)//8, "big", signed=True)
        self.assertEqual(signed_hex("05E1").hex(), "05e1")
        self.assertEqual(signed_hex("E105").hex(), "00e105")
        field = signed_hex("08FF") + signed_hex("E105")[1:] + bytes.fromhex("5201020304")
        self.assertEqual(advertisement(field)["candidate"], "Creator")
