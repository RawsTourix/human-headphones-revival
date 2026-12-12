import unittest
import os
from pathlib import Path
from tools import bootmap, header_crc, lab_trace, probe_mock

ROW = dict(session='bench', t_ns=10, order=0, side='R', role='Joiner',
           kind='event', hex='302c6451')


class Offline(unittest.TestCase):
    def test_tables(self):
        t = bootmap.tables()
        self.assertEqual(list(map(len, t.values())), [256, 16, 512, 256])
        self.assertEqual(t[0x1bb4][2:4].hex(), '1189')
        self.assertEqual(t[0x1aa4][1], 49)
        for i in range(256):
            self.assertEqual(t[0x1db4][t[0x1db4][i]], i)

    def test_wrong_image(self):
        with self.assertRaises(ValueError):
            bootmap.analyze(bytes(8192))

    def test_crc(self):
        self.assertEqual(header_crc.reflected(b'123456789'), 0x6f91)
        msg = bytes(range(62))
        header = msg+header_crc.reflected(msg).to_bytes(2, 'little')
        self.assertEqual(header_crc.inspect(header)['residue'], 0)
        self.assertEqual(header_crc.inspect(header)['detected'], 512)

    def test_crc_length(self):
        with self.assertRaises(ValueError):
            header_crc.inspect(bytes(63))

    def test_order(self):
        other = dict(ROW, order=1, role='Creator')
        self.assertEqual(lab_trace.compare([ROW, other], [other, ROW]), [])
        self.assertEqual(lab_trace.replay([ROW])[0][-1]['battery'], [100, 81])

    def test_identity(self):
        for key, val in [('side', 'L'), ('role', 'Creator'), ('hex', '302c6450')]:
            self.assertEqual(lab_trace.compare([ROW], [dict(ROW, **{key: val})]), [(0, 'frame')])

    def test_clock(self):
        later = [dict(ROW, t_ns=12)]
        self.assertEqual(lab_trace.compare([ROW], later, 1), [(0, 'time')])
        self.assertEqual(lab_trace.compare([ROW], later, 2), [])
        self.assertEqual(lab_trace.compare([ROW], []), [(0, 'missing')])
        self.assertEqual(lab_trace.compare([], [ROW]), [(0, 'extra')])

    def test_malformed(self):
        for rows in ([ROW, ROW], [dict(ROW, t_ns=-1)], [dict(ROW, hex='302c4b')],
                     [dict(ROW, kind='xsam')], [dict(ROW, side='Creator')]):
            with self.assertRaises(ValueError):
                lab_trace.replay(rows)

    def test_mock_unknown_opcode(self):
        with self.assertRaises(ValueError):
            probe_mock.dispatch(['0000 unsupported'], [], 0, 0, {})


@unittest.skipUnless(os.getenv('HH_PRIVATE'), 'set HH_PRIVATE for private corpus')
class Corpus(unittest.TestCase):
    def test_image(self):
        b = (Path(os.environ['HH_PRIVATE'])/'boot').read_bytes()
        idx = bootmap.analyze(b)
        self.assertTrue(all(v['exact'] for v in idx['tables'].values()))
        self.assertEqual(idx['call_scores']['big:800000'], 105)
        self.assertEqual(idx['distinct_targets'], 54)
        self.assertEqual(header_crc.inspect(b[:64])['computed'], '0xb786')

    def test_dispatch(self):
        root = Path(os.environ['HH_PRIVATE'])
        for version in ('407108', '653605', '1362323'):
            apk, = root.glob('*_'+version+'_*.apk')
            r = probe_mock.run(apk, root/version)
            self.assertEqual(r['results'], [[256,[75]], [257,[3]], [270,[0]], [271,[]],
                                            [270,[1]], [271,[]], [270,[2]], [278,[]], None, None])
            self.assertEqual(r['rejected'], [256, 278])
            self.assertEqual(r['direct_listing_refs'], 0)
            for key, expected in [('HumanAirohaLink', [[3]]+[[8]]*5),
                                  ('MockAirohaLink', [[3],[8,0],[8,0],[8,127],[8,255],[8,0]])]:
                self.assertEqual(r['audio'][key], [[0x7015, p] for p in expected])
