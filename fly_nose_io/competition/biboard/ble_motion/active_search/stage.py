"""Stage an explicitly selected onboard RSSI active-search image. No device access."""
import argparse
from pathlib import Path
import shutil

from ...ble_control.stage import replace
from ..v2.stage import stage as stage_v2

HERE = Path(__file__).resolve().parent

def edit(path, changes):
    text = path.read_text()
    for anchor, replacement in changes:
        text = replace(text,anchor,replacement)
    path.write_text(text)

def stage(opencat, destination, target, second, key):
    stage_v2(opencat,destination,target,second,key)
    src = destination/"src"
    for name in ("plan.h","link.inc","gait.inc"):
        shutil.copyfile(HERE/name, src/name)
    edit(src/"gate.h", [
        ("return op == 11 || op == 12;", "return op == 11 || op == 12 || op == 14;"),
        ("(op == 12 && softStand)", "((op == 12 || op == 14) && softStand)"),
        ("phase == pulse && t - phaseAt >=", "phase == pulse && gait != 14 && t - phaseAt >="),
    ])
    edit(src/"motion_link.h", [('#include "diagnostic.h"', '#include "diagnostic.h"\n#include "plan.h"'),
        ("namespace motionlink {", """namespace motionlink {
void searchPacket(uint32_t measured, unsigned role, int rssi);
active_search::Step searchStep(uint32_t epoch);
void searchStanding(uint32_t epoch);
void encodeSearch(uint8_t *out);""")])
    edit(src/"motion_link.cpp", [('void encodeTrip(', '#include "link.inc"\nvoid encodeTrip('),
        ('        firstTrip = Trip{};', '        firstTrip = Trip{};\n        search = active_search::Plan{};')])
    edit(src/"hooks.h", [('        if (flynose::trailEligible())', '        if (gate.gait == 14 ? flynose::searchEligible() : flynose::trailEligible())'),
        ('static bool wirelessMotionTick()', '#include "gait.inc"\nstatic bool wirelessMotionTick()'),
         ('    if (gate.phase != standing && gate.phase != pulse)', '''    if (gate.phase == pulse && gate.gait == 14) {
        searchGaitTick(epoch, scanOwned, powered);
        auto after = snapshot();
        if (powered && (!after.working() || after.epoch != epoch)) { shutServos(); powered = false; }
        return true;
    }
    if (gate.phase != standing && gate.phase != pulse)''')])
    edit(src/"module/gate.h", [("    bool trailEligible(int64_t now) const {", """    // A window is accepted only if it arrives before end + intervalMs. The next
    // adjacent result must therefore arrive before this window's end + 2*intervalMs.
    // validUntil already uses that capture-time bound. A bad/new window clears the pair.
    bool searchEligible(int64_t now) const {
        return running(now) && pairedWindows >= 2 && now < validUntil;
    }
    bool trailEligible(int64_t now) const {""")])
    edit(src/"module/fly_nose.h", [("bool trailEligible();", "bool searchEligible();\nbool trailEligible();")])
    edit(src/"module/fly_nose.cpp", [('#include "transport.h"', '#include "transport.h"\n#include "motion_link.h"'),
        ("bool trailEligible() {", """bool searchEligible() {
    portENTER_CRITICAL(&mux);
    const auto now = nowMs();
    const bool ok = gate.searchEligible(now) && recent.eligible(now);
    portEXIT_CRITICAL(&mux);
    return ok;
}

bool trailEligible() {"""),
        ("    } else if (event == ESP_GAP_BLE_SCAN_STOP_COMPLETE_EVT)", """        motionlink::searchPacket(millis(), unsigned(role), r.rssi);
    } else if (event == ESP_GAP_BLE_SCAN_STOP_COMPLETE_EVT)""")])
    edit(src/"transport.cpp", [
        ("op >= 3 && op <= 13", "op >= 3 && op <= 14"),
        ("imuVal, attrCount", "imuVal, searchDecl, searchVal, attrCount"),
        ("imuUuid[] = FN_UUID(7);", "imuUuid[] = FN_UUID(7), searchUuid[] = FN_UUID(8);"),
        ("VALUE(imuUuid,ESP_GATT_PERM_READ,20)", """VALUE(imuUuid,ESP_GATT_PERM_READ,20),
    DECL(readProp), VALUE(searchUuid,ESP_GATT_PERM_READ,17)"""),
        ("r.handle != handles[imuVal]) break;", "r.handle != handles[imuVal] && r.handle != handles[searchVal]) break;"),
        ("} else if (r.handle == handles[tripVal] ||", """} else if (r.handle == handles[searchVal]) {
            if (!authenticated) result = ESP_GATT_INSUF_AUTHORIZATION;
            else { motionlink::encodeSearch(rsp.attr_value.value); rsp.attr_value.len = 17; }
        } else if (r.handle == handles[tripVal] ||""")
    ])

if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("opencat",type=Path)
    p.add_argument("destination",type=Path)
    p.add_argument("--key",type=Path,required=True)
    p.add_argument("--target",default="707832c4-b2f2-4f2b-86c6-2a4950960bc3")
    p.add_argument("--second",default="99967528-0625-472c-8271-6963cb45c351")
    a = p.parse_args()
    stage(a.opencat,a.destination,a.target,a.second,a.key)
