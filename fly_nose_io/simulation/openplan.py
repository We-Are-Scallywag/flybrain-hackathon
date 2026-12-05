"""Run a virtual trial against a single-floor OpenPlan3D project package.

Coordinates match the metric DXF, x=plan.x, y=-plan.y. The operator supplies a
rectangular trial arena because room labels may have no boundary polygons.
Doors are solid unless --doors-open is supplied. Furniture fills its entire
footprint. All poses, radio reports, and motion are simulated.
"""
import argparse
import hashlib
import json
import math
from dataclasses import dataclass
from pathlib import Path
from zipfile import ZipFile, BadZipFile

from fly_nose_io.simulation.room import Room, TARGET, run_trial, scripted_probe


def number(value, *, positive=False):
    if type(value) not in (float, int) or not math.isfinite(value) or (positive and value <= 0):
        raise ValueError(f"invalid geometry value {value!r}")
    return value


def xy(point):
    return number(point["x"]), -number(point["y"])


@dataclass(frozen=True)
class Box:
    cx: float
    cy: float
    angle_rad: float
    width: float
    depth: float

    def clearance(self, x, y):
        c, s = math.cos(self.angle_rad), math.sin(self.angle_rad)
        dx, dy = x - self.cx, y - self.cy
        u = max(abs(dx*c + dy*s) - self.width/2, 0)
        v = max(abs(dy*c - dx*s) - self.depth/2, 0)
        return math.hypot(u, v)


def obstacles(plan, doors_open=False):
    if plan["statistics"]["units"] != "metres" or len(plan["levels"]) != 1:
        raise ValueError("expected one floor in metres")
    level = plan["levels"][0]["index"]
    walls = {w["id"]: w for w in plan["walls"]}
    if not walls or len(walls) != len(plan["walls"]):
        raise ValueError("expected walls with unique IDs")
    gaps = {key: [] for key in walls}
    for opening in plan["openings"]:
        kind, wid = opening["kind"], opening["wallID"]
        if kind not in ("door", "opening", "window") or wid not in walls:
            raise ValueError("unknown opening type or wall reference")
        pos = number(opening["position"])
        width = number(opening["width"], positive=True)
        if not 0 <= pos <= 1:
            raise ValueError("opening position outside wall")
        if kind == "opening" or (kind == "door" and doors_open):
            gaps[wid].append((pos, width))

    boxes = []
    for wid, wall in walls.items():
        if wall["level"] != level:
            raise ValueError("wall on unknown floor")
        ax, ay = xy(wall["start"])
        bx, by = xy(wall["end"])
        length = number(math.hypot(bx-ax, by-ay), positive=True)
        thickness = number(wall["thickness"], positive=True)
        angle = math.atan2(by-ay, bx-ax)
        # Openings are centered at fractional distance from wall.start.
        cuts = sorted((max(0, p*length-w/2), min(length, p*length+w/2)) for p, w in gaps[wid])
        start = 0.0
        for left, right in [*cuts, (length, length)]:
            if left > start:
                mid = (left+start)/(2*length)
                boxes.append(Box(ax+(bx-ax)*mid, ay+(by-ay)*mid, angle, left-start, thickness))
            start = max(start, right)
    for obj in plan["furniture"]:
        if obj["level"] != level:
            raise ValueError("furniture on unknown floor")
        boxes.append(Box(*xy(obj["center"]), -number(obj["angle"]),
                         number(obj["width"], positive=True), number(obj["depth"], positive=True)))
    return boxes


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("package", type=Path)
    p.add_argument("--arena", required=True, nargs=4, type=float, metavar=("XMIN", "YMIN", "XMAX", "YMAX"))
    for pose in ("start", "target", "decoy"):
        p.add_argument(f"--{pose}", required=True, nargs=2, type=float, metavar=("X", "Y"))
    p.add_argument("--heading-rad", required=True, type=float, help="counterclockwise from +x")
    p.add_argument("--doors-open", action="store_true", help="treat door cutouts as traversable")
    p.add_argument("--controller", choices=("scripted", "circuit"), default="scripted")
    p.add_argument("--controller-version", default="unspecified")
    args = p.parse_args()
    try:
        with ZipFile(args.package) as z:
            manifest = json.loads(z.read("manifest.json"))
            if manifest["format"] != "openplan3d-project" or manifest["version"] != 1:
                raise ValueError("unsupported package format or version")
            plan = json.loads(z.read("plan.json"))
        boxes = obstacles(plan, args.doors_open)
        left, bottom, right, top = map(number, args.arena)
        if left >= right or bottom >= top:
            raise ValueError("invalid arena corners")
        wall_ends = [xy(w[end]) for w in plan["walls"] for end in ("start", "end")]
        xs, ys = zip(*wall_ends)
        if left < min(xs) or right > max(xs) or bottom < min(ys) or top > max(ys):
            raise ValueError("arena extends beyond captured wall coordinate range")
        for pose in (args.start, args.target, args.decoy):
            x, y = map(number, pose)
            if not (left < x < right and bottom < y < top):
                raise ValueError("scenario positions must lie inside the chosen arena")
        room = Room(name=manifest["title"], size_xy_m=(right-left, top-bottom),
                    start_xy_m=tuple(args.start), start_heading_rad=number(args.heading_rad),
                    target_xy_m=tuple(args.target), decoy_xy_m=tuple(args.decoy),
                    horizon_ms=15000, geometry_source="OpenPlan3D capture")
    except (BadZipFile, OSError, ValueError, TypeError, KeyError, IndexError) as exc:
        p.error(str(exc))

    def blocked(room, position):
        x, y = position
        return (min(x-left, right-x, y-bottom, top-y) <= room.obstacle_margin_m or
                any(box.clearance(x, y) <= room.obstacle_margin_m for box in boxes))

    if blocked(room, args.start):
        p.error("start overlaps a captured obstacle or trial boundary margin")

    policy = scripted_probe
    if args.controller == "circuit":
        from fly_nose.model import FlyNose, load_variant
        from fly_nose_io.integration.circuit import CircuitPolicy
        policy = CircuitPolicy(FlyNose(load_variant("connectome"), seed=0), TARGET)
    trial = run_trial(room, policy, controller_name=args.controller,
                      controller_version=args.controller_version, obstacle_sensor=blocked)
    trial["environment"].update(arena_xyxy_m=args.arena, doors_open=args.doors_open,
                                pose_source="scenario", coordinate_frame="x=plan.x, y=-plan.y",
                                package_sha256=hashlib.sha256(args.package.read_bytes()).hexdigest(),
                                radio_source="synthetic distance-only field")
    print(json.dumps(trial, allow_nan=False))


if __name__ == "__main__":
    main()
