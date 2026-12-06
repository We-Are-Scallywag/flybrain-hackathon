"""Static checks of the Xcode project and app sources that do not need Xcode.

    python3 fly_nose_io/iphone/tests/check_project.py

Parses project.pbxproj, checks every object reference, source membership and the shared
circuit resource reference, and scans the Swift sources for storage, logging or network APIs.
It does not compile anything.
"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PBX = ROOT / "FlyNose.xcodeproj" / "project.pbxproj"
TOKEN = re.compile(r'\s*(?://[^\n]*|/\*.*?\*/|"((?:[^"\\]|\\.)*)"|([A-Za-z0-9_./$\-+]+)|([{}()=;,]))', re.S)


def tokens(text):
    pos = 0
    text = text.split("\n", 1)[1]  # skip the !$*UTF8*$! header
    while pos < len(text):
        m = TOKEN.match(text, pos)
        if not m:
            if text[pos:].strip():
                raise SyntaxError(f"bad pbxproj text near {text[pos:pos + 40]!r}")
            return
        pos = m.end()
        if m.group(1) is not None:
            yield ("str", m.group(1))
        elif m.group(2) is not None:
            yield ("str", m.group(2))
        elif m.group(3) is not None:
            yield ("sym", m.group(3))


def parse(stream):
    kind, value = next(stream)
    if (kind, value) == ("sym", "{"):
        out = {}
        while True:
            kind, key = next(stream)
            if (kind, key) == ("sym", "}"):
                return out
            if key in out:
                raise SyntaxError(f"duplicate key {key}")
            assert next(stream) == ("sym", "="), key
            out[key] = parse(stream)
            assert next(stream) == ("sym", ";"), key
    if (kind, value) == ("sym", "("):
        items = []
        while True:
            item = parse(stream)
            if item == ")":
                return items
            items.append(item)
            sep = next(stream)
            if sep == ("sym", ")"):
                return items
            assert sep == ("sym", ","), sep
    if (kind, value) == ("sym", ")"):
        return ")"
    return value


def main():
    failures = []
    check = lambda ok, what: ok or failures.append(what)
    project = parse(tokens(PBX.read_text()))
    objects = project["objects"]
    ids = set(objects)

    def refs(value):
        if isinstance(value, dict):
            for v in value.values():
                yield from refs(v)
        elif isinstance(value, list):
            for v in value:
                yield from refs(v)
        elif isinstance(value, str) and re.fullmatch(r"F1[0-9A-F]{22}", value):
            yield value

    for oid, obj in objects.items():
        for r in refs(obj):
            check(r in ids, f"{oid} references missing {r}")
    check(project["rootObject"] in ids, "root object")

    by_isa = lambda isa: {k: v for k, v in objects.items() if v["isa"] == isa}
    (target,) = by_isa("PBXNativeTarget").values()
    phases = {objects[p]["isa"]: objects[p] for p in target["buildPhases"]}
    check(set(phases) == {"PBXSourcesBuildPhase", "PBXResourcesBuildPhase"}, f"phases {set(phases)}")
    built = lambda phase: [objects[objects[b]["fileRef"]] for b in phase["files"]]

    swift_on_disk = sorted(p.name for p in (ROOT / "FlyNose").glob("*.swift"))
    swift_built = sorted(f["path"] for f in built(phases["PBXSourcesBuildPhase"]))
    check(swift_built == swift_on_disk, f"sources {swift_built} vs disk {swift_on_disk}")
    groups = by_isa("PBXGroup")
    app_group = next(g for g in groups.values() if g.get("path") == "FlyNose")
    check(sorted(objects[c]["path"] for c in app_group["children"]) == swift_on_disk, "FlyNose group membership")

    resources = built(phases["PBXResourcesBuildPhase"])
    check(len(resources) == 1, "exactly one bundled resource")
    html_ref = resources[0]
    check(html_ref["sourceTree"] == "SOURCE_ROOT", "resource is relative to the project directory")
    html = (ROOT / html_ref["path"]).resolve()
    check(html == (ROOT.parents[1] / "docs/research/fly-nose-phone/fly-nose-phone.html").resolve(), f"resource path {html}")
    check(html.is_file() and 'id="pack">' in html.read_text(), "shared circuit page exists with its payload")
    check(not any("tests" in str(o.get("path", "")) for o in objects.values()), "tests stay out of the target")

    config = (ROOT / "App.xcconfig").read_text()
    check("NSBluetoothAlwaysUsageDescription" in config, "Bluetooth usage text")
    check("INFOPLIST_FILE = Info.plist" in config, "Info.plist is merged into the generated plist")
    modes = re.search(r"<key>UIBackgroundModes</key>\s*<array>(.*?)</array>", (ROOT / "Info.plist").read_text(), re.S)
    check(modes is not None and sorted(re.findall(r"<string>(.*?)</string>", modes.group(1)))
          == ["bluetooth-central", "bluetooth-peripheral"], "background modes are the two Bluetooth modes only")

    forbidden = re.compile(r"URLSession|import Network|NSLog|os_log|Logger\(|\bprint\(|@AppStorage|"
                           r"write\(to|FileManager|CBCentralManagerOptionRestoreIdentifierKey|retrieveP")
    for path in (ROOT / "FlyNose").glob("*.swift"):
        text = path.read_text()
        hit = forbidden.search(text)
        check(hit is None, f"{path.name} uses {hit and hit.group(0)}")
        # The advertiser stores its service UUID and nothing else; no other source stores anything.
        stores = len(re.findall(r"UserDefaults", text))
        check(stores == (2 if path.name == "Advertiser.swift" else 0), f"{path.name} uses UserDefaults {stores} times")
        stripped = re.sub(r'"(?:[^"\\\n]|\\.)*"|//[^\n]*', "", text)
        for a, b in ("{}", "()", "[]"):
            check(stripped.count(a) == stripped.count(b), f"{path.name} unbalanced {a}{b}")
    sniffer = (ROOT / "FlyNose" / "Sniffer.swift").read_text()
    check("CBPeripheral]" not in sniffer and "peripherals" not in sniffer.lower().replace("scanforperipherals", ""),
          "scanner keeps no peripheral collection")

    for f in failures:
        print("FAIL", f)
    print(f"{len(objects)} project objects, {len(swift_built)} Swift sources, resource {html_ref['path']}; failures: {len(failures)}")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
