"""Recompute one raw BiBoard FN serial capture, including every enrolled window."""
import argparse
from collections import Counter
from functools import lru_cache
import json
from pathlib import Path
import re
from statistics import median

from fly_nose_io.competition.edge.replay_chip import reference, SCORE_ERROR, select
from fly_nose_io.competition.edge.model_export import channels

WINDOW = re.compile(r"FN window=(\d+) counts=(\d+),(\d+) scores=(\d+\.\d{4}),(\d+\.\d{4}) selected=(none|teaching|target|decoy|tie) us=(\d+)")
PACKET = re.compile(r"FN packet=(\d+),([01]),(-?\d+)")


def check(lines, target, control):
    from fly_nose.encoder import Advert
    if target == control:
        raise ValueError("choose two distinct role selectors")
    for role in target, control:
        channels(role)
    model = reference()
    ready = taught = False
    post_teaching_windows = 0
    reports = [0, 0]
    samples = [[], []]
    last_end = 0
    max_error = 0.
    selected = Counter()
    head_requests = []
    interval_ms = next_end = 500

    @lru_cache(None)
    def score(role, rssi):
        return model.sniff([Advert(("uuid:" + (target, control)[role],), rssi)]).approach

    for line in lines:
        line = line.strip()
        if line.startswith("FN interval_ms="):
            if ready: raise ValueError("session clock changed after startup")
            interval_ms = next_end = int(line.split("=")[1])
            if interval_ms not in (500, 1000, 1500): raise ValueError("unsupported window size")
        elif line.startswith("FN ready "):
            if ready or line != f"FN ready target={target} control={control}":
                raise ValueError("unexpected enrollment or second boot")
            ready = True
        elif line.startswith("FN head joint=0 requested="):
            head_requests.append(int(line.split("=")[-1]))
        elif line.startswith("FN packet="):
            match = PACKET.fullmatch(line)
            if not ready or not match:
                raise ValueError("missing startup or malformed enrolled report")
            ms, role, rssi = map(int, match.groups())
            if not last_end <= ms < next_end or not -127 <= rssi <= 20:
                raise ValueError("packet outside its window or invalid radio reading")
            samples[role].append(rssi)
            reports[role] += 1
        elif line.startswith("FN window="):
            match = WINDOW.fullmatch(line)
            if not ready or not match:
                raise ValueError("missing startup or malformed decision")
            t, nt, nc, st, sc, choice, _ = match.groups()
            if int(t) != next_end or [int(nt), int(nc)] != list(map(len, samples)):
                raise ValueError("noncontiguous window or missing raw reports")
            levels = [median(s) if s else None for s in samples]
            expected = [0., 0.]
            decision = "none"
            if not taught and levels[0] is not None:
                signal = [Advert(("uuid:" + target,), levels[0])]
                if model.sniff(signal).kc_active.any():
                    model.learn(signal)
                    taught = True
                    decision = "teaching"
            elif taught:
                post_teaching_windows += 1
                expected = [score(i, v) if v is not None else 0. for i, v in enumerate(levels)]
                decision = select(expected, [bool(s) for s in samples])
            err = max(abs(a - b) for a, b in zip(expected, (float(st), float(sc))))
            if decision != choice or err > SCORE_ERROR:
                raise ValueError(f"decision/score mismatch at {t} ms")
            max_error = max(max_error, err)
            selected[choice] += 1
            last_end = next_end
            next_end += interval_ms
            samples = [[], []]
    if any(samples) or not post_teaching_windows:
        raise ValueError("incomplete final window or no post-teaching decision")
    return dict(window_ms=interval_ms, checked_windows=sum(selected.values()), counts_by_choice=dict(selected),
                reports=reports, max_absolute_score_error=max_error,
                reported_joint0_requests=head_requests,
                scope="Logged software joint requests; physical movement requires observation.")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("trace", type=Path, help="original serial output, one line per device line")
    cli.add_argument("--target", required=True)
    cli.add_argument("--control", required=True)
    args = cli.parse_args()
    print(json.dumps(check(args.trace.read_text().splitlines(), args.target, args.control), indent=2))
