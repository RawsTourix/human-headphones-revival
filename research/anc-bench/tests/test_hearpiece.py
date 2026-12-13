import unittest
import numpy as np
from anc_bench.hearpiece import path_arrays,Scaling
from anc_bench.paths import AcousticPlant


class HearpieceTests(unittest.TestCase):
    def setUp(self):
        self.h=np.zeros((87,10,356))
        self.g=np.zeros((4,10,756))
        for j in range(10):
            self.h[3,j,0]=j+1
            self.h[8,j,44]=j+11
            self.g[0,j,0]=j+21
            self.g[1,j,44]=j+31

    def test_mapping_and_full_support(self):
        b=path_arrays(self.h,self.g,[3,8],0,Scaling(1,1,1))
        np.testing.assert_array_equal(b.primary[:,0,0],[7,9,3,1])
        np.testing.assert_array_equal(b.primary[:,1,44],[17,19,13,11])
        np.testing.assert_array_equal(b.driver[:,0],0)
        np.testing.assert_array_equal(b.driver[:,1],[27,29,23,21])
        self.assertEqual(b.driver.shape,(4,757))

    def test_right_extra_delay_and_scale(self):
        b=path_arrays(self.h,self.g,[3],1,Scaling(2,3,4),2)
        np.testing.assert_array_equal(b.primary[:,0,0],np.array([8,10,4,2])*8)
        np.testing.assert_array_equal(b.driver[:,47],np.array([38,40,34,32])*12)
        self.assertEqual(b.driver.shape,(4,759))

    def test_causal_plant(self):
        b=path_arrays(self.h,self.g,[3],0,Scaling(1,1,1))
        a=AcousticPlant(b)
        np.testing.assert_array_equal(a.observe([0]),0)
        a.apply(1)
        np.testing.assert_array_equal(a.observe([0]),[27,29,23,21])

    def test_reject_invalid(self):
        for idx in ([],[-1],[87],[0.5]):
            with self.assertRaises(ValueError):
                path_arrays(self.h,self.g,idx,0)
        with self.assertRaises(ValueError):
            Scaling(0,1,1)


if __name__=="__main__":
    unittest.main()
