"""Stage the Bittle profile that prepares enrolled sensing during leveling."""
import argparse
import shutil
from pathlib import Path
from ..stage import edit, stage

def configure(src):
    shutil.copyfile(Path(__file__).with_name("rail.h"), src / "demo_rail.h")
    edit(src / 'motion_link.h', [('void invalidate();', 'void invalidate();\nvoid noteRailMinimum(int adc);')])
    edit(src / 'gate.h', [
        ('bool softStand = false;', 'bool softStand = false;\n    bool prepareSearch = false;'),
        ('softStand = false;\n            outcome', 'softStand = false;\n            prepareSearch = false;\n            outcome'),
        ('op == 4 && phase == rest', '(op == 4 || op == 15) && phase == rest'),
        ('samples = 0;\n            enter(leveling, t);', 'samples = 0;\n            prepareSearch = op == 15;\n            enter(leveling, t);'),
    ])
    edit(src / 'motion_link.cpp', [
        ('void invalidate() {', """void noteRailMinimum(int adc) {
    portENTER_CRITICAL(&lock);
    if (adc >= 0 && adc < latest.minimum) latest.minimum = uint16_t(adc);
    portEXIT_CRITICAL(&lock);
}
void invalidate() {"""),
        ('gate.observe(now, latest.imu.flags == 0);', '''// Linear acceleration during the soft rise is not a stationary gravity reading.
    // Keep the raw reading and its flags for diagnosis. A gait still requires a clean sample.
    const bool rising = gate.softStand && (prior == standing || prior == ready);
    const bool riseAcceleration = rising && latest.imu.flags == acceleration &&
        latest.imu.gravity != UINT16_MAX &&
        gravity2 >= 4.905f * 4.905f && gravity2 <= 19.62f * 19.62f;
    gate.observe(now, latest.imu.flags == 0 || riseAcceleration);'''),
        ('bool allowed = t - now < freshMs && gate.submit(op, t);', '''const bool manualPulse = op >= 7 && op <= 10;
    const bool allowed = t - now < freshMs && (!manualPulse || latest.imu.flags == 0) &&
                         gate.submit(op, t);'''),
        ('if (gate.epoch == epoch)\n        gate.targetConfirmed(now);',
         'if (gate.epoch == epoch && latest.imu.flags == 0)\n        gate.targetConfirmed(now);'),
        ('if (needsTarget(gate.gait) && (gate.phase == waitingTarget || gate.phase == pulse))',
         'if ((gate.prepareSearch && gate.phase >= leveling && gate.phase <= ready) ||\n        (needsTarget(gate.gait) && (gate.phase == waitingTarget || gate.phase == pulse)))'),
        ('if (allowed && (op == 3 || needsTarget(op)))','if (allowed && (op == 3 || (needsTarget(op) && !gate.prepareSearch)))'),
    ])
    edit(src / 'hooks.h', [
        ('#include "motion_link.h"', '#include "motion_link.h"\n#include "demo_rail.h"'),
        ('const int adc = analogRead(VOLTAGE);', """const int first = analogRead(VOLTAGE);
    if (!railOK(first, lowBatteryQ)) noteRailMinimum(first);
    const int adc = confirmRailSample(first, lowBatteryQ,
        []() { return analogRead(VOLTAGE); }, []() { delayMicroseconds(1000); });"""),
        ('if (gate.phase == waitingTarget) {\n        if (!scanOwned) {',
         '''const bool prepare = gate.prepareSearch && gate.phase >= leveling && gate.phase <= ready;
    if (prepare || gate.phase == waitingTarget) {
        if (!scanOwned) {'''),
        ('        if (gate.gait == 14 ? flynose::searchEligible() : flynose::trailEligible())\n            ackTarget(epoch);\n        return true;',
         '''        if (gate.phase == waitingTarget) {
            if (gate.gait == 14 ? flynose::searchEligible() : flynose::trailEligible())
                ackTarget(epoch);
            return true;
        }''')
    ])
    edit(src / 'transport.cpp', [
        ('op <= 14','op <= 15'),
        ('        connection = p->connect.conn_id;', '''        { esp_ble_conn_update_params_t link{};
        memcpy(link.bda, p->connect.remote_bda, sizeof(link.bda));
        link.min_int = 12; link.max_int = 16; link.latency = 0; link.timeout = 400;
        esp_ble_gap_update_conn_params(&link); }
        connection = p->connect.conn_id;''')
    ])

if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('opencat', type=Path)
    parser.add_argument('destination', type=Path)
    parser.add_argument('--key', required=True, type=Path)
    parser.add_argument('--target', default='707832c4-b2f2-4f2b-86c6-2a4950960bc3')
    parser.add_argument('--second', default='99967528-0625-472c-8271-6963cb45c351')
    args = parser.parse_args()
    stage(args.opencat, args.destination, args.target, args.second, args.key)
    configure(args.destination / 'src')
