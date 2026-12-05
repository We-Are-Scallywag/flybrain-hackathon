"""One supervised Bittle X buzzer cue from the enrolled virtual-HCI replay."""
import argparse
import hashlib
import json
import time
from pathlib import Path

from fly_nose_io.actuator.identify import record

CAPTURE = Path(__file__).resolve().parents[1] / "competition/linux_ble/evidence/vhci-target-retired.jsonl"
TARGET = "97d2829f-b139-4319-a070-533b7772a921"
DECOY = "d2acc310-b4fd-488a-b536-ee361e1daab4"
CUE = b"b12 8 19 4\n"


def run(port_path, output):
    import serial
    from fly_nose.model import FlyNose, load_variant
    from fly_nose_io.competition.linux_ble.discriminate import score_capture

    raw = CAPTURE.read_bytes()
    with output.open("x") as journal:
        def log(**fields):
            print(json.dumps(dict(utc_ns=time.time_ns(), monotonic_ns=time.monotonic_ns(), **fields)),
                  file=journal, flush=True)

        log(source="emulated BLE capture", sha256=hashlib.sha256(raw).hexdigest(),
            inference="Spark CPU", output="physical Bittle buzzer")
        model = FlyNose(load_variant("connectome"), seed=0)
        result = score_capture([json.loads(line) for line in raw.splitlines()], TARGET, DECOY, model)
        candidate = next((row for row in result["windows"] if row["scored"] and all(row["counts"])
                          and row["selected"]["fly"] == "target"), None)
        log(teaching_end_ms=result["teaching_end_ms"], first_selection=candidate, summary=result["summary"])
        if candidate is None:
            return
        port = serial.Serial(port=None, baudrate=115200, timeout=.05, write_timeout=1, exclusive=True)
        port.dtr = port.rts = False
        port.port = port_path
        with port:
            identity = record(port, journal)
            log(identity=identity)
            if identity != ("Bittle X", "B10_260527"):
                raise ValueError("firmware differs from the identified bench unit")
            log(event="cue_request", tx_hex=CUE.hex())
            if port.write(CUE) != len(CUE):
                raise OSError("incomplete cue write")
            port.flush()
            deadline = time.monotonic() + 2
            received = bytearray()
            while time.monotonic() < deadline:
                block = port.read(256)
                if block:
                    received.extend(block)
                    log(event="cue_reply", rx_hex=block.hex())
            acknowledged = b"b" in (line.strip() for line in received.splitlines())
            log(acknowledged=acknowledged)
            print("Buzzer command sent once; firmware acknowledgment:", acknowledged)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", required=True)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    run(args.port, args.output)
