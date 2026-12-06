"""Decide a body-relative step from four spatially separated, stationary BLE probes.

Each probe supplies an ordered sequence of (target RSSI, decoy RSSI) window
medians in dBm. The order of probes is forward, left, back, right, measured
at equal offsets from one center. The upstream receiver must identify the
enrolled roles. No actuator or pose information enters this function.
"""
from math import isfinite
from statistics import median


def _usable(value):
    return isinstance(value, (int, float)) and isfinite(value) and -126 <= value < 0


def _axis(probes, positive, negative):
    # Compare opposed positions twice. A choice must survive both time splits.
    differences = []
    for half in range(2):
        sides = []
        for index in (positive, negative):
            rows = probes[index]
            mid = len(rows) // 2
            subset = rows[mid:] if half else rows[:mid]
            paired = [(t, d) for t, d in subset if _usable(t) and _usable(d)]
            if len(paired) < 2 or len(paired) * 2 < len(subset):
                return None
            sides.append((median(t for t, _ in paired), median(d for _, d in paired)))
        target = sides[0][0] - sides[1][0]
        decoy = sides[0][1] - sides[1][1]
        differences.append((target, target - decoy))
    for sign, direction in ((1, positive), (-1, negative)):
        target_gain = min(sign * t for t, _ in differences)
        relative_gain = min(sign * rel for _, rel in differences)
        if target_gain >= 2 and relative_gain >= 3:
            return (target_gain, direction)
    return None


def select_direction(probes):
    """Return a direction index or abstain. Gains are engineering thresholds."""
    if len(probes) != 4:
        raise ValueError("four spatial probe positions required")
    if any(len(rows) < 4 for rows in probes):
        return None
    candidates = [_axis(probes, 0, 2), _axis(probes, 1, 3)]
    viable = [candidate for candidate in candidates if candidate is not None]
    if not viable:
        return None
    return max(viable, key=lambda c: c[0])[1]


def select_target_direction(probes):
    """Choose an axis using the enrolled target only. Decoy values are ignored."""
    if len(probes) != 4:
        raise ValueError("four spatial probe positions required")
    directions = []
    for positive, negative in ((0, 2), (1, 3)):
        gaps = []
        for half in range(2):
            levels = []
            for index in (positive, negative):
                rows = probes[index]
                mid = len(rows) // 2
                subset = rows[mid:] if half else rows[:mid]
                target = [t for t, _ in subset if _usable(t)]
                if len(target) < 2 or 2 * len(target) < len(subset):
                    break
                levels.append(median(target))
            if len(levels) == 2:
                gaps.append(levels[0] - levels[1])
        if len(gaps) != 2:
            continue
        # Both halves must support the same signed spatial difference.
        if min(gaps) >= 3:
            directions.append((min(gaps), positive))
        elif max(gaps) <= -3:
            directions.append((-max(gaps), negative))
    return max(directions, key=lambda item: item[0])[1] if directions else None

