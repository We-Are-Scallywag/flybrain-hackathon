"""Intent-only supervised clear-lane controller. All times are trial-relative monotonic ms.

The caller owns live acquisition, contemporaneous operator clear, co-travelling receiver,
an independent native bounded-gait deadline and stop confirmation. No public file/replay
input is provided. A source string is a provenance assertion by that trusted adapter.
step consumes time-aligned 500 ms reducer outputs for both explicitly enrolled services.
poll runs between windows, including during a lease. After actual stop evidence call
acknowledge_stop with the original forward sequence. A stop intent alone is not evidence.
Terminal reasons latch until a human starts a new trial. Arrival requires separate observation.
"""

import math

from fly_nose_io.replay import canonical

PHYSICAL_SOURCES = frozenset(("physical-linux", "physical-xiao"))
WINDOW_MS = 500
PULSE_MS = 250
MAX_WINDOW_DELAY_MS = 250
TEACH_LISTEN_MS = 4000
STOP_ACK_WAIT_MS = 1000
FALL_DB = 3.0
OBS_FIELDS = frozenset(
    (
        "timestamp_ms",
        "target_id",
        "median_rssi_dbm",
        "packet_count",
        "window_ms",
        "last_packet_age_ms",
        "heading_rad",
        "heading_valid",
        "obstacle",
        "stop",
        "source",
        "trial_tag",
    )
)


def _winner(values, threshold):
    target, decoy = values
    qualifying = [v is not None and v >= threshold for v in values]
    if not any(qualifying):
        return "abstain"
    if all(qualifying) and target == decoy:
        return "tie"
    if qualifying[0] and (not qualifying[1] or target > decoy):
        return "target"
    return "decoy"


class LiveSearch:
    """Forward-only experimental policy, with shadow strongest-RSSI and exact selectors."""

    def __init__(
        self,
        target,
        decoy,
        model,
        *,
        trial_tag,
        source,
        forward_verified,
        receiver_with_robot,
        max_commands=3,
        max_trial_ms=10000,
    ):
        if canonical(target) == canonical(decoy):
            raise ValueError("enroll distinct target and decoy UUIDs")
        if (
            source not in PHYSICAL_SOURCES
            or not isinstance(trial_tag, str)
            or not trial_tag.strip()
        ):
            raise ValueError("live physical adapter and nonempty trial tag required")
        if type(max_commands) is not int or not 1 <= max_commands <= 3:
            raise ValueError("expected 1..3 forward commands")
        if type(max_trial_ms) is not int or not 1000 <= max_trial_ms <= 10000:
            raise ValueError("expected trial budget 1000..10000 ms")
        self.ids = (target, decoy)
        self.model = model
        self.trial_tag = trial_tag
        self.source = source
        self.forward_verified = forward_verified
        self.receiver_with_robot = receiver_with_robot
        self.max_commands = max_commands
        self.max_trial_ms = max_trial_ms
        self.last_now = 0
        self.last_end = 0
        self.teaching_end = None
        self.terminal_reason = None
        self.next_seq = 0
        self.outstanding = None
        self.deadline = None
        self.issued_expiry_stop = False
        self.forward_count = 0
        self.previous_level = None
        self.observed = {}

    def _report(self, reason, action=None):
        return {
            "trial_tag": self.trial_tag,
            "source": self.source,
            "evidence": "controller_intent_only",
            "reason": reason,
            "terminal": self.terminal_reason is not None,
            "action": action,
            "selected": self.observed.get("selected"),
            "strongest": self.observed.get("strongest"),
            "exact": self.observed.get("exact"),
            "error_type": self.observed.get("error_type"),
            "similarities": self.observed.get("similarities"),
            "median_rssi_dbm": self.observed.get("levels"),
            "end_ms": self.last_end,
            "teaching_end_ms": self.teaching_end,
            "forward_count": self.forward_count,
            "pending_forward_seq": self.outstanding,
            "lease_deadline_ms": self.deadline,
            "dispatch_not_after_ms": min(
                self.last_end + MAX_WINDOW_DELAY_MS, self.max_trial_ms - PULSE_MS
            )
            if action and action["action"] == "forward"
            else None,
        }

    def _action(self, name, duration):
        action = {"action": name, "duration_ms": duration, "seq": self.next_seq}
        self.next_seq += 1
        return action

    def _end(self, reason):
        if self.terminal_reason is not None:
            return self._report(self.terminal_reason)
        self.terminal_reason = reason
        return self._report(reason, self._action("stop", 0))

    def _guard(self, now, clear):
        if self.terminal_reason is not None:
            return self._report(self.terminal_reason)
        if type(now) is not int or now < self.last_now:
            return self._end("clock_fault")
        self.last_now = now
        if clear is not True:
            return self._end("operator_stop")
        if self.receiver_with_robot is not True:
            return self._end("receiver_not_travelling")
        if self.forward_verified is not True:
            return self._end("forward_unverified")
        if now >= self.max_trial_ms:
            return self._end("trial_budget")
        if now - self.last_end > WINDOW_MS + MAX_WINDOW_DELAY_MS:
            return self._end("window_stream_stale")
        if self.teaching_end is None and now >= TEACH_LISTEN_MS:
            return self._end("teaching_timeout")
        if self.outstanding is not None and now >= self.deadline + STOP_ACK_WAIT_MS:
            return self._end("stop_unconfirmed")
        return None

    def _lease(self, now):
        if self.outstanding is None:
            return None
        if now >= self.deadline and not self.issued_expiry_stop:
            self.issued_expiry_stop = True
            return self._report("lease_expired", self._action("stop", 0))
        return self._report("awaiting_stop_confirmation")

    def poll(self, now_ms, *, operator_clear):
        """Call from a live watchdog loop even when the radio receives no reports."""
        return (
            self._guard(now_ms, operator_clear)
            or self._lease(now_ms)
            or self._report("listening")
        )

    def acknowledge_stop(self, seq, now_ms):
        """A positive native stop indication pertaining to this pulse, never its request echo."""
        if self.terminal_reason is not None:
            return self._report(self.terminal_reason)
        if type(now_ms) is not int or now_ms < self.last_now:
            return self._end("clock_fault")
        if type(seq) is not int or self.outstanding is None or seq != self.outstanding:
            return self._end("unmatched_stop_confirmation")
        self.last_now = now_ms
        if now_ms >= self.deadline + STOP_ACK_WAIT_MS:
            return self._end("stop_unconfirmed")
        self.outstanding = self.deadline = None
        if self.forward_count >= self.max_commands:
            return self._end("command_budget")
        return self._report("stop_confirmed")

    def _valid(self, obs, identity, end):
        if (
            not isinstance(obs, dict)
            or obs.get("target_id") != identity
            or not OBS_FIELDS.issuperset(obs)
        ):
            return False
        if (
            obs.get("source", self.source) != self.source
            or obs.get("trial_tag", self.trial_tag) != self.trial_tag
        ):
            return False
        if (
            type(obs.get("timestamp_ms")) is not int
            or obs["timestamp_ms"] != end
            or type(obs.get("window_ms")) is not int
            or obs["window_ms"] != WINDOW_MS
        ):
            return False
        count, level, age = (
            obs.get("packet_count"),
            obs.get("median_rssi_dbm"),
            obs.get("last_packet_age_ms"),
        )
        if (
            type(count) is not int
            or count < 0
            or "last_packet_age_ms" not in obs
            or "median_rssi_dbm" not in obs
        ):
            return False
        if count == 0:
            return level is None and (
                age is None or (type(age) is int and WINDOW_MS <= age <= end)
            )
        return (
            type(level) in (float, int)
            and math.isfinite(level)
            and -127 <= level <= 20
            and type(age) is int
            and 0 < age <= WINDOW_MS
        )

    def step(self, now_ms, target_obs, decoy_obs, *, operator_clear, source, trial_tag):
        guard = self._guard(now_ms, operator_clear)
        if guard:
            return guard
        if source != self.source or trial_tag != self.trial_tag:
            return self._end("provenance_mismatch")
        end = self.last_end + WINDOW_MS
        if not end <= now_ms <= end + MAX_WINDOW_DELAY_MS:
            return self._end("window_clock_fault")
        pair = (target_obs, decoy_obs)
        if not all(self._valid(o, s, end) for o, s in zip(pair, self.ids, strict=True)):
            return self._end("invalid_window")
        self.last_end = end
        levels = [o["median_rssi_dbm"] for o in pair]
        self.observed = {
            "levels": levels,
            "strongest": _winner(levels, -127),
            "exact": "target" if levels[0] is not None else "abstain",
        }
        if any(
            o.get("stop") is not False or o.get("obstacle") is not False for o in pair
        ):
            return self._end("obstacle_or_unknown_clearance")
        if levels[0] is None:
            if self.teaching_end is None:
                return self._report("waiting_for_target")
            return self._end("target_missing")

        if target_obs["last_packet_age_ms"] + now_ms - end > WINDOW_MS:
            return self._end("target_stale")
        if (
            levels[1] is not None
            and decoy_obs["last_packet_age_ms"] + now_ms - end > WINDOW_MS
        ):
            return self._end("decoy_stale")
        try:
            return self._infer(now_ms, end, levels)
        except Exception as exc:  # noqa: BLE001 -- fail-closed boundary around inference
            # Numerical, model and dependency failures must revoke any in-flight movement.
            self.observed["error_type"] = type(exc).__name__
            return self._end("circuit_error")

    def _infer(self, now_ms, end, levels):
        from fly_nose.encoder import Advert

        adverts = [
            Advert(("uuid:" + s,), v) if v is not None else None
            for s, v in zip(self.ids, levels, strict=True)
        ]
        if self.teaching_end is None:
            self.model.learn([adverts[0]])
            if not self.model.pattern.any():
                return self._report("teaching_inactive")
            self.teaching_end = end
            self.previous_level = levels[0]
            return self._report("taught")
        scores = [
            self.model.sniff([ad]).approach if ad is not None else None
            for ad in adverts
        ]
        if any(
            v is not None and (not math.isfinite(v) or not 0 <= v <= 1.000001)
            for v in scores
        ):
            return self._end("invalid_circuit_score")
        selection = _winner(scores, 0.5)
        self.observed.update(selected=selection, similarities=scores)
        if selection != "target":
            return self._end("target_not_selected")
        if self.forward_count and levels[0] <= self.previous_level - FALL_DB:
            return self._end("target_trend_falling")
        lease = self._lease(now_ms)
        if lease:
            return lease
        if (
            self.forward_count >= self.max_commands
            or now_ms + PULSE_MS > self.max_trial_ms
        ):
            return self._end("command_or_time_budget")
        self.previous_level = levels[0]
        self.forward_count += 1
        action = self._action("forward", PULSE_MS)
        self.outstanding = action["seq"]
        self.deadline = now_ms + PULSE_MS
        self.issued_expiry_stop = False
        return self._report("target_selected_forward", action)
