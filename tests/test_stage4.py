import json
import struct
from pathlib import Path
import tempfile
import unittest
from tools.cirrus_inventory import inventory

try:
    import numpy as np
    from scipy import signal
    from tools import measurement_lab as lab
except ModuleNotFoundError as exc:
    if exc.name not in ('numpy', 'scipy'):
        raise
    lab = None


class Formats(unittest.TestCase):
    def test_firmware(self):
        data = struct.pack('<4sIHBB28xII', b'WMFW', 40, 1, 2, 2, 0x05000003, 3)+b'abc'
        self.assertEqual(inventory(data, 6)['records'][0]['candidate_start'], 0x320006)
        for n in range(len(data)):
            if n != 40:
                with self.assertRaises(ValueError):
                    inventory(data[:n])

    def test_coeff(self):
        header = struct.pack('<4sI3xB4x', b'WMDR', 16, 2)
        block = struct.pack('<HHIIII', 4, 5, 8, 0x1020300, 48000, 1)+bytes(4)
        items = inventory(header+block*2)['records']
        self.assertEqual((items[1]['start'], items[1]['version']), (40, 0x10203))
        with self.assertRaises(ValueError):
            inventory(header+block[:-1])
        with self.assertRaises(ValueError):
            inventory(b'WMDR'+bytes(20))


@unittest.skipIf(lab is None, 'requires scipy and numpy')
class Audio(unittest.TestCase):
    def setUp(self):
        self.fs = 48000
        self.t = np.arange(self.fs)/self.fs
        self.x = np.random.default_rng(8).normal(0, .03, self.fs)

    def test_sweep(self):
        x = .2*signal.chirp(self.t, 30, 1, 18000, method='logarithmic')
        x = np.r_[x, np.zeros(300)]
        fir = [0]*12+[.6, -.2]
        y = signal.lfilter(fir, [1], x)
        a = lab.response(np.c_[x, y], self.fs)
        _, h = signal.freqz(fir, worN=a['hz'], fs=self.fs)
        np.testing.assert_allclose(a['H'][:, 0][a['valid'][:, 0]], h[a['valid'][:, 0]], atol=1e-9)

    def test_routes(self):
        x = np.r_[self.x, np.zeros(100)]
        y = np.roll(x, 17)
        a = lab.response(np.c_[x, y, .01*y], self.fs)
        b = lab.response(np.c_[x, .5*y, .005*y], self.fs)
        np.testing.assert_allclose(a['db'][:, 1]-a['db'][:, 0], -40, atol=1e-6)
        np.testing.assert_allclose(a['delay_s'], 17/self.fs, atol=1e-9)
        np.testing.assert_allclose(lab.compare(a, b)[0], -6.020599913, atol=1e-7)
        self.assertEqual(int(a['ir'][:, 0].argmax()), 17)

    def test_welch(self):
        z = lab.response(np.c_[self.x, -.5*self.x, np.roll(self.x, 8000)], self.fs, 1024)
        np.testing.assert_allclose(z['H'][:, 0], -.5, atol=1e-9)
        self.assertFalse(z['valid'][:, 1].any())

    def test_distortion(self):
        s = lambda f: np.sin(2*np.pi*f*self.t)
        x = .2*s(1000)
        y = x+.002*s(2000)+.004*s(5000)
        r = lab.distortion(np.c_[x, y], self.fs, 1000)[1]
        self.assertAlmostEqual(r['thd23'], .01)
        self.assertAlmostEqual(r['thdn'], np.sqrt(.0005))
        x += .2*s(1100)
        y = x+.002*(s(900)+s(1200))
        self.assertAlmostEqual(lab.imd(np.c_[x, y], self.fs, 1000, 1100)[1], .01)

    def test_drift(self):
        y = np.roll(self.x, 3)
        y[24000:] = np.roll(self.x, 7)[24000:]
        lag, ppm = lab.drift(np.c_[self.x, y], self.fs, 40)
        self.assertEqual(lag[0], 3)
        self.assertAlmostEqual(ppm[0], 4e6/36000)

    def test_limits(self):
        self.assertEqual(lab.mix_stats([[.7, .4], [.8, -.7]])['overload'], 1)
        for x in (self.x*100, self.x*np.nan, self.x*0):
            with self.assertRaises(ValueError):
                lab.response(np.c_[x, self.x], self.fs)

    def test_file(self):
        with tempfile.TemporaryDirectory() as folder:
            a, b = Path(folder)/'in.npz', Path(folder)/'out.npz'
            meta = dict(session='test', origin='synthetic', mode=None, channels=['r', 'y'],
                        calibration={}, profile=None, events=[])
            np.savez(a, fs=self.fs, samples=np.c_[self.x, self.x], meta=json.dumps(meta))
            lab.analyze(a, b)
            with np.load(b, allow_pickle=False) as data:
                self.assertEqual(len(json.loads(str(data['meta']))['input_sha256']), 64)
            with self.assertRaises(FileExistsError):
                lab.analyze(a, b)

    def test_levels(self):
        from tools.profile_metrics import level_steps, routing
        a = level_steps([-12, -6], [[-12]*3, [-9, -7, -7]])
        np.testing.assert_allclose(a['compression_db'], [1])
        np.testing.assert_allclose(a['spectral_change_db'], [[-2, 0, 0]])
        d, masked = routing([[1, .01], [0, 1]], [0, 1], .001)
        np.testing.assert_allclose(d, [[0, 40], [60, 0]])
        self.assertTrue(masked[1, 0])


class Eq(unittest.TestCase):
    def test_gains(self):
        from tools.madera_eq import gains, inspect_prefix
        self.assertEqual(gains(12*64+24*2+1, 31*2048+13*64)['db'], [-12, 0, 12, None, 1])
        self.assertEqual(inspect_prefix(bytes(8)+b'\x10\x00'+bytes(26)),
                         [True, False, True, True, True])

    def test_eq_boundaries(self):
        from tools.madera_eq import accepted
        for b in range(-4096, 4097):
            for k in (-1, 0, 1):
                for sign in (-1, 1):
                    a = sign*(4096-b+k)
                    oracle = abs(b) < 4096 and (abs(a)*65536)//(4096-b) < 65536
                    self.assertEqual(accepted(True, a, b), oracle)
        self.assertFalse(accepted(False, -4096, 0))
        self.assertTrue(accepted(False, 4095, 32767))
