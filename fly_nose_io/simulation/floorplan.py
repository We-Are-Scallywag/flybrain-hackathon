"""Run a controller in a metric rectangular room. Writes the full trial as JSON."""
import argparse
import json
import math
from pathlib import Path

from fly_nose_io.simulation.room import Room, TARGET, obstacle_at, run_trial, scripted_probe


def vector(value, size, label):
    if not (isinstance(value, list) and len(value) == size
            and all(type(v) in (float, int) and math.isfinite(v) for v in value)):
        raise ValueError(f"{label} must contain {size} finite numbers")
    return tuple(value)


def load_room(path):
    spec = json.loads(path.read_text())
    keys = {"name", "geometry_source", "size_xy_m", "start_xy_m", "start_heading_rad",
            "target_xy_m", "decoy_xy_m", "obstacles_xyxy_m"}
    if not isinstance(spec, dict) or spec.keys() != keys:
        raise ValueError(f"expected a room object with fields {', '.join(sorted(keys))}")
    if not isinstance(spec["name"], str) or not spec["name"].strip():
        raise ValueError("name must be a nonempty string")
    if spec["geometry_source"] not in ("illustrative", "estimated", "measured"):
        raise ValueError("use illustrative, estimated or measured for geometry_source")
    size = vector(spec["size_xy_m"], 2, "size_xy_m")
    if min(size) <= 0:
        raise ValueError("room dimensions must be positive")
    points = {key: vector(spec[key], 2, key) for key in ("start_xy_m", "target_xy_m", "decoy_xy_m")}
    if any(not (0 <= x <= size[0] and 0 <= y <= size[1]) for x, y in points.values()):
        raise ValueError("start, target and decoy must lie within the room")
    if not isinstance(spec["obstacles_xyxy_m"], list):
        raise ValueError("obstacles_xyxy_m must be an array")
    obstacles = tuple(vector(box, 4, "obstacle") for box in spec["obstacles_xyxy_m"])
    if any(not (0 <= x0 < x1 <= size[0] and 0 <= y0 < y1 <= size[1])
           for x0, y0, x1, y1 in obstacles):
        raise ValueError("each obstacle needs ordered corners inside the room")
    angle = spec["start_heading_rad"]
    if type(angle) not in (float, int) or not math.isfinite(angle):
        raise ValueError("start_heading_rad must be finite")
    room = Room(name=spec["name"], geometry_source=spec["geometry_source"],
                size_xy_m=size, **points, start_heading_rad=angle, obstacles_xyxy_m=obstacles,
                horizon_ms=15000)
    if obstacle_at(room, room.start_xy_m):
        raise ValueError("start is too close to furniture or a room boundary")
    return room


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("map", type=Path)
    parser.add_argument("--controller", choices=("scripted", "circuit"), default="scripted")
    parser.add_argument("--controller-version", help="revision of the circuit code on PYTHONPATH")
    args = parser.parse_args()
    try:
        room = load_room(args.map)
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    policy = scripted_probe
    if args.controller == "circuit":
        from fly_nose.model import FlyNose, load_variant
        from fly_nose_io.integration.circuit import CircuitPolicy
        policy = CircuitPolicy(FlyNose(load_variant("connectome"), seed=0), TARGET)
    version = args.controller_version or ("1" if args.controller == "scripted" else "unspecified")
    trial = run_trial(room, policy, controller_name=args.controller, controller_version=version)
    trial["environment"]["radio_source"] = "synthetic distance-only field"
    print(json.dumps(trial, allow_nan=False))


if __name__ == "__main__":
    main()
