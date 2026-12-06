"""Build input for the optional authenticated restrained-motion profile. No serial access."""
import argparse
from pathlib import Path
import shutil

from ..ble_control.stage import replace, stage as stage_wireless

HERE = Path(__file__).resolve().parent


def stage(opencat, destination, target, second, key_path):
    stage_wireless(opencat, destination, target, second, key_path)
    src = destination / "src"
    for name in ("gate.h", "motion_link.h", "motion_link.cpp", "hooks.h"):
        shutil.copyfile(HERE / name, src / name)
    config = destination / "platformio.ini"
    config.write_text(replace(config.read_text(), "build_flags =\n",
                              "build_flags =\n    -DFLYNOSE_BLE_MOTION\n"))
    sketch = src / "main.cpp"
    code = replace(sketch.read_text(), '#include "wireless_hooks.h"',
                   '#include "wireless_hooks.h"\n#include "hooks.h"')
    code = replace(code, '#include "stock/OpenCat.h"', 'static bool motionStockRest = false;\n#include "stock/OpenCat.h"')
    code = replace(code, "static bool flyBench = false;", "static bool flyBench = true;")
    code = replace(code, "  dealWithExceptions();", "  if (!flyBench) dealWithExceptions();")
    stock_header = src / "stock/OpenCat.h"
    stock_code = replace(stock_header.read_text(), "  initModuleManager();",
                         "  // Restrained BLE profile leaves optional voice/touch/demo modules inactive.")
    stock_header.write_text(replace(stock_code,
        '  if (!moduleDemoQ && updateGyroQ)\n    tQueue->addTask((imuException) ? T_SERVO_CALIBRATE : T_REST, "");',
        '  tQueue->addTask(T_REST, "");'))
    reaction = src / "stock/reaction.h"
    stock = replace(reaction.read_text(), "  if (newCmdIdx) {", "  if (newCmdIdx) {\n    motionStockRest = false;")
    reaction.write_text(replace(stock, "            shutServos();\n            manualHeadQ = false;",
                                "            shutServos();\n            motionStockRest = true;\n            manualHeadQ = false;"))
    sketch.write_text(replace(code, "  wirelessTick();",
                              "  if (wirelessMotionTick()) { delay(1); return; }\n  wirelessTick();"))
    level = src / "level.h"
    code = replace(level.read_text(), "#include <Arduino.h>", '#include <Arduino.h>\n#include "motion_link.h"')
    code = replace(code, "    portENTER_CRITICAL(&lock);\n    const float gravity2 =",
                   "    const float gravity2 =")
    code = replace(code, "    const uint32_t prior = lastFresh;", """    motionlink::observe(ms, !exception && isfinite(pitch) && isfinite(roll) &&
                        fabsf(pitch) <= 15 && fabsf(roll) <= 15 &&
                        gravity2 >= 7.5f*7.5f && gravity2 <= 12.5f*12.5f);
    portENTER_CRITICAL(&lock);
    const uint32_t prior = lastFresh;""")
    level.write_text(code)
    imu = src / "stock" / "imu.h"
    imu.write_text(replace(imu.read_text(), "|| levelcheck::active()", "|| levelcheck::active() || motionlink::owns()"))
    transport = (src / "transport.cpp").read_text()
    if "motionlink::submit(" not in transport or "motionlink::invalidate()" not in transport:
        raise ValueError("base wireless transport lacks authenticated motion integration")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("opencat", type=Path)
    p.add_argument("destination", type=Path)
    p.add_argument("--key", required=True, type=Path)
    p.add_argument("--target", default="707832c4-b2f2-4f2b-86c6-2a4950960bc3")
    p.add_argument("--second", default="99967528-0625-472c-8271-6963cb45c351")
    args = p.parse_args()
    stage(args.opencat, args.destination, args.target, args.second, args.key)
