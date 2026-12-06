import io
import json
import unittest

from fly_nose_io.competition.linux_ble.discriminate import score_capture
from .run import Indicator, factory

TARGET='33333333-3333-4333-8333-333333333333'
DECOY='44444444-4444-4444-8444-444444444444'

def tick(t):
    return dict(type='tick',timestamp_ms=t)

def packet(t,s,v):
    return dict(type='packet',timestamp_ms=t,session_id=s,rssi_dbm=v)


class IndicatorChecks(unittest.TestCase):
    def test_streamed_windows_before_final_tick_and_independent_full_model_replay(self):
        out=io.StringIO();indicator=Indicator((TARGET,DECOY),factory(),out)
        rows=[tick(0),packet(40,TARGET,-127),tick(500),packet(550,DECOY,-50),
              packet(1000,TARGET,-50),packet(1150,DECOY,-50),tick(1500),
              packet(1501,TARGET,-57),packet(1600,DECOY,-55),tick(2000),tick(2500)]
        for row in rows[:-1]:
            indicator.receive(row)
        live=list(map(json.loads,out.getvalue().splitlines()))
        self.assertEqual(len(live),4)
        self.assertIsNone(live[0]['teaching_end_ms'])
        self.assertIsNone(live[1]['median_rssi_dbm'][0])
        self.assertEqual(live[2]['teaching_end_ms'],1500)
        self.assertEqual(live[2]['last_packet_age_ms'],[500,350])
        indicator.receive(rows[-1]);live=list(map(json.loads,out.getvalue().splitlines()))
        offline=score_capture(rows,TARGET,DECOY,factory())
        for r,q in zip(live,offline['windows'],strict=True):
            for k in ('end_ms','counts','scored','median_rssi_dbm','selected'):
                self.assertEqual(r[k],q[k])
            for a,b in zip(r['fly_similarity'],q['fly_similarity']):
                if b is None:self.assertIsNone(a)
                else:self.assertAlmostEqual(a,b,places=6)
        self.assertEqual(live[-1]['selected']['fly'],'abstain')
        self.assertEqual(live[-1]['fly_similarity'],[None,None])

    def test_single_target_has_no_decoy_slot(self):
        stream = io.StringIO()
        indicator = Indicator([TARGET], factory(), stream)
        rows = [tick(0), packet(100, TARGET, -50), tick(500),
                packet(700, TARGET, -50), tick(1000), tick(1500)]
        for row in rows:
            indicator.receive(row)
        online = list(map(json.loads, stream.getvalue().splitlines()))
        reference = score_capture(rows, TARGET, None, factory())
        self.assertEqual(reference["roles"], ["target"])
        self.assertEqual([r["counts"] for r in online], [[1], [1], [0]])
        self.assertEqual(online[-1]["fly_similarity"], [None])
        self.assertEqual(reference["summary"]["fly"]["target_selections"], 1)
        self.assertEqual([r["selected"] for r in online],
                         [r["selected"] for r in reference["windows"]])
        with self.assertRaises(ValueError):
            indicator.receive(packet(1510, DECOY, -50))

    def test_ignored_bystander_no_scores_and_duplicate_enrollment(self):
        out=io.StringIO();p=Indicator((TARGET,DECOY),None,out);p.receive(tick(0))
        with self.assertRaises(ValueError):p.receive(packet(25,'55555555-5555-4555-8555-555555555555',-20))
        self.assertEqual(out.getvalue(),'')
        with self.assertRaises(ValueError):Indicator((TARGET,TARGET),None,out)

if __name__=='__main__':unittest.main()
