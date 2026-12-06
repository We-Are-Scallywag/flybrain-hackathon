"""Compare the unchanged controller and two controls on predeclared captured-room starts."""
import argparse
import copy
import hashlib
import json
import math
from collections import Counter
from pathlib import Path
from types import SimpleNamespace
from zipfile import ZipFile

from fly_nose.model import FlyNose, load_variant
from fly_nose_io.integration.circuit import CircuitPolicy
from fly_nose_io.simulation.openplan import obstacles
from fly_nose_io.simulation.room import Room, TARGET, run_trial


class RSSIProbe:
    """One forward probe per decision, one left turn after each falling forward probe."""
    def __init__(self):
        self.previous = None
        self.last_action = None

    def __call__(self, observation):
        level = observation["median_rssi_dbm"]
        if level is None:
            return {"action": "stop", "duration_ms": 0}
        previous, self.previous = self.previous, level
        if previous is None:
            return None  # Match the circuit's single teaching window.
        action = "left" if self.last_action == "forward" and level < previous else "forward"
        self.last_action = action
        return {"action": action, "duration_ms": 250}


class PresenceOnly:
    """Keep enrollment, teaching and surge/cast; replace neural similarity by presence."""
    def learn(self, adverts):
        pass

    def sniff(self, adverts):
        return SimpleNamespace(approach=float(bool(adverts)))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("package", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    with ZipFile(args.package) as project:
        boxes = obstacles(json.loads(project.read("plan.json")), doors_open=False)
    left, bottom, right, top = arena = (-1.39, 3.61, 5.02, 9.60)

    def blocked(room, xy):
        x, y = xy
        gap = min(x-left, right-x, y-bottom, top-y, *(b.clearance(x, y) for b in boxes))
        return gap <= room.obstacle_margin_m

    model = FlyNose(load_variant("connectome"), seed=0)
    target = (1, 7)
    decoy = (0, 5)
    starts = [(0, 7), (1, 6)]
    observations = []
    for start in starts:
        for angle in range(0, 360, 45):
            room = Room(name="captured floor", size_xy_m=(right-left, top-bottom),
                        start_xy_m=start, start_heading_rad=math.radians(angle),
                        target_xy_m=target, decoy_xy_m=decoy, horizon_ms=15_000,
                        geometry_source="OpenPlan3D")
            if any(blocked(room, xy) for xy in (start, target, decoy)):
                raise ValueError(f"invalid geometry for {start}")
            controllers = [
                ("circuit", CircuitPolicy(copy.copy(model), TARGET)),
                ("rssi_probe", RSSIProbe()),
                ("presence_only", CircuitPolicy(PresenceOnly(), TARGET)),
            ]
            results = {}
            for name, policy in controllers:
                run = run_trial(room, policy, controller_name=name, controller_version="diagnostic-1",
                                obstacle_sensor=blocked)
                results[name] = {
                    "arrived": run["success"], "arrival_ms": run["arrival_time_ms"],
                    "path_m": round(run["path_length_m"], 6),
                    "minimum_distance_m": round(min(math.dist(target, row["xy_m"]) for row in run["trace"]), 6),
                    "interventions": run["interventions"],
                    "actions": dict(Counter(row["action"] for row in run["actions"])),
                    "decision_trace_sha256": hashlib.sha256(json.dumps(run["actions"], sort_keys=True).encode()).hexdigest(),
                }
            observations.append({"start": start, "heading_deg": angle, "controllers": results})
    result = {
        "version": "ed6d4f4", "arena": arena, "target": target, "decoy": decoy,
        "window_ms": 500, "lease_ms": 250, "trial_limit_ms": 15000,
        "arrival_radius_m": room.success_radius_m, "robot_speed_m_s": room.forward_m_s,
        "turn_rad_s": room.turn_rad_s, "obstacle_margin_m": room.obstacle_margin_m,
        "package_sha256": hashlib.sha256(args.package.read_bytes()).hexdigest(),
        "summary": {name: sum(row["controllers"][name]["arrived"] for row in observations)
                    for name, _ in controllers},
        "paired_starts": len(observations),
        "same_circuit_and_presence_action_traces": sum(
            row["controllers"]["circuit"]["decision_trace_sha256"] ==
            row["controllers"]["presence_only"]["decision_trace_sha256"] for row in observations),
        "trials": observations,
    }
    args.output.write_text(json.dumps(result, indent=2) + "\n")
    print(result["summary"], "paired starts:", len(observations), "matching traces:",
          result["same_circuit_and_presence_action_traces"])


if __name__ == "__main__":
    main()
