"""Stage a date-matched OpenCat + Fly Nose compile in a NEW directory. Never opens a device."""
import argparse
import io
from pathlib import Path
import shutil
import subprocess
import sys
import tarfile

HERE = Path(__file__).resolve().parent
EDGE = HERE.parent / "edge"
IMU_FIX = "397dfa733734b0988d57dd7fadfabc30f0dad0d8"
PIN = "00266bdcf3d65ca61afdf34acfb690bb1e671749"
sys.path.insert(0, str(EDGE))
from model_export import generate


def replace(text, original, revised):
    if text.count(original) != 1:
        raise ValueError(f"unsupported vendor source at {original!r}")
    return text.replace(original, revised)


def stage(checkout, destination, target, second):
    # Read the immutable object, independent of local edits to the vendor checkout.
    data = subprocess.check_output(["git", "-C", checkout, "archive", PIN, "src", "OpenCatEsp32.ino"])
    destination.mkdir(parents=True, exist_ok=False)
    src = destination / "src"
    src.mkdir()
    with tarfile.open(fileobj=io.BytesIO(data)) as archive:
        archive.extractall(src, filter="data")
    stock = src / "stock"
    (src / "src").rename(stock)
    shutil.copy2(HERE / "platformio.ini", destination)
    shutil.copy2(HERE / "robot_hooks.h", src)
    shutil.copy2(HERE / "level.h", src)
    for filename in ("petoi_icm42670p.cpp", "petoi_icm42670p.h"):
        vendor_path = f"src/icm42670/{filename}"
        content = subprocess.check_output(["git", "-C", checkout, "show", f"{IMU_FIX}:{vendor_path}"])
        (stock / "icm42670" / filename).write_bytes(content)
    imu = stock / "imu.h"
    modified = replace(imu.read_text(), "if (updateGyroQ && !(frame % imuSkip))",
                       "if (updateGyroQ && (!(frame % imuSkip) || levelcheck::active()))")
    modified = replace(modified, "      icm.getImuGyro();", """      const auto priorIndex = icm.index;
      icm.getImuGyro();
      levelcheck::fresh = priorIndex != icm.index;""")
    modified = replace(modified, "        icm.a_real[i] *= GRAVITY;\n        xyzReal[i] = icm.a_real[i];",
                       "        xyzReal[i] = icm.a_real[i] * GRAVITY;")
    modified = replace(modified, "icm.a_real[0], icm.a_real[1], icm.a_real[2], icm.ypr",
                       "xyzReal[0], xyzReal[1], xyzReal[2], icm.ypr")
    modified = replace(modified, "      getImuException();", """      getImuException();
      if (icmQ && imuUpdated && levelcheck::fresh)
        levelcheck::record(millis(), ypr[1], ypr[2], xyzReal, imuException);""")
    imu.write_text(modified)
    shutil.copytree(HERE / "module", src / "module", ignore=shutil.ignore_patterns("tests"))
    shutil.copytree(EDGE / "src", src / "competition/edge/src")
    shutil.copytree(EDGE.parents[1] / "scanner/src", src / "scanner/src")
    (src / "competition/edge/src/main.cpp").unlink()
    # A paired physical input exceeded the XIAO's 500 ms deadline on this ESP32.
    # Change only the staged BiBoard copy; leave the shared XIAO implementation intact.
    window = src / "competition/edge/src/window.h"
    window.write_text(replace(window.read_text(), "constexpr unsigned windowMs = 500, capacity = 128;",
                              "constexpr unsigned windowMs = FLYNOSE_DOG_WINDOW_MS, capacity = 256;"))
    for extra in (src / "scanner/src").glob("*.cpp"):
        extra.unlink()
    generate(src, (target, second))

    ino = (src / "OpenCatEsp32.ino").read_text()
    (src / "OpenCatEsp32.ino").unlink()
    for option in ["CAMERA", "QUICK_DEMO"]:
        ino = replace(ino, f"\n#define {option} ", f"\n// #define {option} ")
    # USB output is the measured source of carry-over between full paired
    # windows. Configure the hardware UART TX queue before Serial.begin().
    ino = replace(ino, "  Serial.begin(115200);", "  Serial.setTxBufferSize(4096);\n  Serial.begin(115200);")
    ino = replace(ino, '#include "src/OpenCat.h"', '''#include <Arduino.h>
#include "module/fly_nose.h"
static bool flyUsbCommand(bool usb, char previousToken);
static bool sniffOnly();
static bool flyBench = false;
#include "level.h"
#include "stock/OpenCat.h"
#include "robot_hooks.h"''')
    ino = replace(ino, "void loop() {", "void loop() {\n  if (levelcheck::active()) { levelcheck::tick(); return; }\n  if (sniffOnly()) { sniffTick(); return; }")
    ino = replace(ino, "  reaction();", "  if (levelcheck::active()) { levelcheck::tick(); return; }\n  if (sniffOnly()) { sniffTick(); return; }\n  flyBeforeReaction();\n  reaction();")
    (src / "main.cpp").write_text(ino)
    header = stock / "OpenCat.h"
    defs = header.read_text()
    for macro in ["BT_CLIENT", "BT_SSP", "BT_BLE"]:
        anchor = f"\n#define {macro} "
        if defs.count(anchor) != (2 if macro == "BT_CLIENT" else 1):
            raise ValueError(f"unexpected {macro} flags")
        defs = defs.replace(anchor, f"\n// #define {macro} ")
    defs = replace(defs, '  config.begin("config", false);', '  config.begin("config", true);')
    defs = replace(defs, "  newBoard = newBoardQ();",
                   '  newBoard = newBoardQ();\n  if (newBoard || config.getString("versionDate") != SoftwareVersion || config.getBytesLength("moduleState") != sizeof(moduleActivatedQ)) { Serial.println("FN calibration identity mismatch; halted"); for (;;) delay(1000); }\n  config.end();\n  if (!config.begin("config", false)) { Serial.println("FN config unavailable; halted"); for (;;) delay(1000); }')
    header.write_text(defs)

    motion = stock / "motion.h"
    motion.write_text(replace(motion.read_text(), "while (!Serial.available() && !buffLen)",
                              "while (!Serial.available())"))
    manager = stock / "moduleManager.h"
    text = replace(manager.read_text(), "    token = serialPort->read();",
                   "    const char previousToken = token;\n    token = serialPort->read();")
    text = replace(text, "if (moduleActivatedQ[0] && Serial2.available()) {",
                   "if (!flyBench && moduleActivatedQ[0] && Serial2.available() && !Serial.available()) {")
    text = replace(text, "void readSignal() {",
                   "void readSignal() {\n  if (flyBench) { read_serial(); return; }")
    # Handle a complete typed query after the USB parser has consumed the line.
    text = replace(text, "    // PTH(\"read_serial, cmdLen = \", cmdLen);", '''    if (flyUsbCommand(serialPort == &Serial, previousToken)) {
      token = previousToken;
      lowerToken = tolower(token);
      newCmdIdx = cmdLen = 0;
      newCmd[0] = 0;
    }
    // PTH("read_serial, cmdLen = ", cmdLen);''')
    # Stock code indexes newCmd[-1] on a USB token without a payload.
    text = replace(text, "while (newCmd[cmdLen - 1] != terminator &&",
                   "while ((!cmdLen || newCmd[cmdLen - 1] != terminator) &&")
    text = replace(text, "cmdLen = (newCmd[cmdLen - 1] == terminator) ? cmdLen - 1 : cmdLen;",
                   "if (cmdLen && newCmd[cmdLen - 1] == terminator) cmdLen--;")
    text = replace(text, "  read_serial();  //  newCmdIdx = 2",
                   "  read_serial();  //  newCmdIdx = 2\n  if (sniffOnly() || levelcheck::active()) return;")
    manager.write_text(text)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("opencat", type=Path)
    p.add_argument("destination", type=Path)
    p.add_argument("--target", required=True)
    p.add_argument("--second", required=True)
    args = p.parse_args()
    stage(args.opencat, args.destination, args.target, args.second)
