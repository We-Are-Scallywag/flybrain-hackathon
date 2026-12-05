"""Score a manually marked two-position trial from an existing dog USB trace."""
import argparse
import json
from pathlib import Path
from statistics import median
import sys

from fly_nose_io.competition.biboard.module.tests.check_trace import PACKET, WINDOW
from fly_nose_io.competition.live_search.controller import PULSE_MS, WINDOW_MS

SAMPLES = 4


def from_trace(lines, target, decoy):
    """Read stdout lines or the bench observer's JSONL rx/tx records."""
    ready = False
    last = 0
    pending = []
    windows = {}
    for line in lines:
        text = line.strip()
        if text.startswith("{"):
            record = json.loads(text)
            text = record.get("rx", "")
        if text.startswith("FN ready "):
            if ready or text != f"FN ready target={target} control={decoy}":
                raise ValueError("different enrollment or repeated session")
            ready = True
        elif text.startswith("FN packet="):
            match = PACKET.fullmatch(text)
            if not ready or not match:
                raise ValueError("invalid packet")
            ms, role, dbm = map(int, match.groups())
            if not last <= ms < last + WINDOW_MS or not -127 <= dbm <= 20:
                raise ValueError("invalid packet clock or RSSI")
            pending.append((ms, role, dbm))
        elif text.startswith("FN window="):
            match = WINDOW.fullmatch(text)
            if not ready or not match:
                raise ValueError("invalid window")
            end, n0, n1, s0, s1, winner, us = match.groups()
            end = int(end)
            role_samples = [[(ms, rssi) for ms, slot, rssi in pending if slot == role]
                            for role in (0, 1)]
            if end != last + WINDOW_MS or list(map(len, role_samples)) != [int(n0), int(n1)]:
                raise ValueError("missing window or incomplete raw packets")
            windows[end] = (role_samples, winner, float(s0), float(s1), int(us))
            last, pending = end, []
    if not ready or pending:
        raise ValueError("missing enrollment or incomplete final window")
    return windows


def shadow(windows, first_a, first_b, *, clear, advanced):
    """Shadow-only. A and B are distinct, externally marked stationary receiver poses."""
    def result(reason, distance_trend=None, forward=False):
        return {"mode": "offline_shadow", "reason": reason,
                "action": {"action": "forward" if forward else "stop",
                           "duration_ms": PULSE_MS if forward else 0, "seq": 0},
                "minimum_gain_db": distance_trend, "motor_writes": 0}

    if not clear or not advanced:
        return result("missing_clear_lane_or_forward_position_marker")
    if first_a <= 0 or first_a % WINDOW_MS or first_b % WINDOW_MS or first_b < first_a + SAMPLES * WINDOW_MS:
        return result("invalid_station_markers")
    levels = []
    for first in [first_a, first_b]:
        station = []
        for i in range(SAMPLES):
            end = first + i * WINDOW_MS
            if end not in windows:
                return result("missing_settled_station_window")
            groups, winner, st, sd, us = windows[end]
            if winner != "target" or st < .5 or st <= sd or any(len(g) < 2 for g in groups):
                return result("missing_or_ambiguous_pair")
            if us >= WINDOW_MS * 1000 or end + us / 1000 - min(max(t for t, _ in g) for g in groups) >= 750:
                return result("stale_pair")
            t, d = [median(v for _, v in g) for g in groups]
            if t >= -55 or t - d < 4:
                return result("near_or_low_radio_margin")
            station.append(t)
        levels.append(station)
    gain = min(levels[1]) - max(levels[0])
    if gain < 3:
        return result("forward_probe_inconclusive", gain)
    return result("target_strength_increased_at_forward_station", gain, forward=True)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("trace", type=Path, help="existing regular file containing raw serial or observer JSONL")
    p.add_argument("--target", required=True)
    p.add_argument("--decoy", required=True)
    p.add_argument("--a-first-end-ms", type=int, required=True)
    p.add_argument("--b-first-end-ms", type=int, required=True)
    p.add_argument("--clear-lane", action="store_true")
    p.add_argument("--advanced-receiver", action="store_true")
    args = p.parse_args()
    if not args.trace.is_file() or args.target == args.decoy:
        p.error("distinct enrollments and an existing regular file required")
    try:
        with args.trace.open() as f:
            windows = from_trace(f, args.target, args.decoy)
        summary = shadow(windows, args.a_first_end_ms, args.b_first_end_ms,
                         clear=args.clear_lane, advanced=args.advanced_receiver)
    except (ValueError, TypeError, KeyError) as e:
        print(f"Invalid trace: {e}", file=sys.stderr)
        return 1
    print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
