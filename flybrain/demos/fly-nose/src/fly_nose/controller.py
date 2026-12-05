"""Surge/cast controller. Same rules as formal/tla/SurgeCast.tla (model-checked with TLC) and
formal/lean/SurgeCast.lean (proved for every TIMEOUT and CAST_MAX).

Casting uses the kit's in-place turning gaits (``kvtL``/``kvtR``, what flybrain_edge and
fly-compass use); ``kwkL``/``kwkR`` walk an arc and are not used.
"""

from __future__ import annotations

SURGE = "SURGE"
CAST_LEFT = "CAST_LEFT"
CAST_RIGHT = "CAST_RIGHT"
STOP = "STOP"
STATES = (SURGE, CAST_LEFT, CAST_RIGHT, STOP)

FORWARD = "kwkF"
TURN_LEFT = "kvtL"
TURN_RIGHT = "kvtR"
HALT = "kbalance"
COMMAND = {SURGE: FORWARD, CAST_LEFT: TURN_LEFT, CAST_RIGHT: TURN_RIGHT, STOP: HALT}

TIMEOUT = 20  # ticks without any advert before the dog stops
CAST_MAX = 4  # ticks on one side of a cast before switching sides
DELTA = 0.02  # approach change that counts as better or worse


def next(
    state: str,
    cast_ticks: int,
    approach_now: float,
    approach_prev: float,
    ticks_since_signal: int,
) -> tuple[str, int, str]:
    """Returns (new state, new cast_ticks, command)."""
    if ticks_since_signal >= TIMEOUT:
        new = STOP
    elif approach_now > approach_prev + DELTA:
        new = SURGE
    elif state == SURGE:
        new = CAST_LEFT if approach_now < approach_prev - DELTA else SURGE
    elif state == STOP:
        new = SURGE
    elif cast_ticks + 1 >= CAST_MAX:
        new = CAST_RIGHT if state == CAST_LEFT else CAST_LEFT
    else:
        new = state
    stay_casting = new == state and new in (CAST_LEFT, CAST_RIGHT)
    return new, cast_ticks + 1 if stay_casting else 0, COMMAND[new]
