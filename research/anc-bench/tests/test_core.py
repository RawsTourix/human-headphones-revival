import unittest
import numpy as np
from anc_bench.paths import PathBank, AcousticPlant
from anc_bench.controllers import ControlConfig, Controller, FilteredReference
from anc_bench.simulation import Bench
from anc_bench.evaluation import attenuation_db
from anc_bench.demo import toy, experiment


class CoreTests(unittest.TestCase):
    def setUp(self):
        self.p = toy()
        self.model = self.p.driver[:3]
        self.q = np.random.default_rng(7).uniform(-.2,.2,(1000,2))
        self.m = np.random.default_rng(8).uniform(-.1,.1,1000)

    def bench(self, mode="off", **kwargs):
        return Bench(self.p,ControlConfig(mode=mode,taps=12,**kwargs),self.model)

    def test_reject_direct_driver(self):
        g=self.p.driver.copy()
        g[0,0]=.1
        with self.assertRaises(ValueError):
            PathBank(self.p.primary,g,2)

    def test_impulse_paths(self):
        plant=AcousticPlant(self.p)
        out=[]
        for k in range(9):
            out.append(plant.observe([float(k==0),0.]))
            plant.apply(float(k==0))
        expected=self.p.primary[:,0,:].copy()
        expected[:,:3]+=self.p.driver
        np.testing.assert_allclose(np.array(out[:8]).T,expected,atol=1e-12)

    def test_off_superposition(self):
        a=self.bench().run(self.q,self.m)
        b=self.bench().run(self.q)
        c=self.bench().run(np.zeros_like(self.q),self.m)
        np.testing.assert_allclose(a.receivers,b.receivers+c.receivers,atol=1e-12)
        np.testing.assert_allclose(a.error,b.error,atol=1e-12)
        np.testing.assert_array_equal(a.feedforward,0.)
        np.testing.assert_array_equal(a.applied,self.m)

    def test_prefix_and_streaming(self):
        a=self.bench("hybrid",feedback_gain=.15).run(self.q,self.m)
        b=self.bench("hybrid",feedback_gain=.15)
        c=b.run(self.q[:319],self.m[:319])
        d=b.run(self.q[319:],self.m[319:])
        for name in ("receivers","references","error","applied","clipped","fault"):
            np.testing.assert_array_equal(getattr(a,name),np.concatenate([getattr(c,name),getattr(d,name)]))
        np.testing.assert_array_equal(a.weights,d.weights)
        e=self.bench("hybrid",feedback_gain=.15).run(self.q[:319],self.m[:319])
        np.testing.assert_array_equal(c.applied,e.applied)

    def test_filtered_reference_closed_loop(self):
        f=FilteredReference([0,.8],1,.2)
        seq=np.array([f.step([float(k==0)])[0] for k in range(8)])
        np.testing.assert_allclose(seq,np.r_[0.,.8*(-.16)**np.arange(7)],atol=1e-12)

    def test_gradient_finite_difference(self):
        # Freeze weights, compare actual plant error derivative at one sample.
        cfg=ControlConfig(mode="fixed",taps=12)
        k=80
        w=np.zeros((2,12))
        def loss(weights):
            e=Bench(self.p,cfg,self.model,weights).run(self.q[:k+1]).error[k]
            return .5*e*e
        h=1e-6
        grad=np.zeros_like(w)
        for i in range(2):
            for j in range(12):
                delta=np.zeros_like(w);delta[i,j]=h
                grad[i,j]=(loss(w+delta)-loss(w-delta))/(2*h)
        controller=Controller(cfg,2,self.model[-1],w)
        off=self.bench().run(self.q[:k+1])
        for x,e in zip(off.references,off.error):
            controller.propose(x,e)
        np.testing.assert_allclose(grad,off.error[k]*controller.xf,atol=1e-10)

    def test_music_only(self):
        for mode in ("fxlms","fxnlms","feedback","hybrid"):
            gain=.15 if mode in ("feedback","hybrid") else 0.
            a=self.bench(mode,feedback_gain=gain).run(np.zeros_like(self.q),self.m)
            np.testing.assert_allclose(a.applied,self.m,atol=1e-12)
            np.testing.assert_allclose(a.error,0.,atol=1e-12)
            np.testing.assert_allclose(a.weights,0.,atol=1e-12)

    def test_clipping_latches_fault(self):
        m=np.zeros(1000);m[20]=2.
        a=self.bench("hybrid",feedback_gain=.15).run(self.q,m)
        self.assertTrue(a.clipped[20])
        self.assertTrue(a.fault[20:].all())
        self.assertEqual(a.applied[20],1.)
        np.testing.assert_array_equal(a.feedforward[21:],0.)
        np.testing.assert_array_equal(a.feedback[21:],0.)

    def test_invalid_secondary_and_feedback(self):
        with self.assertRaises(ValueError):
            FilteredReference([.1,.8],1,0.)
        with self.assertRaises(ValueError):
            FilteredReference([0.,.8],1,2.)
        with self.assertRaises(ValueError):
            ControlConfig(mode="off",feedback_gain=.1)

    def test_metric(self):
        self.assertAlmostEqual(attenuation_db([1.,-1.],[.5,-.5]),6.020599913)
        self.assertIsNone(attenuation_db([1.,-1.],[0.,0.]))

    def test_convergence(self):
        data=experiment()
        for mode in ("fxlms","fxnlms","hybrid"):
            result=data["results"][mode]
            measured=result["eardrum_db"]
            if measured is None:
                self.assertLessEqual(result["eardrum_on_power"],result["metric_floor"])
                self.assertGreater(result["eardrum_off_power"],result["metric_floor"])
                self.assertGreater(result["eardrum_db_lower_bound"],15.)
            else:
                self.assertGreater(measured,15.)
            self.assertEqual(result["clips"],0)
            self.assertFalse(result["fault"])

    def test_correlated_and_silent_refs(self):
        q=self.q.copy();q[:,1]=q[:,0]
        a=self.bench("fxnlms").run(q)
        self.assertTrue(np.isfinite(a.weights).all())
        self.assertFalse(a.fault.any())
        b=self.bench("fxnlms").run(np.zeros_like(q))
        np.testing.assert_array_equal(b.weights,0.)


if __name__=="__main__":
    unittest.main()
