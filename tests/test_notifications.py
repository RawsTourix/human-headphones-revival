import unittest

from tools.notifications import classify, replay
from tools.event_state import SessionState


def packet(text):
    return classify(bytes.fromhex(text))


class Notifications(unittest.TestCase):
    def test_hci_shaped_uses_length_and_full_prefix(self):
        item = packet("04ff03010203")
        self.assertEqual(item["kind"], "hci_like_vendor")
        self.assertEqual(item["parameters_hex"], "010203")
        self.assertEqual(item["meaning"], "unverified")
        self.assertEqual(packet("04ff0001")["reason"], "parameter_length_mismatch")
        self.assertEqual(packet("04ff03aa")["kind"], "malformed")
        self.assertEqual(packet("04fe03aabbcc")["kind"], "unknown")

    def test_human_response_and_ack_candidate(self):
        self.assertEqual(packet("0116000000010203040506")["fields"]["version"]["nxp"], 6)
        self.assertEqual(packet("8116000000010203040506")["meaning"], "ack_candidate_only")
        self.assertEqual(packet("0116000000")["kind"], "malformed")
        self.assertEqual(packet("0116010000aa")["meaning"], "flags_uninterpreted")

    def test_known_event_shapes(self):
        self.assertEqual(packet("302503")["fields"]["mode"], 3)
        self.assertEqual(packet("3025087f")["fields"]["blend"], 127)
        self.assertEqual(packet("302900")["fields"]["clasped"], False)
        self.assertEqual(packet("302f01")["fields"]["nfmi"], 1)
        self.assertIsNone(packet("300702")["fields"]["on_head"])
        self.assertEqual(packet("30012c")["fields"]["classic_seconds"], 44)
        self.assertEqual(packet("301f01012c")["fields"]["hypothesis_be"], 300)
        self.assertEqual(packet("302c0102")["fields"]["battery"], [1, 2])

    def test_truncated_events_and_unknown_event(self):
        for short in ("", "04", "04ff", "3029", "302508", "301f0101", "302c01"):
            with self.subTest(short=short):
                self.assertEqual(packet(short)["kind"], "malformed")
        self.assertEqual(packet("30ee")["kind"], "human_event")

    def test_replay_preserves_opaque_values_and_order(self):
        data = ["04ff03000001", "abcd012345", "oops", "302503"]
        rows = [{"order": i, "kind": "notification", "elapsed_ms": i,
                 "utc": "test", "data": {"hex": value}} for i, value in enumerate(data)]
        decoded = list(replay(rows))
        self.assertEqual([d["kind"] for d in decoded],
                         ["hci_like_vendor", "unknown", "malformed", "human_event"])
        self.assertEqual([d["order"] for d in decoded], list(range(4)))
        self.assertEqual(decoded[1]["raw_hex"], data[1])
        self.assertEqual(decoded[2]["stored_hex"], data[2])


class EventState(unittest.TestCase):
    def test_axes_do_not_infer_acoustics_or_ble_from_classic(self):
        state = SessionState()
        state.observe("classic_local", "disconnected", "local_cache", "t0")
        state.notification(dict(packet("302506"), order=4, utc="t1"))
        snap = state.snapshot()
        self.assertEqual(snap["axes"]["audio_mode"]["value"], 6)
        self.assertIsNone(snap["axes"]["ble"])
        self.assertIsNone(snap["axes"]["owner_audibility"])
        self.assertIsNone(snap["axes"]["nfmi_reported"])
        self.assertFalse(snap["ble_device_telemetry_stale"])

    def test_unknown_and_damaged_do_not_change_state(self):
        state = SessionState()
        initial = state.snapshot()
        for raw in ("04ff03010203", "30ee", "3025", "aabb"):
            state.notification(dict(packet(raw), order=2, utc="t"))
        self.assertEqual(state.snapshot(), initial)
        state.notification(dict(packet("302f01"), order=3, utc="u"))
        state.observe("ble", "lost", "winrt_link_state", "v")
        self.assertTrue(state.snapshot()["ble_device_telemetry_stale"])
        self.assertEqual(state.snapshot()["axes"]["nfmi_reported"]["value"], 1)
