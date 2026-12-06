"""Add volatile UUID enrollment to a staged Fly Nose GATT build before compilation."""
import argparse
from pathlib import Path
import shutil


HERE = Path(__file__).resolve().parent


def once(content, anchor, replacement):
    if content.count(anchor) != 1:
        raise ValueError(f"unsupported staged GATT version at {anchor!r}")
    return content.replace(anchor, replacement)


def apply(destination):
    src = destination / "src"
    transport = src / "transport.cpp"
    t = transport.read_text()
    t = once(t, '#include "transport.h"', '''#include "pair.h"
namespace flynose { bool installPair(const scentpair::Pair&); }
#include "transport.h"''')
    t = once(t, 'powerVal, attrCount', 'powerVal, pairDecl, pairVal, attrCount')
    t = once(t, 'powerUuid[] = FN_UUID(4);', 'powerUuid[] = FN_UUID(4), pairUuid[] = FN_UUID(5);')
    t = once(t, 'VALUE(powerUuid,ESP_GATT_PERM_READ,12)', '''VALUE(powerUuid,ESP_GATT_PERM_READ,12),
    DECL(writeProp), VALUE(pairUuid,ESP_GATT_PERM_WRITE,17)''')
    t = once(t, 'esp_gatt_status_t writeCommand(', '#include "attribute.inc"\n\nesp_gatt_status_t writeCommand(')
    t = once(t, '        connection = p->connect.conn_id;', '        stagedPair.reset();\n        connection = p->connect.conn_id;')
    t = once(t, '            connection = 0xffff;', '            stagedPair.reset();\n            connection = 0xffff;')
    t = once(t, '    authenticated = true;\n    return ESP_GATT_OK;',
             '    stagedPair.reset();\n    authenticated = true;\n    return ESP_GATT_OK;')
    t = once(t, '        if (w.handle != handles[commandVal]) break;\n        auto result = writeCommand(w);',
             '''        if (w.handle != handles[commandVal] && w.handle != handles[pairVal]) break;
        auto result = w.handle == handles[pairVal] ? writeEnrollment(w) : writeCommand(w);''')
    scanner = src / "module/fly_nose.cpp"
    s = once(scanner.read_text(), '#include "session.h"', '#include "session.h"\n#include "pair.h"')
    s = once(s, 'Selector ids[2];', 'Selector ids[2];\nscentpair::Registry registry;')
    s = once(s, 'auto d = model.evaluate(window, enrollment::targetChannels, enrollment::decoyChannels);',
             '''const auto *pair = registry.active();
        auto d = model.evaluate(window, pair ? pair->channels[0] : enrollment::targetChannels,
                                pair ? pair->channels[1] : enrollment::decoyChannels);''')
    s = once(s, '    if (!model) fail("model_alloc");', '''    const auto *pair = registry.active();
    if (!model) fail("model_alloc");''')
    for i, role in enumerate(("target", "decoy")):
        s = once(s, f'parse_selector(enrollment::{role}, ids[{i}])',
                 f'parse_selector(pair ? pair->uuid[{i}] : enrollment::{role}, ids[{i}])')
    s = once(s, 'bool arm() {', '''bool installPair(const scentpair::Pair& pair) {
    portENTER_CRITICAL(&mux);
    const bool accepted = registry.install(pair);
    portEXIT_CRITICAL(&mux);
    return accepted;
}

bool arm() {''')
    s = once(s, '    bool ok = gate.arm(nowMs());', '    bool ok = gate.arm(nowMs());\n    if (ok) registry.freeze();')
    for f in ("pair.h", "attribute.inc"):
        shutil.copyfile(HERE / f, src / f)
    transport.write_text(t)
    scanner.write_text(s)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("staged_firmware", type=Path)
    apply(parser.parse_args().staged_firmware)
