import ast
import inspect
import math
import unittest

from fly_nose.encoder import Advert
from fly_nose.interface import OBSERVATION_KEYS, TARGET_ID, uuid_token, validate_action
from fly_nose.policies import get_nose
from fly_nose.sim import make_field
from fly_nose.trials import run_trial
from . import policy
from .policy import Spatial, gate_bank
from .run import one


def obs(t=0, rssi=-66, heading=0., collision=False):
    return dict(timestamp_ms=t,window_ms=500,target_id=TARGET_ID,median_rssi_dbm=rssi,
                packet_count=0 if rssi is None else 3,last_packet_age_ms=0 if rssi is not None else None,
                heading_rad=heading,heading_valid=True,obstacle=collision,stop=False)


def spatial():
    return Spatial(.8,.5,None,[Advert((uuid_token(TARGET_ID),),-59)])


class Contract(unittest.TestCase):
    def test_policy_port_and_missing(self):
        self.assertEqual(set(obs()),set(OBSERVATION_KEYS))
        imports=[node.module for node in ast.walk(ast.parse(inspect.getsource(policy))) if isinstance(node,ast.ImportFrom)]
        self.assertFalse(any('sim' in module for module in imports))
        p=spatial()
        self.assertEqual(p.act(obs(rssi=None))['action'],'stop')
        self.assertEqual(len(p.samples),0)
        self.assertEqual(p.act(obs(500))['action'],'forward')
        self.assertEqual(p.act(obs(3500,None))['action'],'stop')
        self.assertEqual(p.observed,1)

    def test_collision_turn_is_independent_of_rssi_and_dead_reckoning_stops(self):
        responses=[]
        for level in [None,-45,-85]:
            p=spatial();p.act(obs());a=p.act(obs(500,level,collision=True))
            self.assertIn(a['action'],('left','right'))
            self.assertEqual(tuple(p.pos),(0.,0.))
            responses.append(a)
        self.assertEqual(responses[0],responses[1]);self.assertEqual(responses[1],responses[2])

    def test_compass_frame_rotation_and_action_bounds(self):
        a,b=spatial(),spatial()
        for tick in range(40):
            heading=((tick//10)*.7+.02*tick)%math.tau
            def act(p,offset):
                return validate_action(p.act(obs(tick*500,-72+tick%7,(heading+offset)%math.tau,tick==19)))
            self.assertEqual(act(a,0),act(b,1.2))
        self.assertEqual(a.seq,40)

    def test_reference_runner_on_original_training_field(self):
        original=run_trial(('rssi_filtered',0,'partial',100,'train',8,1.,'pop'))
        actual=one(make_field('partial',100),'rssi_filtered',(8,1.))
        for column in ('success','time_s','distance_m','wrong_target','collisions','final_dist_target'):
            self.assertEqual(actual[column],original[column])

    def test_gate_matches_direct_full_circuit_after_actual_teaching(self):
        for variant in ('connectome','rewired'):
            bank=gate_bank(variant,TARGET_ID)
            n=get_nose(variant,0)
            n.learn([Advert((uuid_token(TARGET_ID),),-59.)])
            for level in [-92,-74,-58]:
                direct=n.sniff([Advert((uuid_token(TARGET_ID),),float(level))]).approach
                self.assertAlmostEqual(bank[41,level+100],direct,places=7)


if __name__=='__main__':
    unittest.main()
