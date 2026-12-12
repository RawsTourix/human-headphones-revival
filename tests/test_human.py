import unittest
from tools.human import bins, boot, decode, firmware


class Offline(unittest.TestCase):
    def test_request(self):
        self.assertEqual(decode(bytes.fromhex('0100000000'), 'request')['payload'], '')

    def test_event(self):
        self.assertEqual(decode(bytes.fromhex('302c6451'), 'event')['battery'], [100, 81])

    def test_long(self):
        frame = bytes.fromhex('0100000000 0000000064 0000000032')
        self.assertEqual(decode(frame, 'response')['battery'], [100, 50])

    def test_version(self):
        a = firmware(bytes.fromhex('018203040506'))
        self.assertEqual(a, firmware(bytes.fromhex('01820003000400050006')))
        self.assertEqual((a['software'], a['nxp']), (2, 6))

    def test_mask(self):
        d = decode(bytes.fromhex('8116000000010203040506'), 'response')
        self.assertTrue(d['ack_bit'])
        self.assertEqual(d['version']['bsam'], 4)

    def test_fragment(self):
        d = decode(bytes.fromhex('0116010001ff'), 'response')
        self.assertNotIn('version', d)

    def test_mode(self):
        self.assertEqual(decode(bytes.fromhex('01010000000829'), 'response')['blend'], 41)

    def test_xsam(self):
        for prefix in ('f09b05', 'b09b0d'):
            d = decode(bytes.fromhex(prefix+'0002 ff0180 0180'), 'xsam')
            self.assertEqual(d['final'], prefix.endswith('0d'))
            self.assertEqual(d['seq'], 2)

    def test_invalid(self):
        for kind, data in [('request','00'), ('event','302c01'), ('response','011600000001'),
                           ('response','010100000008'), ('xsam','f09b050000ff0000'),
                           ('xsam','0100050000010001')]:
            with self.subTest(data=data), self.assertRaises(ValueError):
                decode(bytes.fromhex(data), kind)

    def test_image(self):
        data = b'AIROHA\0' + bytes.fromhex('010234127856') + bytes(244) + b'\0' + b'\xff'*256
        self.assertEqual(bins(data)['version'], (1, 2, 4660, 22136))
        self.assertEqual(bins(data)['blank'], 1)
        for bad in (data[:-1], data[:257], bytes(514)):
            with self.assertRaises(ValueError):
                bins(bad)
        self.assertFalse(boot(data)['matches_653605'])

    def test_multipass(self):
        d = decode(bytes.fromhex('0129000000 020100ff010807'), 'response')
        self.assertEqual(d['multipass'], dict(assistant=2, prompts=True, auto_pause=False,
                                              clasped=True, mode=8, mode_arg=7))

    def test_preferences(self):
        from tempfile import TemporaryDirectory
        from pathlib import Path
        from tools.cache_report import report
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / 'shared_prefs').mkdir()
            (root / 'files').mkdir()
            prefs = root / 'shared_prefs' / 'Human Shared Prefs.xml'
            prefs.write_text('<map><string name="SHARED_PREFS_FIRMWARE_INFO">'
                             '{"bins":[{"url":"private"}]}</string></map>')
            (root / 'files' / 'airoha.bins').write_bytes(b'incomplete')
            result = report(root)
            self.assertEqual(result['url_count'], 1)
            self.assertNotIn('private', str(result))
            self.assertEqual(result['airoha.bins']['layout'], 'unrecognized')
            prefs.write_text('<bad')
            self.assertEqual(report(root)['preferences'], 'unrecognized')

    def test_advertisement(self):
        from tools.human import advertisement
        for role, name in [('52', 'Creator'), ('4c', 'Joiner')]:
            data = bytes.fromhex('020106 08ff05e1'+role+'00000000')
            self.assertEqual(advertisement(data), {'candidate': name})
            with self.assertRaises(ValueError):
                advertisement(data[:-1])
        self.assertIsNone(advertisement(bytes.fromhex('030908ff00'))['candidate'])

    def test_synthetic_capture(self):
        from tools.human import boot_capture
        pairs = [(bytes.fromhex('02000f07000904') + bytes([0, i, 0, 1, 0]),
                  bytes(5) + bytes([9, 4]) + bytes(260)) for i in range(32)]
        self.assertEqual(boot_capture(pairs), boot(bytes(8192)))
        for bad in (pairs[1:], pairs[::-1], [pairs[1]] + pairs[1:],
                    [(pairs[0][0], bytes(267))] + pairs[1:]):
            with self.assertRaises(ValueError):
                boot_capture(bad)
