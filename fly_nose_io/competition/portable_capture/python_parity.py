"""Generate fresh circuit scores for the virtual capture plus three edge-case captures."""

import json
import subprocess
import tempfile
from pathlib import Path

from fly_nose.model import FlyNose, load_variant

from fly_nose_io.competition.linux_ble.discriminate import score_capture

HERE = Path(__file__).parent
FIXTURE = HERE.parent / "linux_ble/evidence/vhci-target-retired.jsonl"
T = "97d2829f-b139-4319-a070-533b7772a921"
D = "d2acc310-b4fd-488a-b536-ee361e1daab4"
ALT = "aa345678-1234-4567-89ab-aabbccddeeff"


def tick(t):
    return {"type": "tick", "timestamp_ms": t}


def pkt(t, session, rssi):
    return {
        "type": "packet",
        "timestamp_ms": t,
        "session_id": session,
        "rssi_dbm": rssi,
    }


def main():
    model = FlyNose(load_variant("connectome"), seed=0)
    rows = [json.loads(line) for line in FIXTURE.read_text().splitlines()]
    ref = score_capture(rows, T, D, model)
    cases = []
    for target, decoy, trace in [
        (
            T,
            D,
            [
                tick(0),
                pkt(2, D, -50),
                tick(500),
                pkt(501, T, -127),
                tick(1000),
                pkt(1001, T, -52),
                tick(1500),
                pkt(1500, T, -68),
                tick(2000),
                tick(2500),
            ],
        ),
        (T, D, [tick(0), pkt(30, D, -55), tick(1000)]),
        (
            ALT,
            T,
            [
                tick(0),
                pkt(2, ALT, -64),
                tick(500),
                pkt(504, T, -52),
                pkt(601, ALT, -78),
                tick(1000),
            ],
        ),
    ]:
        cases.append(
            {
                "target": target,
                "decoy": decoy,
                "raw": "".join(json.dumps(r) + "\n" for r in trace),
                "reference": score_capture(trace, target, decoy, model),
            }
        )
    with tempfile.TemporaryDirectory() as tmp:
        fixture, extra = Path(tmp) / "fixture.json", Path(tmp) / "extra.json"
        fixture.write_text(json.dumps(ref))
        extra.write_text(json.dumps(cases))
        subprocess.run(
            ["node", str(HERE / "verify.js"), str(fixture), str(extra)], check=True
        )


if __name__ == "__main__":
    main()
