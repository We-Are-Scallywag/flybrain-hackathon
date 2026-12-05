import unittest
from .shadow import from_trace, shadow


class ShadowTest(unittest.TestCase):
    def windows(self, changed=None):
        lines = ["FN ready target=t control=d"]
        for i in range(1, 11):
            end = i * 500
            t, d = (-68 if i <= 4 else -61), -78
            nt, nd, st, sd, choice, us = 2, 2, .9, .1, "target", 380000
            if i == 8:
                if changed == "stale": us = 500000
                if changed == "decoy": st, sd, choice = .1, .9, "decoy"
                if changed == "empty": nt, st, choice = 0, 0., "none"
                if changed == "near": t = -55
                if changed == "tie": st, sd, choice = .7, .7, "tie"
                if changed == "weak_margin": d = t - 1
                if changed == "no_gain": t = -69
            for j in range(2):
                if j < nt: lines.append(f"FN packet={end - 30 + j},0,{t}")
                if j < nd: lines.append(f"FN packet={end - 25 + j},1,{d}")
            lines.append(f"FN window={end} counts={nt},{nd} scores={st:.4f},{sd:.4f} selected={choice} us={us}")
        return from_trace(lines, "t", "d")

    def test_paired_forward(self):
        s = shadow(self.windows(),500,3500,clear=True,advanced=True)
        self.assertEqual(s["action"], {"action":"forward", "duration_ms":250, "seq":0})
        self.assertEqual((s["minimum_gain_db"],s["motor_writes"]), (7,0))

    def test_stop_overrides(self):
        for change in ["stale","decoy","empty","near","tie","weak_margin","no_gain"]:
            with self.subTest(change=change):
                s=shadow(self.windows(change),500,3500,clear=True,advanced=True)
                self.assertEqual(s["action"]["action"],"stop")
        for clear, advanced in [(False,True),(True,False)]:
            self.assertEqual(shadow(self.windows(),500,3500,clear=clear,advanced=advanced)["action"]["action"],"stop")


if __name__ == "__main__":
    unittest.main()
