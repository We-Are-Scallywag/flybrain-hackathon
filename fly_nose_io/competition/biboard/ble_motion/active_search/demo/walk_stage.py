"""Stage the full-cycle demo search on the pinned Bittle X firmware."""
import argparse
import shutil
from pathlib import Path

from .stage import configure
from ..stage import edit, stage

HERE = Path(__file__).resolve().parent


def configure_walk(src):
    configure(src)
    shutil.copyfile(HERE / "walk_evidence.h", src / "module/walk_evidence.h")
    shutil.copyfile(HERE / "walk_profile.h", src / "gait.inc")
    edit(src / "plan.h", [
        ("moveMs = 320", "moveMs = 1500"),
        ("budget, invalid };", "budget, invalid, near };"),
    ])
    edit(src / "module/trail.h", [("    void push(unsigned role", """    bool hasFreshPair(int64_t now) const { return fresh(now); }
    void push(unsigned role""")])
    edit(src / "module/fly_nose.h", [("bool searchEligible();", """bool searchEligible();
bool searchContinuing();
bool searchNear();""")])
    edit(src / "module/fly_nose.cpp", [
        ('#include "contact.h"', '#include "contact.h"\n#include "walk_evidence.h"'),
        ('FreshPair recent;', 'FreshPair recent;\nWalkEvidence walkEvidence;'),
        ('            followGate.observe', '            walkEvidence.observe(window, d, epoch);\n            followGate.observe'),
        ('bool searchEligible() {', 'bool searchContinuing() {'),
        ('gate.searchEligible(now) && recent.eligible(now)', 'gate.running(now) && walkEvidence.current(now) && recent.hasFreshPair(now)'),
        ('bool trailEligible() {', '''bool searchEligible() { return searchContinuing(); }
bool searchNear() {
    portENTER_CRITICAL(&mux);
    const auto now = nowMs();
    const bool near = gate.running(now) && walkEvidence.current(now) &&
                      walkEvidence.nearWindows >= 2 && recent.hasFreshPair(now);
    portEXIT_CRITICAL(&mux);
    return near;
}
bool trailEligible() {''')
    ])
    edit(src / "motion_link.h", [('void searchStanding(', '''void recordForwardFrame(uint32_t epoch);
void finishNear(uint32_t epoch);
void searchStanding(''')])
    edit(src / "link.inc", [
        ('static active_search::Plan search;', '''static active_search::Plan search;
static uint16_t forwardFrames;
void recordForwardFrame(uint32_t epoch) {
    portENTER_CRITICAL(&lock);
    if (epoch == searchOwner && gate.epoch == epoch && forwardFrames < UINT16_MAX) ++forwardFrames;
    portEXIT_CRITICAL(&lock);
}
void finishNear(uint32_t epoch) {
    portENTER_CRITICAL(&lock);
    if (gate.epoch == epoch && searchOwner == epoch && gate.phase == pulse) {
        search.step = active_search::done;
        search.reason = active_search::near;
        gate.enter(done, millis());
        gate.outcome = pulse_complete;
    }
    portEXIT_CRITICAL(&lock);
}'''),
        ('static active_search::Plan search;', 'static uint32_t searchOwner = 0;\nstatic active_search::Plan search;'),
        ('}\nstatic uint32_t searchOwner = 0;', '}'),
        ('out[0] = 1; out[1] = search.step;', '''out[17] = uint8_t(forwardFrames); out[18] = uint8_t(forwardFrames >> 8);
    out[0] = 2; out[1] = search.step;'''),
    ])
    edit(src / "motion_link.cpp", [
        ('search = active_search::Plan{};', 'search = active_search::Plan{};\n        forwardFrames = 0;'),
        ('const bool rising = gate.softStand && (prior == standing || prior == ready);',
         '''const bool gaitMotion = prior == pulse && gate.gait == 14 && gate.epoch == searchOwner &&
        (search.moving() || search.step == active_search::restore);
    const bool rising = (gate.softStand && (prior == standing || prior == ready)) || gaitMotion;'''),
    ])
    edit(src / "transport.cpp", [
        ('VALUE(searchUuid,ESP_GATT_PERM_READ,17)', 'VALUE(searchUuid,ESP_GATT_PERM_READ,19)'),
        ('encodeSearch(rsp.attr_value.value); rsp.attr_value.len = 17;', 'encodeSearch(rsp.attr_value.value); rsp.attr_value.len = 19;')
    ])
    edit(src / "gait.inc", [('    const uint32_t now = millis();', '''    if (flynose::searchNear()) {
        finishNear(epoch);
        return true;
    }
    const uint32_t now = millis();''')])


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('opencat', type=Path)
    parser.add_argument('destination', type=Path)
    parser.add_argument('--key', type=Path, required=True)
    parser.add_argument('--target', default='707832c4-b2f2-4f2b-86c6-2a4950960bc3')
    parser.add_argument('--second', default='99967528-0625-472c-8271-6963cb45c351')
    args = parser.parse_args()
    stage(args.opencat, args.destination, args.target, args.second, args.key)
    configure_walk(args.destination / 'src')
