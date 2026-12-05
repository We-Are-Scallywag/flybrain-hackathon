"""A session-scoped, virtual-time actuator for replay and controller development."""
import argparse
import json
import sys


MAX_DURATION_MS = 500
SAFETY_TTL_MS = 1500
MAX_SEQ = 2**32 - 1


class MockActuator:
    def __init__(self):
        self.now_ms = 0
        self.last_seq = -1
        self.armed = False
        self.safe_until_ms = None
        self.deadline_ms = None
        self.motion = "stop"
        self.reason = "startup"

    def _snapshot(self):
        return {"now_ms": self.now_ms, "last_seq": self.last_seq, "armed": self.armed,
                "motion": self.motion, "reason": self.reason,
                "deadline_ms": self.deadline_ms, "safe_until_ms": self.safe_until_ms}

    def _halt(self, reason, *, disarm=True):
        self.motion = "stop"
        self.deadline_ms = None
        if disarm:
            self.armed = False
        self.reason = reason

    def tick(self, now_ms):
        """Advance the receiver clock, applying all expirations through this time."""
        if type(now_ms) is not int or now_ms < self.now_ms:
            self.safe_until_ms = None
            self._halt("clock_fault")
            raise ValueError("expected nondecreasing integer receiver time in ms")
        self.now_ms = now_ms
        if self.safe_until_ms is not None and now_ms >= self.safe_until_ms:
            self.safe_until_ms = None
            self._halt("stale_safety")
        elif self.deadline_ms is not None and now_ms >= self.deadline_ms:
            self._halt("lease_expired", disarm=False)
        return self._snapshot()

    def update_safety(self, now_ms, *, obstacle, stop, signal_ok):
        """Trusted, newly sampled local inputs, measured together at now_ms."""
        self.tick(now_ms)
        if (obstacle, stop, signal_ok) == (False, False, True) and all(
                type(value) is bool for value in (obstacle, stop, signal_ok)):
            self.safe_until_ms = now_ms + SAFETY_TTL_MS
        else:
            if stop is True:
                reason = "stop_override"
            elif obstacle is True:
                reason = "obstacle"
            elif signal_ok is False:
                reason = "signal_loss"
            else:
                reason = "unknown_safety"
            self.safe_until_ms = None
            self._halt(reason)
        return self._snapshot()

    def arm(self, now_ms):
        self.tick(now_ms)
        if self.safe_until_ms is not None and not self.armed:
            self.armed = True
            self.reason = "armed"
        return self._snapshot()

    def command(self, now_ms, payload):
        self.tick(now_ms)
        if type(payload) is not dict or payload.keys() != {"action", "duration_ms", "seq"}:
            self._halt("invalid_command")
            return self._snapshot()
        seq, op, duration = payload["seq"], payload["action"], payload["duration_ms"]
        valid_seq = type(seq) is int and 0 <= seq <= MAX_SEQ
        fresh = valid_seq and seq > self.last_seq
        if fresh:
            # Consume even blocked commands so that a retry cannot start a delayed movement.
            self.last_seq = seq
        if op == "stop":
            self._halt("stop_command" if valid_seq and type(duration) is int and duration == 0
                       else "invalid_command")
        elif (not valid_seq or op not in ("forward", "left", "right") or type(duration) is not int
              or not 1 <= duration <= MAX_DURATION_MS):
            self._halt("invalid_command")
        elif not fresh:
            self.reason = "stale_seq"
        elif not self.armed:
            self.reason = "disarmed"
        elif self.deadline_ms is not None:
            self.reason = "busy"
        else:
            self.motion = op
            self.deadline_ms = now_ms + duration
            self.reason = "started"
        return self._snapshot()


def run(stream, out):
    robot = MockActuator()
    for line_no, line in enumerate(stream, 1):
        try:
            record = json.loads(line)
            op = record.pop("event")
            now = record.pop("now_ms")
            if op == "safety":
                result = robot.update_safety(now, **record)
            elif op == "command":
                result = robot.command(now, record)
            elif op == "arm" and not record:
                result = robot.arm(now)
            elif op == "tick" and not record:
                result = robot.tick(now)
            else:
                raise ValueError("unknown event or fields")
        except (ValueError, AttributeError, KeyError, TypeError) as exc:
            raise ValueError(f"invalid replay event on line {line_no}: {exc}") from exc
        print(json.dumps(result), file=out)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("events", nargs="?", type=argparse.FileType("r"), default=sys.stdin)
    try:
        run(parser.parse_args().events, sys.stdout)
    except ValueError as error:
        parser.exit(2, f"{error}\n")
