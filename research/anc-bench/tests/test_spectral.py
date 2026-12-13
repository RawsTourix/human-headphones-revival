import unittest
import numpy as np
from scipy.signal import lfilter
from anc_bench.spectral import cross_spectrum,propagated_power,spectrum,fixed_run
from anc_bench.feasibility import NFFT


class SpectralTests(unittest.TestCase):
    def test_csd_phase_and_propagation(self):
        rng=np.random.default_rng(17)
        a=rng.normal(size=3*NFFT)
        b=np.roll(a,3)
        q=np.stack([a,b],axis=1)
        c=cross_spectrum(q)
        np.testing.assert_allclose(c,c.conj().transpose(0,2,1),atol=1e-14)
        H=np.tile([1.,-1.],(len(c),1))
        np.testing.assert_allclose(propagated_power(H,c),spectrum(a-b),atol=1e-12)
        self.assertGreater(np.min(np.linalg.eigvalsh(c)),-1e-12)

    def test_fixed_leakage_recurrence(self):
        p=np.zeros((4,1,4));p[:,0,0]=1.
        g=np.zeros((4,4));g[0,1]=.2;g[3,2]=.5
        est=g.copy();est[0,1]=.1
        w=np.array([[.4,0.],[0.,0.]])
        q=np.zeros((100,1));q[0]=1.
        off,on,u,bound=fixed_run(p,g,est,w,q)
        np.testing.assert_allclose(u,lfilter([.4],[1.,-.04],q[:,0]),atol=1e-12)
        np.testing.assert_allclose(on[:,-1],off[:,-1]+lfilter(g[-1],[1.],u),atol=1e-12)
        self.assertAlmostEqual(bound,.04)

    def test_prefix_causality(self):
        p=np.ones((4,1,2))*.1;g=np.zeros((4,3));g[:,1]=.1
        w=np.ones((2,4))*.01;q=np.random.default_rng(4).normal(size=(1000,1))
        a=fixed_run(p,g,g,w,q)[1]
        b=fixed_run(p,g,g,w,q[:100])[1]
        np.testing.assert_allclose(a[:100],b,atol=1e-12)


if __name__=="__main__":unittest.main()
