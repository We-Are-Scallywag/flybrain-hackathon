"""Explore a finite timed model; optionally compare the production mock on every edge."""
from collections import deque
from copy import copy
from itertools import product
from typing import NamedTuple


class State(NamedTuple):
    # Integer ticks remaining. Zero means unsafe or idle.
    safe_ticks: int = 0
    armed: bool = False
    move_ticks: int = 0
    motion: str = "stop"
    last_seq: int = -1


INPUTS = [("tick",), ("clear",), ("obstacle",), ("loss",), ("estop",), ("unknown",), ("arm",)]
INPUTS += list(product(["stop"], range(3)))
INPUTS += list(product(["forward", "left", "right"], range(3), [1, 2]))


def model(s, event):
    op, *args = event
    fresh, armed, remaining, motion, last = s
    if op == "tick":
        fresh = max(0, fresh - 1)
        remaining = max(0, remaining - 1)
    elif op == "clear":
        fresh = 6
    elif op in {"obstacle", "loss", "estop", "unknown"}:
        fresh = 0
    elif op == "arm":
        armed = bool(fresh)
    elif op == "stop":
        armed = False
        last = max(last, args[0])
    else:
        seq, duration = args
        if seq > last:
            last = seq
            if fresh and armed and not remaining:
                motion, remaining = op, duration
    if not fresh:
        armed = False
    if not armed:
        remaining = 0
    if not remaining:
        motion = "stop"
    return State(fresh, armed, remaining, motion, last)


def check_edge(before, event, after):
    op = event[0]
    assert after.last_seq >= before.last_seq
    assert 0 <= after.move_ticks <= 2
    assert (after.motion == "stop") == (after.move_ticks == 0)
    if after.move_ticks:
        assert after.armed and after.safe_ticks > 0
    if not before.armed and after.armed:
        assert op == "arm" and before.safe_ticks
    if op == "tick":
        assert after.move_ticks < before.move_ticks or after.move_ticks == 0
    if after.move_ticks > before.move_ticks:
        assert op in {"forward", "left", "right"}
        assert before.armed and before.move_ticks == 0 and event[1] > before.last_seq
    if op in {"obstacle", "estop", "loss", "unknown", "stop"}:
        assert not after.armed and after.motion == "stop"


def drive(driver, event, now):
    op, *args = event
    if op == "tick":
        now += 250
        result = driver.tick(now)
    elif op == "arm":
        result = driver.arm(now)
    elif op in {"forward", "left", "right", "stop"}:
        result = driver.command(now, {"seq": args[0], "action": op,
                                      "duration_ms": 0 if op == "stop" else args[1] * 250})
    else:
        result = driver.update_safety(now, obstacle=op == "obstacle", stop=op == "estop",
                                      signal_ok=None if op == "unknown" else op != "loss")
    return result, now


def explore(compare=False):
    if compare:
        from .mock import MockActuator
        start_driver = MockActuator()
    else:
        start_driver = None
    pending = deque([(State(), start_driver, 0)])
    seen = {State()}
    edges = 0
    while pending:
        state, driver, now = pending.popleft()
        for event in INPUTS:
            after = model(state, event)
            check_edge(state, event, after)
            next_driver, next_now = None, 0
            if compare:
                next_driver = copy(driver)
                snapshot, next_now = drive(next_driver, event, now)
                assert snapshot["motion"] == after.motion, (state, event, snapshot, after)
                assert snapshot["armed"] == after.armed
                assert snapshot["last_seq"] == after.last_seq
                assert snapshot["deadline_ms"] == (
                    next_now + after.move_ticks * 250 if after.move_ticks else None)
                assert max(0, (snapshot["safe_until_ms"] or 0) - next_now) == after.safe_ticks * 250
            if after not in seen:
                seen.add(after)
                pending.append((after, next_driver, next_now))
            edges += 1
    return len(seen), edges


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--compare", action="store_true")
    print("reachable states, directed input transitions:", explore(parser.parse_args().compare))
