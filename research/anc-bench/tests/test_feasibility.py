import unittest
import numpy as np
from anc_bench.feasibility import approximation, path_error, real_ridge, design, metrics, oracle, response


class FeasibilityTests(unittest.TestCase):
    def test_exact_full_delay(self):
        g=np.zeros(756);g[43]=.03;g[50]=.8
        h=approximation(g,45)
        np.testing.assert_array_equal(h,np.r_[0.,g])
        self.assertLess(path_error(g,h,45)["60_500"]["max_db"],1e-10)

    def test_causal_when_no_negative_support(self):
        g=np.zeros(756);g[49]=.8;g[60]=-.1
        h=approximation(g,1)
        self.assertEqual(h[0],0.)
        self.assertLess(path_error(g,h,1)["60_2000"]["relative_complex_rms"],1e-10)

    def test_real_ridge(self):
        a=np.array([[1+1j,2],[3,2j]])
        w=np.array([.3,-.4])
        np.testing.assert_allclose(real_ridge(a,a@w,1e-10),w,atol=1e-9)

    def test_causal_design_on_toy(self):
        p=np.zeros((2,4,16))
        p[0,0,0]=1;p[1,1,0]=1
        p[0,2:,4]=.5;p[1,2:,5]=.7
        g=np.zeros((4,8));g[2:,2]=.8
        p,s=response(p),response(g)
        w=design(p,s,[0,1],8,1e-6)
        result=metrics(p,s,w,[0,1])
        self.assertGreater(result["eardrum_60_500"]["aggregate_db"],25)
        self.assertEqual(w.shape,(2,8))


if __name__=="__main__":
    unittest.main()
