"""Operator-placed stationary four-position BLE experiment; output is a heading estimate."""

import argparse
import asyncio
import hashlib
import json
import math
import sys
import time
from datetime import UTC, datetime
from functools import partial
from itertools import pairwise
from pathlib import Path

from ...biboard.ble_control import client as control
from ...biboard.ble_enrollment.client import configure, uuid_bytes
from ..policy import select_target_direction

NAMES = ("forward", "left", "back", "right")
ANGLES = (0, 90, 180, -90)
ORDERS = ((0, 1, 3, 2), (1, 2, 0, 3), (2, 3, 1, 0), (3, 0, 2, 1))
DT = 1500
FINAL_END = 13 * DT
SETTLE_NS = 3_000_000_000
ROOT = Path(__file__).resolve().parent
REFERENCE = ROOT.parent / "evidence/battery-only-sniff.jsonl"


def finite(x):
    return type(x) in (float, int) and math.isfinite(x)


def pose(value):
    if isinstance(value, str):
        value = [float(v) for v in value.split()]
    if (
        not isinstance(value, (list, tuple))
        or len(value) != 4
        or not all(finite(v) for v in value)
    ):
        raise ValueError(
            "expected four finite numbers: antenna x y z (m) and body yaw (degrees)"
        )
    if abs(value[3]) > 360 or not 0 <= value[2] <= 3:
        raise ValueError("check metres, antenna height and yaw in degrees")
    return list(value)


def position(center, station):
    x, y, z, yaw = pose(center)
    if station is not None:
        a = math.radians(yaw + ANGLES[station])
        x += 0.35 * math.cos(a)
        y += 0.35 * math.sin(a)
    return [x, y, z, yaw]


def check_pose(measured, expected):
    xyz = pose(measured)
    if (
        math.dist(xyz[:2], expected[:2]) > 0.035
        or abs(xyz[2] - expected[2]) > 0.020
        or abs(math.remainder(xyz[3] - expected[3], 360)) > 10
    ):
        raise ValueError(
            "external pose is outside the 35 mm XY, 20 mm height or 10 degree yaw tolerance"
        )
    return xyz


def paired(row):
    counts = row.get("counts")
    levels = row.get("median_rssi_dbm")
    if (
        not isinstance(counts, list)
        or not isinstance(levels, list)
        or len(counts) != 2
        or len(levels) != 2
    ):
        raise ValueError("missing enrolled-role telemetry")
    for n, level in zip(counts, levels, strict=True):
        if type(n) != int or not 0 <= n <= 65535:
            raise ValueError("impossible report count")
        if n == 0 and level is not None:
            raise ValueError("empty window has a signal level")
        if n and not (finite(level) and -126 <= level < 0 and (2 * level) % 1 == 0):
            raise ValueError("invalid median for observed packets")
    if row.get("selected") not in control.SELECTIONS:
        raise ValueError("unknown circuit diagnostic")
    return tuple(levels)


def fixed_windows(statuses):
    """Fixed board-time slots. Poll gaps invalidate, received zero-count windows remain eligible missing values."""
    seen = {}
    high = 0
    for s in statuses:
        if "window_end_ms" not in s:
            continue
        end = s["window_end_ms"]
        if type(end) != int or end < DT or end > 60_000 or end % DT or end < high:
            raise ValueError("invalid or regressing board window clock")
        if s.get("state") != "running":
            raise ValueError("expected running scanner window")
        levels = paired(s)
        signature = (s["counts"], list(levels), s["selected"], s.get("scores"))
        if end == high and seen[end] != signature:
            raise ValueError("snapshot changed for an already closed window")
        seen[end] = signature
        high = end
    missing = [t for t in range(DT, FINAL_END + 1, DT) if t not in seen]
    slots = []
    for end in range(2 * DT, FINAL_END + 1, DT):
        v = seen.get(end)
        slots.append((None, None) if v is None or v[2] == "teaching" else tuple(v[1]))
    return slots, missing


def assess(events):
    """Recompute from an append-only journal; no direction supplied by the operator is accepted."""
    if (
        not events
        or any(not isinstance(r, dict) for r in events)
        or events[0].get("event") != "trial"
    ):
        raise ValueError("missing trial header")
    if any(type(r.get("mono_ns")) != int or r["mono_ns"] < 0 for r in events):
        raise ValueError("missing host timestamps")
    if any(b["mono_ns"] < a["mono_ns"] for a, b in pairwise(events)):
        raise ValueError("host clock regressed")
    index = 0

    def take(name, station=None):
        nonlocal index
        if index >= len(events):
            raise ValueError(f"incomplete journal: missing {name}")
        record = events[index]
        index += 1
        if record.get("event") != name or (
            station is not None and record.get("station") != station
        ):
            raise ValueError(f"expected {name} at scheduled station {station}")
        return record

    header = take("trial")
    trial_no = header.get("trial_no")
    if type(trial_no) != int or trial_no < 1:
        raise ValueError("invalid counterbalanced trial number")
    origin = pose(take("origin")["pose"])
    series = [None] * 4
    report = {}
    for station in ORDERS[(trial_no - 1) % 4]:
        expected = position(origin, station)
        before = take("placed", station)
        check_pose(before["pose"], expected)
        pre = take("preflight", station)
        if pre["status"].get("state") != "idle" or "window_end_ms" in pre["status"]:
            raise ValueError("boot was not idle and fresh")
        check_power(pre["power"])
        enrolled = take("enrolled", station)
        if enrolled.get("pair") != header["pair"]:
            raise ValueError("enrolled roles changed")
        started = take("sniff_requested", station)
        if started["mono_ns"] - before["mono_ns"] < SETTLE_NS:
            raise ValueError("insufficient settling")
        snapshots = []
        while index < len(events) and events[index].get("event") == "status":
            record = take("status", station)
            if record["status"].get("state") not in ("running", "requested"):
                raise ValueError("interrupted scan")
            snapshot = record["status"]
            end = snapshot.get("window_end_ms", 0)
            if (
                type(end) != int
                or end * 1_000_000
                > record["mono_ns"] - started["mono_ns"] + 100_000_000
            ):
                raise ValueError("board window predates sniff request in host clock")
            snapshots.append(snapshot)
        stopped = take("stopped", station)
        if stopped["status"].get("state") != "stopped":
            raise ValueError("missing acknowledged stationary scanner stop")
        if (
            not (FINAL_END - 100) * 10**6
            <= stopped["mono_ns"] - started["mono_ns"]
            <= 40_000_000_000
        ):
            raise ValueError(
                "capture timestamp interval inconsistent with scheduled scan"
            )
        after = take("held", station)
        check_pose(after["pose"], expected)
        slots, gaps = fixed_windows(snapshots)
        if gaps:
            raise ValueError(
                f"{NAMES[station]} missing completed board window(s) {gaps}"
            )
        series[station] = slots
        report[NAMES[station]] = {
            "target_heard_windows": sum(t is not None for t, _ in slots),
            "complete_windows": len(slots),
        }
    check_pose(take("center_return")["pose"], origin)
    if index != len(events):
        raise ValueError("unexpected journal tail")
    direction = select_target_direction(series)
    return {
        "outcome": "abstain" if direction is None else "heading_estimate",
        "body_relative": None if direction is None else NAMES[direction],
        "relative_degrees": None if direction is None else ANGLES[direction],
        "map_yaw_deg": None
        if direction is None
        else math.remainder(origin[3] + ANGLES[direction], 360),
        "positions": report,
        "motion_issued": False,
    }


def check_power(power):
    # The release's own physical preflight uses fresh rail and stock lowBatteryQ.
    if (
        power.get("stock_low_battery") is not False
        or not finite(power.get("rail_mV"))
        or not 0 < power["rail_mV"] < 65535
        or not finite(power.get("rail_age_ms"))
        or not 0 <= power["rail_age_ms"] <= 2500
        or not finite(power.get("stock_flag_age_ms"))
        or not 0 <= power["stock_flag_age_ms"] <= 2500
    ):
        raise ValueError(
            "stock power status is low, missing or stale at the start of the sniff"
        )


async def stationary(client, key, target, decoy, pair, record):
    """Only writes the volatile enrollment and stationary sniff/stop verbs. Caller exclusively owns the link."""
    async with asyncio.timeout(12):
        initial = await control.read_status(client)
        power = await control.read_power(client)
        record("preflight", status=initial, power=power)
        if initial.get("state") != "idle" or "window_end_ms" in initial:
            raise ValueError("expected a fresh, idle boot")
        check_power(power)
        await configure(client, target, decoy, key)
        record("enrolled", pair=pair)
    armed = False
    try:
        # Log before writing, accounting for the full board window span.
        record("sniff_requested")
        armed = True
        async with asyncio.timeout(32):
            await control.signed_write(client, key, 1)
            previous = None
            while True:
                status = await control.read_status(client)
                if status != previous:
                    record("status", status=status)
                    previous = status
                if status["state"] not in ("running", "requested"):
                    raise RuntimeError(f"scanner left active state: {status['state']}")
                if status.get("window_end_ms", 0) >= FINAL_END:
                    break
                await asyncio.sleep(0.18)
    finally:
        if armed and not client.is_connected:
            raise ConnectionError("scanner link lost before its stop acknowledgment")
        if armed:
            async with asyncio.timeout(4):
                state = await control.read_status(client)
                if state["state"] in ("requested", "running"):
                    await control.signed_write(client, key, 2)
                state = await control.read_status(client)
                record("stopped", status=state)
                if state["state"] != "stopped":
                    raise RuntimeError("stationary stop was not acknowledged")


def operator_pose(prompt):
    print(prompt, flush=True)
    return pose(input("External antenna x y z (metres), body yaw (degrees): "))


async def live(a):
    from bleak import BleakClient

    if a.trial_no < 1:
        raise ValueError("trial-no must be positive")
    target = uuid_bytes(a.target)
    decoy = uuid_bytes(a.decoy)
    if target == decoy:
        raise ValueError("target and decoy sessions must differ")
    pair = hashlib.sha256(target + decoy).hexdigest()
    key = control.load_key(a.key)
    a.out.mkdir(parents=True, exist_ok=False)
    start = time.monotonic_ns()
    events = []
    with (a.out / "capture.jsonl").open("x", encoding="utf8", buffering=1) as stream:

        def write(event, **values):
            r = {
                "event": event,
                "mono_ns": time.monotonic_ns() - start,
                "utc": datetime.now(UTC).isoformat(),
                **values,
            }
            stream.write(json.dumps(r, allow_nan=False) + "\n")
            events.append(r)

        write(
            "trial",
            trial_no=a.trial_no,
            pair=pair,
            origin="operator_measured",
            version=1,
        )
        try:
            origin = operator_pose(
                "Mark the center and measure the common antenna height and starting yaw."
            )
            write("origin", pose=origin)
            for station in ORDERS[(a.trial_no - 1) % 4]:
                expected = position(origin, station)
                print(f"Next {NAMES[station]}: expected x y z yaw {expected}.")
                before = operator_pose(
                    "Manually reposition and perform a supported fresh boot. Wait for full rest. "
                    "Keep both phones fixed and the tracked antenna/yaw fixed for the entire dwell."
                )
                check_pose(before, expected)
                write("placed", station=station, pose=before)
                await asyncio.sleep(SETTLE_NS / 1e9)
                peripheral = await control.discover(a.address)
                async with BleakClient(peripheral, timeout=12) as client:
                    await stationary(
                        client,
                        key,
                        a.target,
                        a.decoy,
                        pair,
                        partial(write, station=station),
                    )
                after = operator_pose(
                    "Measure the unchanged pose before lifting the dog. Abort if it moved during the dwell."
                )
                check_pose(after, expected)
                write("held", station=station, pose=after)
                snapshots = [
                    r["status"]
                    for r in events
                    if r["event"] == "status" and r["station"] == station
                ]
                _, gaps = fixed_windows(snapshots)
                if gaps:
                    raise RuntimeError(
                        f"incomplete position capture, {len(gaps)} missing window(s)"
                    )
            returned = operator_pose(
                "Return the dog manually to the original center mark and yaw."
            )
            check_pose(returned, origin)
            write("center_return", pose=returned)
        except BaseException as err:
            write("aborted", error=type(err).__name__)
            raise
    return assess(events)


def load_rows(path):
    with path.open() as f:
        return [json.loads(line) for line in f]


def replay_station(path):
    data = load_rows(path)
    statuses = [r for r in data if r.get("state") == "running" and "window_end_ms" in r]
    slots, missing = fixed_windows(statuses)
    return {
        "origin": "single_station_archived_stream",
        "complete_board_windows": len({s["window_end_ms"] for s in statuses}),
        "scheduled_guard_excluded": DT,
        "missing_scheduled_window_end_ms": missing,
        "usable_target_windows": sum(t is not None for t, _ in slots),
        "outcome": "abstain",
        "reason": "no four externally measured poses",
        "motion_issued": False,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="mode", required=True)
    p = sub.add_parser("reference")
    p.add_argument("file", type=Path, nargs="?", default=REFERENCE)
    p = sub.add_parser("assess")
    p.add_argument("capture", type=Path)
    p = sub.add_parser("capture")
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--trial-no", type=int, required=True)
    p.add_argument("--key", type=Path, required=True)
    p.add_argument("--address", required=True)
    p.add_argument("--target", required=True)
    p.add_argument("--decoy", required=True)
    a = parser.parse_args()
    try:
        if a.mode == "reference":
            result = replay_station(a.file)
        elif a.mode == "assess":
            result = assess(load_rows(a.capture))
        else:
            result = asyncio.run(live(a))
    except (
        ValueError,
        RuntimeError,
        OSError,
        KeyError,
        EOFError,
        KeyboardInterrupt,
    ) as err:
        print(
            json.dumps(
                {
                    "outcome": "abstain",
                    "reason": str(err) or type(err).__name__,
                    "motion_issued": False,
                }
            )
        )
        return 2
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
