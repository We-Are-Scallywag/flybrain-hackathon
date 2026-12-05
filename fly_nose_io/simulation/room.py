"""Deterministic synthetic room, radio field, point motion and trial records."""
import json
import math
from dataclasses import asdict, dataclass

from fly_nose_io.actuator.mock import MockActuator
from fly_nose_io.replay import windows


TARGET = "00000000-0000-4000-8000-000000000001"
DECOY = "00000000-0000-4000-8000-000000000002"
WINDOW_MS = 500
STEP_MS = 50


@dataclass(frozen=True)
class Room:
    """Room geometry in meters, with synthetic motion and radio parameters."""
    name: str = "arrival"
    size_xy_m: tuple = (3.0, 2.0)
    start_xy_m: tuple = (0.5, 1.0)
    target_xy_m: tuple = (1.22, 1.0)
    decoy_xy_m: tuple = (0.6, 0.95)
    success_radius_m: float = 0.07
    forward_m_s: float = 0.6
    turn_rad_s: float = math.pi
    obstacle_margin_m: float = 0.12
    wall_x_m: float | None = None  # Optional wall spanning the room's height.
    target_off_ms: int | None = None
    horizon_ms: int = 3500
    start_heading_rad: float = 0.0
    obstacles_xyxy_m: tuple = ()
    geometry_source: str = "illustrative"


ROOMS = (Room(), Room(name="obstacle", wall_x_m=0.83),
         Room(name="loss", target_off_ms=500), Room(name="lease"))


def scripted_probe(observation):
    """Request one forward lease per window, even during signal loss."""
    return {"action": "forward", "duration_ms": WINDOW_MS}


def single_probe(observation):
    """Send one short request, then simulate a silent host."""
    if observation["timestamp_ms"] == WINDOW_MS:
        return {"action": "forward", "duration_ms": 175}
    return None


def packet(t, session, xy, source, peak_dbm):
    # This smooth field is an arbitrary test function. No measured RF constants.
    strength = peak_dbm - round(20 * math.dist(xy, source))
    return {"type": "packet", "timestamp_ms": t, "session_id": session,
            "rssi_dbm": max(-127, strength)}


def obstacle_at(room, xy):
    x, y = xy
    clearance = min(x, y, room.size_xy_m[0] - x, room.size_xy_m[1] - y)
    if room.wall_x_m is not None:
        clearance = min(clearance, abs(room.wall_x_m - x))
    for left, bottom, right, top in room.obstacles_xyxy_m:
        dx = max(left - x, 0.0, x - right)
        dy = max(bottom - y, 0.0, y - top)
        clearance = min(clearance, math.hypot(dx, dy))
    return clearance <= room.obstacle_margin_m


def run_trial(room, controller, *, controller_name, controller_version, obstacle_sensor=obstacle_at):
    """Call controller(observation) each window for an action/duration dict or None."""
    actuator = MockActuator()
    state = actuator.tick(0)
    x, y = room.start_xy_m
    heading = room.start_heading_rad % math.tau
    rows = [{"type": "tick", "timestamp_ms": 0}]
    observations, actions, trace, interventions = [], [], [], []
    arrival = None
    path = 0.0
    wrong_locks = 0
    signal_ok = False
    previous_override = None
    for t in range(0, room.horizon_ms + 1, STEP_MS):
        # Integrate only the part of the previous slice covered by a live lease.
        if state["motion"] != "stop":
            begin = t - STEP_MS
            dt = (min(t, state["deadline_ms"], state["safe_until_ms"]) - begin) / 1000
            if state["motion"] == "forward":
                distance = dt * room.forward_m_s
                x += distance * math.cos(heading)
                y += distance * math.sin(heading)
                path += distance
            else:
                sign = 1 if state["motion"] == "left" else -1
                heading = (heading + sign * dt * room.turn_rad_s) % math.tau
        state = actuator.tick(t)
        obstacle = obstacle_sensor(room, (x, y))
        reached = math.dist((x, y), room.target_xy_m) <= room.success_radius_m
        if reached:
            arrival = t
        observation = None
        if t and t % WINDOW_MS == 0:
            rows.append({"type": "tick", "timestamp_ms": t})
            observation = list(windows(rows, TARGET, [TARGET, DECOY], window_ms=WINDOW_MS))[-1]
            # These channels come from independent, synthetic local sensors.
            observation.update(heading_rad=heading, heading_valid=True, obstacle=obstacle, stop=reached)
            observations.append(observation)
            signal_ok = observation["target_id"] == TARGET and observation["packet_count"] > 0
            # Ground-truth audit for a decoy-only window attributed to the target.
            target_present = any(row["type"] == "packet" and row["session_id"] == TARGET
                                 and t - WINDOW_MS <= row["timestamp_ms"] < t for row in rows)
            if observation["packet_count"] and (not target_present or observation["target_id"] != TARGET):
                wrong_locks += 1

        state = actuator.update_safety(t, obstacle=obstacle, stop=reached, signal_ok=signal_ok)
        override = state["reason"] if state["safe_until_ms"] is None else None
        if override and override != previous_override and (observations or reached):
            interventions.append({"timestamp_ms": t, "reason": override})
        previous_override = override if observations else None
        if observation is not None and not reached:
            payload = controller(observation.copy())
            if payload is not None:
                if not actions:
                    actuator.arm(t)
                command = {**payload, "seq": len(actions)}
                state = actuator.command(t, command)
                actions.append({"timestamp_ms": t, **command, "motion": state["motion"],
                                "reason": state["reason"]})
        trace.append({"timestamp_ms": t, "xy_m": (x, y), "motion": state["motion"],
                      "reason": state["reason"], "heading_rad": heading})

        if reached or t == room.horizon_ms:
            break
        if t % 100 == 50:
            if room.target_off_ms is None or t < room.target_off_ms:
                rows.append(packet(t, TARGET, (x, y), room.target_xy_m, -48))
            rows.append(packet(t, DECOY, (x, y), room.decoy_xy_m, -25))

    return {"synthetic": True, "controller": controller_name, "controller_version": controller_version,
            "environment": {"synthetic": True, **asdict(room)}, "start_xy_m": room.start_xy_m,
            "target_xy_m": room.target_xy_m, "success_radius_m": room.success_radius_m,
            "observations": observations, "actions": actions, "success": arrival is not None,
            "arrival_time_ms": arrival, "path_length_m": path, "wrong_target_locks": wrong_locks,
            "interventions": interventions, "raw_rows": rows, "trace": trace}


def demo_trials():
    for room in ROOMS:
        controller = single_probe if room.name == "lease" else scripted_probe
        yield run_trial(room, controller, controller_name=controller.__name__, controller_version="1")


if __name__ == "__main__":
    for trial in demo_trials():
        print(json.dumps({"synthetic": True, "room": trial["environment"]["name"],
                          "success": trial["success"], "arrival_time_ms": trial["arrival_time_ms"],
                          "path_length_m": round(trial["path_length_m"], 4),
                          "wrong_target_locks": trial["wrong_target_locks"],
                          "interventions": trial["interventions"]}))
