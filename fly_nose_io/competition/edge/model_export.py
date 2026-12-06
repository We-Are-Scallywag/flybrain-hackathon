"""Emit constant C++ tables from the exact phone export and two explicit enrollments."""

import base64
import hashlib
import json
import re
import statistics
import struct
import uuid
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
HTML = ROOT / "docs/research/fly-nose-phone/fly-nose-phone.html"
GOLDENS = ROOT / "fly_nose_io/iphone/tests/live_vectors.json"
PACK = "9596f0404a6b78f2d0e4b749bf3c67ecfaa30af256e995c9d850637cc53fdf23"
FIXTURE_PAIR = (
    "00000000-0000-4000-8000-000000000001",
    "00000000-0000-4000-8000-000000000002",
)


def payload():
    match = re.search(r'id="pack">(.*?)</script>', HTML.read_text(), re.DOTALL)
    data = json.loads(match.group(1))
    if data["pack_sha256"] != PACK or (data["n"], data["edges"], data["steps"]) != (
        4337,
        46665,
        16,
    ):
        raise ValueError("changed model export; recheck native and embedded capacity")
    numerical = {
        k: v for k, v in data.items() if k not in ("windows", "channels", "pack_sha256")
    }
    encoded = json.dumps(numerical, sort_keys=True, separators=(",", ":")).encode()
    if (
        hashlib.sha256(encoded).hexdigest()
        != "0ae5d44b70120c086641c99b7e476751b1e9fff4693907c95076004aa833d6e6"
    ):
        raise ValueError("exported sparse arrays or numerical parameters changed")
    return data


def channels(session, n=53):
    if str(uuid.UUID(session)) != session or uuid.UUID(session).int == 0:
        raise ValueError("supply a nonzero lowercase hyphenated session UUID")
    digest = hashlib.sha256(("uuid:" + session).encode()).digest()
    result = []
    for i in range(0, len(digest), 2):
        glom = int.from_bytes(digest[i : i + 2], "big") % n
        if glom not in result:
            result.append(glom)
        if len(result) == 3:
            return result
    raise ValueError("digest exhausted")


def generate(out, pair):
    if None in pair or len(set(pair)) != 2:
        raise ValueError(
            "set different FLYNOSE_TARGET_UUID and FLYNOSE_DECOY_UUID before building xiao"
        )
    out.mkdir(parents=True, exist_ok=True)
    data = payload()
    table = ["#pragma once", "#include <stdint.h>", "namespace weights {"]

    def array(name, ctype, values):
        def literal(value):
            if isinstance(value, float):
                text = format(value, ".9g")
                if "." not in text and "e" not in text:
                    text += ".0"
                return text + "f"
            return str(value)

        table.append(f"constexpr {ctype} {name}[] = {{")
        for i in range(0, len(values), 20):
            table.append(",".join(map(literal, values[i : i + 20])) + ",")
        table.append("};")

    for name, ctype, code in [
        ("offset", "uint32_t", "I"),
        ("pre", "uint16_t", "H"),
        ("weight", "float", "f"),
        ("gain", "float", "f"),
        ("theta", "float", "f"),
        ("kcWeight", "float", "f"),
        ("ornGlom", "int16_t", "h"),
    ]:
        raw = base64.b64decode(data[name], validate=True)
        values = [v[0] for v in struct.iter_unpack("<" + code, raw)]
        array(name, ctype, values)
    for name in ("KC", "PN", "ORN"):
        array(name, "uint16_t", data["idx"][name])
    for name in ("pnRef", "leak", "maxRate", "maxNorm"):
        table.append(f"constexpr double {name} = {data[name]!r};")
    for name in ("n", "steps"):
        table.append(f"constexpr unsigned {name} = {data[name]};")
    windows = data["windows"]
    array(
        "referenceBits",
        "uint8_t",
        [b for w in windows for b in base64.b64decode(w["kcBits"], validate=True)],
    )
    array(
        "referenceMedian",
        "float",
        [float(statistics.median(w["rssi"])) if w["rssi"] else 0.0 for w in windows],
    )
    array("referencePresent", "bool", [int(bool(w["rssi"])) for w in windows])
    array(
        "referenceChannels",
        "uint8_t",
        [ch for w in windows for ch in data["channels"].get(w["session"], [0, 1, 2])],
    )
    array("referenceScore", "float", [float(w["score"]) for w in windows])
    table.append("}\n")
    ids = ["#pragma once", "#include <stdint.h>", "namespace enrollment {"]
    for role, session in zip(("target", "decoy"), pair, strict=True):
        ch = channels(session)
        ids.extend(
            [
                f'constexpr char {role}[] = "{session}";',
                f"constexpr uint8_t {role}Channels[3] = {{{','.join(map(str, ch))}}};",
            ]
        )
    ids.append("}\n")
    for file, lines in (("model.h", table), ("session.h", ids)):
        p = out / file
        content = "\n".join(lines)
        if not p.exists() or p.read_text() != content:
            p.write_text(content)
