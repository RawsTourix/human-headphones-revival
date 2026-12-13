import unittest
try:
    import numpy as np
    from tools.fixture_tone import measure
except ModuleNotFoundError as exc:
    if exc.name != 'numpy':
        raise
    np = None


@unittest.skipIf(np is None, "ANC bench NumPy needed")
class Fixture(unittest.TestCase):
    def setUp(self):
        self.t = np.arange(4801)*2*np.pi*997/48000
        self.x = .4*np.cos(self.t)

    def test_gain_phase_thd(self):
        y = .2*np.cos(self.t-.3)+.002*np.sin(2*self.t)+.01
        r = measure(np.column_stack((self.x, y, -y, 0*y)), 48000, 997)
        self.assertAlmostEqual(r[1]['gain_db'], -6.020599913)
        self.assertAlmostEqual(r[1]['phase_deg'], np.degrees(-.3))
        self.assertAlmostEqual(r[2]['phase_deg'], 180+np.degrees(-.3))
        self.assertAlmostEqual(r[1]['thd23'], .01)
        self.assertIsNone(r[3]['phase_deg'])

    def test_reject(self):
        for ref, hz in [(self.x*3, 997), (0*self.x, 997), (self.x, 8000),
                        (self.x, 10), (self.x*np.nan, 997)]:
            with self.assertRaises(ValueError):
                measure(np.column_stack((ref, self.x)), 48000, hz)
