"""Brett's Interface v1 (``fly_nose_io/README.md``), as plain dicts so a policy plugs into
``fly_nose_io.simulation.room.run_trial`` unchanged. Not redefined here: this module only builds
and validates the same dicts.

Observation (one per 500 ms window, half-open interval):
  timestamp_ms, window_ms, target_id (canonical lowercase UUID),
  median_rssi_dbm (float | None: None = no target packet, missing data, NOT a weak signal),
  packet_count, last_packet_age_ms (int | None until the first target packet),
  heading_rad (float | None, ccw from +x), heading_valid, obstacle (bool | None), stop (bool | None).
Action: {"action": forward|left|right|stop, "duration_ms": 1-500 (stop: 0), "seq": increasing int}.

One simulator-only extension, ignored by anything that does not know it: ``reports``, a list of
{"id": <session uuid>, "rssi_dbm": float} for every packet of every device in the window. Only
the "blind" nose policies and rssi_naive read it (identity-free experiments); every other policy
sees exactly Interface v1.
"""

from __future__ import annotations

FORWARD, LEFT, RIGHT, STOP = "forward", "left", "right", "stop"
KINDS = (FORWARD, LEFT, RIGHT, STOP)
MAX_DURATION_MS = 500
OBSERVATION_KEYS = (
    "timestamp_ms", "window_ms", "target_id", "median_rssi_dbm", "packet_count",
    "last_packet_age_ms", "heading_rad", "heading_valid", "obstacle", "stop",
)
TARGET_ID = "00000000-0000-4000-8000-000000000001"
DECOY_ID = "00000000-0000-4000-8000-000000000002"


def action(kind: str, duration_ms: int, seq: int) -> dict:
    return validate_action({"action": kind, "duration_ms": int(duration_ms), "seq": int(seq)})


def validate_action(a: dict) -> dict:
    if a.get("action") not in KINDS:
        raise ValueError(f"bad action {a.get('action')!r}")
    d = a.get("duration_ms")
    if a["action"] == STOP:
        if d != 0:
            raise ValueError("stop takes duration_ms 0")
    elif not (isinstance(d, int) and 1 <= d <= MAX_DURATION_MS):
        raise ValueError(f"duration_ms {d!r} outside 1..{MAX_DURATION_MS}")
    if not (isinstance(a.get("seq"), int) and a["seq"] >= 0):
        raise ValueError("seq must be an int >= 0")
    return a


def validate_observation(o: dict) -> dict:
    missing = [k for k in OBSERVATION_KEYS if k not in o]
    if missing:
        raise ValueError(f"observation missing {missing}")
    if (o["median_rssi_dbm"] is None) != (o["packet_count"] == 0):
        raise ValueError("median_rssi_dbm is null exactly when packet_count is 0")
    return o


def uuid_token(session_id: str) -> str:
    return f"uuid:{session_id}"


def device_tokens(session_id: str) -> tuple[str, ...]:
    """Both phones are Apple (mfr:004c) and advertise their own session UUID."""
    return ("mfr:004c", uuid_token(session_id))
