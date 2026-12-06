"""Build the portable HCI replay from the existing signed, calibrated phone export."""

import json
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
SOURCE = ROOT / "docs/research/fly-nose-phone"
CAPTURE = ROOT / "fly_nose_io/competition/linux_ble/evidence/vhci-target-retired.jsonl"
PACK_HASH = "9596f0404a6b78f2d0e4b749bf3c67ecfaa30af256e995c9d850637cc53fdf23"


def main():
    original = (SOURCE / "fly-nose-phone.html").read_text()
    text = re.search(
        r'<script type="application/json" id="pack">(.*?)</script>', original, re.DOTALL
    )
    payload = json.loads(text.group(1))
    if (
        payload["pack_sha256"] != PACK_HASH
        or payload["n"] != 4337
        or payload["edges"] != 46665
    ):
        raise RuntimeError("source pack changed")
    payload.pop("windows")
    payload["channels"] = {}
    engine = (SOURCE / "engine.js").read_text()
    export = "  return {evaluate};"
    if engine.count(export) != 1:
        raise RuntimeError("inspect upstream engine API before rebuilding")
    # Expose the upstream numerical functions; their bodies are copied verbatim.
    engine = engine.replace(export, "  return {infer, score};")
    doc = (HERE / "template.html").read_text()
    for marker, replacement in {
        "@@PACK@@": json.dumps(payload, separators=(",", ":")),
        "@@ENGINE@@": engine,
        "@@REPLAY@@": (HERE / "replay.js").read_text(),
        "@@FIXTURE@@": json.dumps(CAPTURE.read_text()),
    }.items():
        if doc.count(marker) != 1 or "</script" in replacement.lower():
            raise RuntimeError(f"unexpected content for {marker}")
        doc = doc.replace(marker, replacement)
    (HERE / "fly-nose-capture.html").write_text(doc)


if __name__ == "__main__":
    main()
