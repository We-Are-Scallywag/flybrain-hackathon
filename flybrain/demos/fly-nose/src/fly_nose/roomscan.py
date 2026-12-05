"""Read an Apple RoomPlan export (``rooms/room-N.json``) into a 2D floor map for the sim.

RoomPlan transforms are 4x4 column-major in ARKit world space: metres, +Y up. The map is the
floor plane, x = world x, y = world z. Walls, doors, openings and windows are planes whose
local x axis runs along them (``dimensions[0]`` is the length); objects are boxes
(``dimensions`` = width, height, depth along local x, y, z).
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

import numpy as np

SCAN = (
    Path(__file__).resolve().parents[5]
    / "scans/hackathon-room-2026-12-05/Room/rooms/room-0.json"
)
MIN_OBSTACLE_HEIGHT_M = 0.08  # the dog walks over anything flatter (rugs, cables)


@dataclass(frozen=True)
class Layout:
    walls: np.ndarray  # (n, 2, 2) segments, metres; door and opening gaps already cut out
    passages: np.ndarray  # (m, 2, 2) doors and openings: walkable, still attenuate RF less
    obstacles: np.ndarray  # (k, 4, 2) furniture footprints (rectangle corners)
    floor: np.ndarray  # (p, 2) floor outline polygon
    sections: tuple[tuple[str, tuple[float, float]], ...]  # labelled areas and their centres

    @property
    def bounds(self) -> tuple[float, float, float, float]:
        pts = np.concatenate([self.floor, self.walls.reshape(-1, 2)])
        return (*pts.min(0), *pts.max(0))


def _frame(transform: list[float]) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    m = np.asarray(transform, dtype=float).reshape(4, 4)  # rows = columns of the matrix
    return m[3, [0, 2]], m[0, [0, 2]], m[2, [0, 2]]  # centre, local x, local z on the floor


def _segment(item: dict) -> np.ndarray:
    c, ux, _ = _frame(item["transform"])
    half = 0.5 * item["dimensions"][0] * ux / np.linalg.norm(ux)
    return np.stack([c - half, c + half])


def _cut(wall: np.ndarray, gaps: list[np.ndarray]) -> list[np.ndarray]:
    """Split a wall segment around the door/opening segments lying on it."""
    a, b = wall
    length = np.linalg.norm(b - a)
    u = (b - a) / length
    spans = sorted(
        (max(0.0, min(np.dot(g - a, u))), min(length, max(np.dot(g - a, u)))) for g in gaps
    )
    pieces, start = [], 0.0
    for lo, hi in spans:
        if lo > start:
            pieces.append(np.stack([a + start * u, a + lo * u]))
        start = max(start, hi)
    if start < length:
        pieces.append(np.stack([a + start * u, b]))
    return pieces


def _box(item: dict) -> np.ndarray:
    c, ux, uz = _frame(item["transform"])
    w, _, d = item["dimensions"]
    ux, uz = ux / np.linalg.norm(ux), uz / np.linalg.norm(uz)
    hx, hz = 0.5 * w * ux, 0.5 * d * uz
    return np.stack([c - hx - hz, c + hx - hz, c + hx + hz, c - hx + hz])


def load(path: str | Path = SCAN) -> Layout:
    d = json.loads(Path(path).read_text())
    passages = [(p.get("parentIdentifier"), _segment(p)) for p in d["doors"] + d["openings"]]
    walls = []
    for w in d["walls"]:
        gaps = [seg for parent, seg in passages if parent == w["identifier"]]
        walls.extend(_cut(_segment(w), gaps))
    obstacles = [
        _box(o) for o in d["objects"] if o["dimensions"][1] >= MIN_OBSTACLE_HEIGHT_M
    ]
    floor = d["floors"][0]
    corners = np.asarray(floor["polygonCorners"], dtype=float)
    c, ux, uz = _frame(floor["transform"])
    # Floor corners are in the floor's local frame (x, y in its plane); map them to the map.
    m = np.asarray(floor["transform"], dtype=float).reshape(4, 4).T
    world = (m @ np.c_[corners[:, :3], np.ones(len(corners))].T).T
    sections = tuple(
        (s["label"], (float(s["center"][0]), float(s["center"][2]))) for s in d["sections"]
    )
    return Layout(
        walls=np.asarray(walls),
        passages=np.asarray([seg for _, seg in passages]),
        obstacles=np.asarray(obstacles) if obstacles else np.zeros((0, 4, 2)),
        floor=world[:, [0, 2]],
        sections=sections,
    )
