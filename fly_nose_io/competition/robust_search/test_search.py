import unittest
import numpy as np

from .search import CANDIDATES, CorrelatedFit, Search, covariance, prediction


class InferenceTests(unittest.TestCase):
    def test_recursive_whitening_matches_joint_generalized_least_squares(self):
        xy=np.array([[0.,0.],[.15,0.],[.3,0.],[.3,0.],[.3,.15],[.3,.3]])
        ts=np.array([.5,1.,1.5,2.,3.5,4.])
        y=np.array([-63,-64.5,-62.5,-63,-60,-59.])
        estimator=CorrelatedFit()
        for p,t,sig in zip(xy,ts,y,strict=True):
            estimator.add(p,t,sig)
        K=np.array([covariance(xy,ts,p,t) for p,t in zip(xy,ts,strict=True)])+np.eye(len(y))
        residual=y[:,None]-np.array([prediction(p) for p in xy])
        ones=np.ones(len(y))
        inv_one=np.linalg.solve(K,ones)
        reference=residual - (inv_one@residual)/(ones@inv_one)
        expected=-.5*np.sum(reference*np.linalg.solve(K,reference),axis=0)
        np.testing.assert_allclose(estimator.log_likelihood(),expected,atol=1e-9)

    def test_offset_invariance_and_safe_missing_input(self):
        fits=[CorrelatedFit(),CorrelatedFit()]
        for i,p in enumerate((np.array([0.,0.]),np.array([.15,0.]),np.array([.15,.15]))):
            for fit,bias in zip(fits,(-10,10),strict=True):
                fit.add(p,i*.5,-60+i+bias)
        np.testing.assert_allclose(fits[0].log_likelihood(),fits[1].log_likelihood(),atol=1e-9)
        for scout in (True,False):
            controller=Search(1,scout)
            obs=dict(timestamp_ms=500,heading_rad=.2,heading_valid=True,median_rssi_dbm=None)
            self.assertEqual(controller(obs),dict(action="stop",duration_ms=0))
            self.assertEqual(len(controller.fit.times),0)
            self.assertIsNone(controller(obs|dict(timestamp_ms=1000,median_rssi_dbm=-67)))
            self.assertEqual(controller(obs|dict(timestamp_ms=1500,median_rssi_dbm=-66))["action"],"forward")
            self.assertEqual(controller(obs|dict(timestamp_ms=2000)),dict(action="stop",duration_ms=0))
            self.assertAlmostEqual(np.linalg.norm(controller.pos),.15)
            self.assertEqual(len(controller.fit.times),2)


if __name__ == "__main__":
    unittest.main()
