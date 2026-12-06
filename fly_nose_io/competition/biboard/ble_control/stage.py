"""Stage the standalone BLE transport profile without accessing a device."""
import argparse
import os
from pathlib import Path
import secrets
import shutil
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from build import replace, stage as stage_base


def stage(opencat, destination, target, second, key_path):
    # The generated header and application both contain the control key.
    os.umask(0o077)
    if not key_path.exists():
        with key_path.open("xb") as key:
            key.write(secrets.token_bytes(32))
    if key_path.is_symlink() or not key_path.is_file() or key_path.stat().st_mode & 0o077:
        raise ValueError("control key must be a private regular file (mode 0600)")
    key = key_path.read_bytes()
    if len(key) != 32:
        raise ValueError("expected exactly 32 raw key bytes")
    stage_base(opencat, destination, target, second)
    src = destination / "src"
    for name in ("transport.h", "transport.cpp", "protocol.h", "power.h", "wireless_hooks.h"):
        shutil.copyfile(HERE / name, src / name)
    (src / "control_secret.h").write_text("#pragma once\n#include <stdint.h>\nstatic const uint8_t controlSecret[32] = {"
        + ", ".join(map(str, key)) + "};\n")
    sketch = src / "main.cpp"
    code = replace(sketch.read_text(), '#include "robot_hooks.h"',
                   '#include "robot_hooks.h"\n#include "transport.h"\n#include "wireless_hooks.h"')
    code = replace(code, "  initRobot();", '  initRobot();\n  if (!flynose::startControlRadio()) Serial.println("FN GATT startup failed");')
    code = replace(code, "void loop() {", "void loop() {\n  wirelessTick();")
    code = replace(code, "  lowBattery();", "  const int oldUptime = uptime;\n  const uint32_t sampleAt = millis();\n  lowBattery();\n  if (oldUptime != uptime) remote::batteryFlag(lowBatteryQ, sampleAt);")
    sketch.write_text(code)
    scanner = src / "module/fly_nose.cpp"
    code = replace(scanner.read_text(), '#include "fly_nose.h"', '#include "fly_nose.h"\n#include "transport.h"')
    code = replace(code, "    if (!running()) return;", "    remote::gapEvent(event, p);\n    if (!running()) return;")
    code = replace(code, "bool startRadio() {", "bool bootRadio() {")
    code = replace(code, "    static esp_ble_scan_params_t params{};", """    return esp_ble_gap_register_callback(gap) == ESP_OK && remote::startGatt();
}

bool startRadio() {
    if (esp_bluedroid_get_status() != ESP_BLUEDROID_STATUS_ENABLED) return false;
    static esp_ble_scan_params_t params{};""")
    code = replace(code, "    return esp_ble_gap_register_callback(gap) == ESP_OK &&\n           esp_ble_gap_set_scan_params(&params) == ESP_OK;",
                   "    return esp_ble_gap_set_scan_params(&params) == ESP_OK;")
    code = replace(code, '        const char *names[] =', '''        remote::window(window.end, d.counts[0], d.counts[1], d.scores[0], d.scores[1], unsigned(d.selected), d.levels[0], d.levels[1]);
        const char *names[] =''')
    code = replace(code, "    if (started) esp_ble_gap_stop_scanning();", "    remote::finished(why);\n    if (started) esp_ble_gap_stop_scanning();")
    code = replace(code, "bool arm() {", "bool startControlRadio() { return bootRadio(); }\n\nbool arm() {")
    scanner.write_text(code)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("opencat", type=Path)
    parser.add_argument("destination", type=Path)
    parser.add_argument("--key", required=True, type=Path)
    parser.add_argument("--target", default="707832c4-b2f2-4f2b-86c6-2a4950960bc3")
    parser.add_argument("--second", default="99967528-0625-472c-8271-6963cb45c351")
    args = parser.parse_args()
    stage(args.opencat, args.destination, args.target, args.second, args.key)
