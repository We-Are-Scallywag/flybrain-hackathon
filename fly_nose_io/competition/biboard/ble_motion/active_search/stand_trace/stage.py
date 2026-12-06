"""Add a one-shot, read-only stand IMU recorder to the onboard search build."""
import argparse
from pathlib import Path
import shutil
from ..stage import edit, stage

def instrument(src):
    shutil.copyfile(Path(__file__).with_name("trace.h"), src / "stand_trace.h")
    edit(src / "motion_link.cpp", [
        ('#include "motion_link.h"', '#include "motion_link.h"\n#include "stand_trace.h"'),
        ('static Gate gate;', '''static Gate gate;
static standtrace::Trace standTrace;
void flushStandSample() {
    standtrace::Sample s{};
    int index;
    uint8_t cause;
    portENTER_CRITICAL(&lock);
    const bool ok = !gate.working() && standTrace.take(s, index, cause);
    portEXIT_CRITICAL(&lock);
    if (ok) Serial.printf("FN stand_trace %d %u %u %d %d %u %u\\n",
        index, unsigned(cause), unsigned(s.ms), int(s.pitch100), int(s.roll100),
        unsigned(s.acceleration1000), unsigned(s.flags));
}'''),
        ('gate.observe(now, latest.imu.flags == 0);', '''gate.observe(now, latest.imu.flags == 0);
    const auto &s = latest.imu;
    const uint8_t cause = gate.phase == fault && firstTrip.phase == standing ? 1 :
        prior == standing && gate.phase == fault ? 1 : prior == ready && gate.softStand ? 2 : 0;
    standTrace.record({t, s.pitch, s.roll, s.gravity, s.flags}, cause);''')
    ])
    edit(src / "motion_link.h", [('void invalidate();', 'void invalidate();\nvoid flushStandSample();')])
    # Drain only after wirelessMotionTick has released the PWM outputs on a trip.
    edit(src / "main.cpp", [('if (wirelessMotionTick()) { delay(1); return; }',
        'const bool owned = wirelessMotionTick();\n  motionlink::flushStandSample();\n  if (owned) { delay(1); return; }')])

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("opencat", type=Path)
    parser.add_argument("destination", type=Path)
    parser.add_argument("--key", required=True, type=Path)
    parser.add_argument("--target", default="707832c4-b2f2-4f2b-86c6-2a4950960bc3")
    parser.add_argument("--second", default="99967528-0625-472c-8271-6963cb45c351")
    a = parser.parse_args()
    stage(a.opencat, a.destination, a.target, a.second, a.key)
    instrument(a.destination / "src")
