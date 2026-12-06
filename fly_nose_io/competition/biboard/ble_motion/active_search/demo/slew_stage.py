"""Stage an experimental forward gait that enters the stock walk one joint at a time."""
import argparse
import shutil
from pathlib import Path

from .walk_stage import HERE, configure_walk
from ..stage import edit, stage


def configure_slew(src):
    configure_walk(src)
    shutil.copyfile(HERE / "entry_slew.h", src / "entry_slew.h")
    edit(src / "gait.inc", [
        ("// Included as gait.inc", '#include "entry_slew.h"\n// Included as gait.inc'),
        ("    static unsigned frame;", "    static unsigned frame;\n    static EntrySlew entry;"),
        ("        previous = step;", """        previous = step;
        if (step == forward) {
            entry.begin(pgm_read_byte(wkF), [](unsigned j) { return currentAng[8+j]; },
                [](unsigned f, unsigned j) { return int8_t(pgm_read_byte(wkF + 4 + 8*f + j)); });
        }"""),
        ("} else if (now - frameAt < frameMs)", "} else if (!(step == forward && entry.active) && now - frameAt < frameMs)"),
        ("    frameAt = now;", """    if (step == forward && entry.active) {
        const auto result = entry.tick(now, [](unsigned j) { return currentAng[8+j]; },
            [&]() {
                if (!motionInputs(epoch, false)) return false;
                if (!flynose::searchContinuing()) { abort(epoch, radio); return false; }
                if (flynose::searchNear()) { finishNear(epoch); return false; }
                return searchStep(epoch) == forward;
            },
            [&](unsigned j, int angle) {
                powered = true;
                calibratedPWM(8+j, angle);
                recordEntryWrite(epoch);
                return millis();
            });
        if (result == EntryResult::reached) {
            // The ramp has reached this pose. Play its successor on the next tick.
            frame = (entry.frame + 1) % pgm_read_byte(wkF);
            frameAt = millis();
        }
        return true;
    }
    frameAt = now;""")
    ])
    edit(src / "plan.h", [
        ("if (moving() && age >= moveMs)", "if (moving() && age >= (step == forward ? moveMs + 500 : moveMs))")
    ])
    edit(src / "motion_link.h", [("void recordForwardFrame(", "void recordEntryWrite(uint32_t epoch);\nvoid recordForwardFrame(")])
    edit(src / "link.inc", [
        ("static uint16_t forwardFrames;", """static uint16_t forwardFrames;
static uint8_t entryWrites;
void recordEntryWrite(uint32_t epoch) {
    portENTER_CRITICAL(&lock);
    if (epoch == searchOwner && gate.epoch == epoch && entryWrites < UINT8_MAX) ++entryWrites;
    portEXIT_CRITICAL(&lock);
}"""),
        ("out[0] = 2;", "out[19] = entryWrites;\n    out[0] = 3;")
    ])
    edit(src / "motion_link.cpp", [("forwardFrames = 0;", "forwardFrames = 0;\n        entryWrites = 0;")])
    edit(src / "transport.cpp", [
        ('VALUE(searchUuid,ESP_GATT_PERM_READ,19)', 'VALUE(searchUuid,ESP_GATT_PERM_READ,20)'),
        ('encodeSearch(rsp.attr_value.value); rsp.attr_value.len = 19;', 'encodeSearch(rsp.attr_value.value); rsp.attr_value.len = 20;')
    ])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("opencat", type=Path)
    parser.add_argument("destination", type=Path)
    parser.add_argument("--key", type=Path, required=True)
    parser.add_argument("--target", default="707832c4-b2f2-4f2b-86c6-2a4950960bc3")
    parser.add_argument("--second", default="99967528-0625-472c-8271-6963cb45c351")
    args = parser.parse_args()
    stage(args.opencat, args.destination, args.target, args.second, args.key)
    configure_slew(args.destination / "src")
