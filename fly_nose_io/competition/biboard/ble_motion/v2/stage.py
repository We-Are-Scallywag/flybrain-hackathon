"""Stage the optional v2 stand, target walk and diagnostic attributes without opening a device."""

import argparse
from pathlib import Path
import shutil

from ...ble_control.stage import replace
from ...ble_enrollment.overlay import apply as enroll
from ..stage import stage as stage_v1

HERE = Path(__file__).resolve().parent


def stage(opencat, destination, target, second, key_path):
    stage_v1(opencat, destination, target, second, key_path)
    src = destination / "src"
    for name in (
        "gate.h",
        "diagnostic.h",
        "motion_link.h",
        "motion_link.cpp",
        "hooks.h",
    ):
        shutil.copyfile(HERE / name, src / name)
    level = src / "level.h"
    level.write_text(
        replace(
            level.read_text(),
            """    motionlink::observe(ms, !exception && isfinite(pitch) && isfinite(roll) &&
                        fabsf(pitch) <= 15 && fabsf(roll) <= 15 &&
                        gravity2 >= 7.5f*7.5f && gravity2 <= 12.5f*12.5f);""",
            "    motionlink::observe(ms, pitch, roll, gravity2, exception);",
        )
    )
    enroll(destination)
    transport = src / "transport.cpp"
    code = replace(transport.read_text(), "op >= 3 && op <= 11", "op >= 3 && op <= 13")
    code = replace(
        code,
        "pairVal, attrCount",
        "pairVal, tripDecl, tripVal, imuDecl, imuVal, attrCount",
    )
    code = replace(
        code,
        "pairUuid[] = FN_UUID(5);",
        "pairUuid[] = FN_UUID(5), tripUuid[] = FN_UUID(6), imuUuid[] = FN_UUID(7);",
    )
    code = replace(
        code,
        "VALUE(pairUuid,ESP_GATT_PERM_WRITE,17)",
        """VALUE(pairUuid,ESP_GATT_PERM_WRITE,17),
    DECL(readProp), VALUE(tripUuid,ESP_GATT_PERM_READ,20),
    DECL(readProp), VALUE(imuUuid,ESP_GATT_PERM_READ,20)""",
    )
    code = replace(
        code,
        "r.handle != handles[powerVal]) break;",
        "r.handle != handles[powerVal] && r.handle != handles[tripVal] && r.handle != handles[imuVal]) break;",
    )
    code = replace(
        code,
        "} else if (r.handle == handles[powerVal]) {",
        """} else if (r.handle == handles[tripVal] || r.handle == handles[imuVal]) {
            if (!authenticated) result = ESP_GATT_INSUF_AUTHORIZATION;
            else {
                motionlink::encodeTrip(rsp.attr_value.value, r.handle == handles[imuVal]);
                rsp.attr_value.len = 20;
            }
        } else if (r.handle == handles[powerVal]) {""",
    )
    transport.write_text(code)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("opencat", type=Path)
    p.add_argument("destination", type=Path)
    p.add_argument("--key", required=True, type=Path)
    p.add_argument("--target", default="707832c4-b2f2-4f2b-86c6-2a4950960bc3")
    p.add_argument("--second", default="99967528-0625-472c-8271-6963cb45c351")
    args = p.parse_args()
    stage(args.opencat, args.destination, args.target, args.second, args.key)
