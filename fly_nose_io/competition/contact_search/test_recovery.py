import math
import unittest

import numpy as np
from fly_nose.encoder import Advert
from fly_nose.interface import TARGET_ID, uuid_token
from ..matched_search.policy import Spatial
from ..matched_search.test_experiment import obs
from .recovery import ContactSearch


def policies():
    teaching=[Advert((uuid_token(TARGET_ID),),-59.)]
    return Spatial(1.3,.5,None,teaching), ContactSearch(.35,.6,teaching)


class Recovery(unittest.TestCase):
    def test_same_core_before_first_contact(self):
        spatial,new=policies()
        for tick in range(15):
            frame=obs(tick*500,-67+tick%3)
            self.assertEqual(spatial.act(frame),new.act(frame))
            np.testing.assert_array_equal(spatial.pos,new.pos)
        self.assertEqual(new.remembered_avoids,0)

    def test_first_leg_points_back_down_incoming_path_independent_of_rssi(self):
        maneuvers=[]
        for strength in (None,-52,-85):
            _,p=policies();p.act(obs())
            result=p.act(obs(500,strength,collision=True))
            self.assertIn(result['action'],('left','right'))
            np.testing.assert_allclose(p.escape[0],[-.35,0],atol=1e-12)
            self.assertEqual(p.escape_visits,1)
            maneuvers.append([result['action'],p.escape[1].tolist()])
        self.assertEqual(maneuvers[0],maneuvers[1]);self.assertEqual(maneuvers[1],maneuvers[2])

    def test_virtual_block_only_when_travelling_towards_hit(self):
        _,p=policies();p.hits.append(np.array([.30,0]))
        self.assertTrue(p._near_known_contact(0.))
        self.assertFalse(p._near_known_contact(math.pi))
        first=p.act(obs())
        self.assertIn(first['action'],('left','right'));self.assertEqual(p.remembered_avoids,1)

    def test_expired_signal_and_unknown_heading_override_recovery(self):
        _,p=policies();p.act(obs());p.act(obs(500,None,collision=True))
        self.assertEqual(p.act(obs(3000,None,heading=math.pi))['action'],'stop')
        frame=obs(3500);frame['heading_valid']=False
        self.assertEqual(p.act(frame)['duration_ms'],0)


if __name__=='__main__':
    unittest.main()
