"""Decode and check the archived bench evidence. Reads files only."""

import hashlib
import json
import math
from pathlib import Path
from typing import NamedTuple

HERE = Path(__file__).resolve().parent
FIRMWARE = b"B10_260527"


class Event(NamedTuple):
    ms: float
    kind: str
    value: bytes | str | bool


def check(value, message):
    if not value:
        raise ValueError(message)


def read(relative):
    events = []
    for line in (HERE / relative).read_text().splitlines():
        row = json.loads(line)
        ms = row.get("elapsed_ms", row.get("ms"))
        check(type(ms) in (int, float) and math.isfinite(ms) and ms >= 0, relative)
        check(not events or ms >= events[-1].ms, f"{relative}: timestamp regression")
        kind = row.get("direction", row.get("kind"))
        if "hex" in row:
            data = bytes.fromhex(row["hex"])
        elif kind == "rx":
            data = bytes.fromhex(row["data"])
        elif kind == "tx":
            # This recorder saved the command as text before adding its newline.
            data = row["data"].encode("ascii")
        else:
            data = row["data"]
        events.append(Event(ms, kind, data))
    return events


def first(events, kind, token, after=-1):
    for event in events:
        if event.kind != kind or event.ms <= after:
            continue
        if isinstance(event.value, bytes):
            if token in event.value.splitlines():
                return event
        elif event.value == token:
            return event
    raise ValueError(f"missing {kind} {token!r} after {after} ms")


def joints(response):
    lines = [line.strip() for line in response.splitlines()]
    header = list(range(16))
    for i in range(len(lines) - 1):
        if lines[i].split() == [str(k).encode("ascii") for k in header]:
            vals = [int(field) for field in lines[i + 1].split(b",") if field.strip()]
            check(len(vals) == 16, "expected 16 reported joint values")
            return vals
    raise ValueError("missing indexed joint-angle table")


def readbacks(events):
    blocks = []
    for i, tx in enumerate(events):
        if tx.kind != "tx" or tx.value.strip() != b"j":
            continue
        parts = []
        for rx in events[i + 1 :]:
            if rx.kind == "tx":
                break
            if rx.kind == "rx":
                parts.append(rx.value)
        blocks.append(joints(b"".join(parts)))
    return blocks


def identity(events):
    tx = first(events, "tx", b"?")
    first(events, "rx", b"Bittle X", tx.ms)
    fw = first(events, "rx", FIRMWARE, tx.ms)
    return [tx.ms, fw.ms]


def driver_gap(events):
    before = first(events, "driver", "unbind")
    gone = [
        ev for ev in events if ev.kind == "host_endpoint_absent" and ev.value is True
    ]
    restored = first(events, "driver", "bind", before.ms)
    check(
        any(before.ms <= ev.ms < restored.ms for ev in gone),
        "missing host endpoint evidence",
    )
    first(events, "rx", b"rest", restored.ms)
    return [before.ms, restored.ms, restored.ms - before.ms]


def timed_times(events):
    send = first(events, "tx", b"kwkF 1000")
    reply = first(events, "rx", b"Time-based mode: \twkF for \t1000 ms", send.ms)
    up = first(events, "rx", b"up", reply.ms)
    return [send.ms, reply.ms, up.ms]


def main():
    manifest = json.loads((HERE / "manifest.json").read_text())
    for entry in manifest:
        digest = hashlib.sha256((HERE / entry["file"]).read_bytes()).hexdigest()
        check(digest == entry["archived_sha256"], entry["file"])
        if entry["archival"] == "original":
            check(digest == entry["original_sha256"], "original hash mismatch")
    check(
        len(manifest) == 11 and len({entry["file"] for entry in manifest}) == 11,
        "manifest coverage",
    )
    head = read("identity/head-pan-5bc9_gbg.jsonl")
    supported = read("identity/supported-rest-aagxgcqz.jsonl")
    snapshot = json.loads((HERE / "identity/joints-after-startup.json").read_text())
    check(bytes.fromhex(snapshot["tx_hex"]).strip() == b"j", "initial joint query")
    baseline = joints(bytes.fromhex(snapshot["rx_hex"]))
    check(
        baseline == [-28, -78, -43, 2, 0, 0, 0, 0, 77, 77, 77, 77, -53, -53, -53, -53],
        "initial angle snapshot",
    )
    changed = [-18, *baseline[1:]]
    check(readbacks(head) == [baseline, changed, baseline], "head readback sequence")
    check(readbacks(supported) == [baseline, changed], "supported readback sequence")
    for evs, commands in (
        (head, [b"?", b"j", b"i0 -18", b"j", b"i0 -28", b"j"]),
        (supported, [b"?", b"j", b"i0 -18", b"j", b"d"]),
    ):
        check(
            [e.value.strip() for e in evs if e.kind == "tx"] == commands,
            "motion transaction order",
        )
    rest = first(supported, "tx", b"d")
    rest_ack = first(supported, "rx", b"rest", rest.ms)
    rest_echo = first(supported, "rx", b"d", rest_ack.ms)
    gait = read("link/gait.jsonl")
    gait_cmd = first(gait, "tx", b"kwkF 500")
    gait_ack = first(gait, "rx", b"wkF", gait_cmd.ms)
    detach = driver_gap(gait)
    check(
        gait_cmd.ms < gait_ack.ms <= detach[0] < gait_cmd.ms + 500, "gait detach timing"
    )
    first(gait, "rx", b"Undefined token!", detach[1])
    interrupted = read("link/interrupted-before-test.jsonl")
    early = first(interrupted, "tx", b"?")
    first(interrupted, "rx", b"Behavior interrupted", early.ms)
    check(
        len([e for e in interrupted if e.kind == "tx"]) == 1,
        "interrupted attempt sent movement",
    )
    repeat = read("repeat/ready-identity-excerpt.jsonl")
    ready = first(repeat, "rx", b"Ready!")
    query = identity(repeat)
    check(ready.ms < query[0], "Ready marker after identity query")
    ambiguous = read("repeat/early-query-excerpt.jsonl")
    check(
        len(ambiguous) == 1
        and ambiguous[0].kind == "tx"
        and ambiguous[0].value == b"?\n",
        "early identity excerpt",
    )
    walk = read("link/walk-ewik6ej0.jsonl")
    floor = read("link/floor-walk-jg27pc5z.jsonl")
    print(
        json.dumps(
            {
                "archived_files_verified": len(manifest),
                "model": "Bittle X",
                "firmware_reply": FIRMWARE.decode(),
                "first_identity_tx_and_firmware_rx_ms": identity(
                    read("identity/identity.jsonl")
                ),
                "repeat_ready_query_reply_ms": [ready.ms, *query],
                "head_joint_0_readbacks": [v[0] for v in readbacks(head)],
                "joint_0_readback_stamps_ms": [
                    e.ms for e in head if e.kind == "rx" and b"0\t1\t2" in e.value
                ],
                "other_15_reported_joints_unchanged": True,
                "supported_rest_tx_rest_rx_echo_ms": [
                    rest.ms,
                    rest_ack.ms,
                    rest_echo.ms,
                ],
                "rest_unbind_bind_gap_ms": driver_gap(read("link/rest.jsonl")),
                "gait_500_tx_ack_unbind_bind_ms": [
                    gait_cmd.ms,
                    gait_ack.ms,
                    *detach[:2],
                ],
                "walk_1000_tx_timed_reply_up_rx_ms": timed_times(walk),
                "floor_1000_tx_timed_reply_up_rx_ms": timed_times(floor),
                "interrupted_attempt_movement_tx": 0,
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
