"""Shared helpers: ARKit <-> Unreal transform, RoomPlan JSON reader.

ARKit world space: metres, +Y up, right-handed, -Z is the camera's forward.
Unreal world space: centimetres, +Z up, left-handed, +X is actor forward.

We adopt ONE mapping and use it everywhere so top-down views line up:

    unreal.x_cm =  arkit.x_m * 100
    unreal.y_cm = -arkit.z_m * 100     # negate z to flip handedness
    unreal.z_cm =  arkit.y_m * 100

A floor-plane direction (dx_arkit, dz_arkit) becomes (dx_arkit, -dz_arkit) in
Unreal, so a yaw angle maps as:

    yaw_unreal_rad = atan2(-sin_arkit, cos_arkit)   # i.e. negate the sin term

That is `yaw_ue = -yaw_arkit` when yaw is measured as atan2(dz, dx) in ARKit
and as atan2(y, x) in Unreal.
"""

from __future__ import annotations

import json
import math
from dataclasses import dataclass
from pathlib import Path


SCAN_DIR = Path(__file__).resolve().parents[2] / "scans" / "hackathon-room-2026-12-05" / "Room"
ROOM_JSON = SCAN_DIR / "rooms" / "room-0.json"


def arkit_point_to_unreal(x_m: float, y_m: float, z_m: float) -> tuple[float, float, float]:
    """ARKit metres -> Unreal centimetres."""
    return x_m * 100.0, -z_m * 100.0, y_m * 100.0


def arkit_floor_to_unreal(x_m: float, z_m: float, up_m: float = 0.0) -> tuple[float, float, float]:
    """Floor-plane (x, z) from ARKit -> Unreal (x, y, z) in cm, with optional height."""
    return x_m * 100.0, -z_m * 100.0, up_m * 100.0


def arkit_yaw_to_unreal_deg(dx_arkit: float, dz_arkit: float) -> float:
    """Yaw in Unreal degrees from an ARKit floor-plane direction vector.

    Unreal rotation uses yaw around +Z, measured from +X towards +Y.
    """
    return math.degrees(math.atan2(-dz_arkit, dx_arkit))


@dataclass
class WallBox:
    x_cm: float
    y_cm: float
    z_cm: float
    yaw_deg: float
    length_cm: float
    height_cm: float
    thickness_cm: float


@dataclass
class FurnitureBox:
    x_cm: float
    y_cm: float
    z_cm: float
    yaw_deg: float
    width_cm: float
    height_cm: float
    depth_cm: float
    category: str


@dataclass
class Section:
    label: str
    x_cm: float
    y_cm: float


@dataclass
class Venue:
    walls: list[WallBox]
    furniture: list[FurnitureBox]
    sections: list[Section]
    floor_outline_cm: list[tuple[float, float]]
    bounds_cm: tuple[float, float, float, float]  # minx, miny, maxx, maxy


def _decompose_transform(transform: list[float]) -> tuple[tuple[float, float, float], tuple[float, float, float], tuple[float, float, float]]:
    """ARKit 4x4 column-major stored flat -> (centre_xyz_m, local_x_xyz, local_z_xyz)."""
    # When reshaped as (4,4) with reshape, stored column i becomes row i.
    m = transform
    # rows of the reshape: row 0 = column 0 of the matrix = local x axis.
    local_x = (m[0], m[1], m[2])
    local_z = (m[8], m[9], m[10])
    centre = (m[12], m[13], m[14])
    return centre, local_x, local_z


WALL_THICKNESS_M = 0.08


def load_venue(path: Path = ROOM_JSON) -> Venue:
    d = json.loads(path.read_text())
    walls: list[WallBox] = []
    furniture: list[FurnitureBox] = []
    sections: list[Section] = []

    # RoomPlan's world origin is at the phone's starting height, not the floor.
    # Shift so the floor plane sits at Unreal Z=0: use the floor transform's y.
    floor_y_m = d["floors"][0]["transform"][13]
    floor_offset_cm = -floor_y_m * 100.0  # amount to add to every Unreal z

    for w in d.get("walls", []):
        centre, local_x, _ = _decompose_transform(w["transform"])
        length_m, height_m, _ = w["dimensions"]
        x_cm, y_cm, z_cm = arkit_point_to_unreal(centre[0], centre[1], centre[2])
        z_cm += floor_offset_cm  # RoomPlan wall centre is already at mid-height
        yaw_deg = arkit_yaw_to_unreal_deg(local_x[0], local_x[2])
        walls.append(WallBox(
            x_cm=x_cm, y_cm=y_cm, z_cm=z_cm,
            yaw_deg=yaw_deg,
            length_cm=length_m * 100.0,
            height_cm=height_m * 100.0,
            thickness_cm=WALL_THICKNESS_M * 100.0,
        ))

    for o in d.get("objects", []):
        centre, local_x, _ = _decompose_transform(o["transform"])
        width_m, height_m, depth_m = o["dimensions"]
        x_cm, y_cm, z_cm = arkit_point_to_unreal(centre[0], centre[1], centre[2])
        z_cm += floor_offset_cm
        yaw_deg = arkit_yaw_to_unreal_deg(local_x[0], local_x[2])
        category = next(iter(o.get("category", {"unknown": {}}).keys()), "unknown")
        furniture.append(FurnitureBox(
            x_cm=x_cm, y_cm=y_cm, z_cm=z_cm,
            yaw_deg=yaw_deg,
            width_cm=width_m * 100.0,
            height_cm=height_m * 100.0,
            depth_cm=depth_m * 100.0,
            category=category,
        ))

    for s in d.get("sections", []):
        cx_cm, cy_cm, _ = arkit_floor_to_unreal(s["center"][0], s["center"][2])
        sections.append(Section(label=s["label"], x_cm=cx_cm, y_cm=cy_cm))

    # Floor polygon corners are in the floor's local frame; we skip them and
    # instead compute an axis-aligned bounds box from the walls, which is
    # plenty for a ground plane and camera framing.
    xs: list[float] = []
    ys: list[float] = []
    for wb in walls:
        cx, cy = wb.x_cm, wb.y_cm
        # endpoints along the wall yaw
        yaw_rad = math.radians(wb.yaw_deg)
        dx = 0.5 * wb.length_cm * math.cos(yaw_rad)
        dy = 0.5 * wb.length_cm * math.sin(yaw_rad)
        xs.extend([cx - dx, cx + dx])
        ys.extend([cy - dy, cy + dy])
    if not xs:
        xs = [-1000.0, 1000.0]
        ys = [-1000.0, 1000.0]
    bounds = (min(xs), min(ys), max(xs), max(ys))
    return Venue(walls=walls, furniture=furniture, sections=sections,
                 floor_outline_cm=[], bounds_cm=bounds)


if __name__ == "__main__":
    venue = load_venue()
    print(f"walls: {len(venue.walls)}")
    print(f"furniture: {len(venue.furniture)}")
    print(f"sections: {[(s.label, round(s.x_cm), round(s.y_cm)) for s in venue.sections]}")
    print(f"bounds_cm: {tuple(round(v) for v in venue.bounds_cm)}")
    for w in venue.walls[:3]:
        print("wall:", w)
    for f in venue.furniture[:3]:
        print("furn:", f)
