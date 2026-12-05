"""Render the recorded terminal joint poses among their scanned collision boxes."""

import argparse
import gzip
import json
import math
import sys
from pathlib import Path

import mujoco
import numpy as np
from PIL import Image, ImageDraw

from .run import HERE, SCENES, WALL, load_solids, load_source, room_body

sys.path.insert(0, str(HERE.parents[2] / "docs/research/fly-nose-video"))
from render import BG, GOLD, MUTED, PAPER, TEAL, text


def panel(root, base, solids, scene, qpose):
    start, target, _ = SCENES[scene]
    body = room_body(root, base, start, solids)
    model = body.model
    model.vis.global_.offwidth = 620
    model.vis.global_.offheight = 360
    # Colour overrides affect only the rendering model.
    for solid in solids:
        model.geom(solid.identifier).rgba[:] = (
            [0.32, 0.59, 0.61, 1] if solid.identifier == WALL else [0.40, 0.43, 0.44, 1]
        )
    body.data.qpos[:] = qpose[1:]
    mujoco.mj_forward(model, body.data)
    opt = mujoco.MjvOption()
    opt.geomgroup[1] = 0
    opt.sitegroup[:] = 0
    cam = mujoco.MjvCamera()
    cam.azimuth = 62
    cam.elevation = -65
    cam.distance = 0.52
    cam.lookat[:] = [body.data.qpos[0] + 0.055, body.data.qpos[1], 0.05]

    def map_pt(x, y, z):
        dx, dy = x - start[0], y - start[1]
        c, s = math.cos(body.initial[2]), math.sin(body.initial[2])
        return np.array(
            [body.initial[0] + c * dx - s * dy, body.initial[1] + s * dx + c * dy, z]
        )

    with mujoco.Renderer(model, 360, 620) as renderer:
        renderer.update_scene(body.data, camera=cam, scene_option=opt)
        overlay = renderer.scene
        if scene == "clear":
            for a in np.linspace(0, math.tau, 48, endpoint=False):
                mark = map_pt(
                    target[0] + 0.07 * math.cos(a),
                    target[1] + 0.07 * math.sin(a),
                    0.003,
                )
                mujoco.mjv_initGeom(
                    overlay.geoms[overlay.ngeom],
                    mujoco.mjtGeom.mjGEOM_SPHERE,
                    np.full(3, 0.0022),
                    mark,
                    np.eye(3).ravel(),
                    np.array([1.0, 0.7, 0.17, 1.0]),
                )
                overlay.ngeom += 1
        else:
            # Lay the dimension on the floor directly under the torso and closest wall face.
            x, y, _ = body.relative(body.pose())
            a = map_pt(start[0] + x, start[1] + y + 0.076, 0.008)
            b = map_pt(4.945, start[1] + y + 0.076, 0.008)
            for mark in np.linspace(a, b, 28):
                mujoco.mjv_initGeom(
                    overlay.geoms[overlay.ngeom],
                    mujoco.mjtGeom.mjGEOM_SPHERE,
                    np.full(3, 0.0025),
                    mark,
                    np.eye(3).ravel(),
                    np.array([1.0, 0.7, 0.17, 1.0]),
                )
                overlay.ngeom += 1
        return Image.fromarray(renderer.render())


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("model_dir", type=Path)
    args = p.parse_args()
    records = {}
    with gzip.open(HERE / "results/traces.jsonl.gz", "rt") as stream:
        for row in map(json.loads, stream):
            if row["method"] == "fly":
                records[row["scene"]] = row
    base = load_source(args.model_dir)
    solids = load_solids()
    canvas = Image.new("RGB", (1280, 644), BG)
    draw = ImageDraw.Draw(canvas)
    text(draw, (28, 19), "FLY NOSE  /  OPENPLAN3D + MUJOCO", 17, TEAL, "mono")
    text(
        draw,
        (26, 51),
        "A clear approach and a stop at the scanned wall",
        40,
        PAPER,
        "title",
    )
    captions = [
        (
            "Clear floor",
            "9.050 s   /   6.99 cm to source",
            "Gold ring marks the 7 cm arrival radius.",
        ),
        (
            "Scanned wall",
            "2.162 s   /   16.00 cm to wall",
            "Torso moved another 1.04 cm after the command stopped.",
        ),
    ]
    for i, (scene, (label, numbers, detail)) in enumerate(
        zip(("clear", "wall"), captions, strict=True)
    ):
        left = 14 + i * 632
        text(draw, (left + 8, 125), label, 29, PAPER, "title")
        canvas.paste(
            panel(args.model_dir, base, solids, scene, records[scene]["qpos"][-1]),
            (left, 172),
        )
        text(draw, (left + 8, 544), numbers, 24, GOLD, "title")
        text(draw, (left + 8, 585), detail, 18, MUTED)
    text(
        draw,
        (22, 618),
        "Simulated articulated Bittle X V1  /  synthetic BLE  /  target UUID preselected  /  conventional probe matched both outcomes",
        16,
        TEAL,
        "mono",
    )
    canvas.save(HERE / "venue-cutoffs.png")


if __name__ == "__main__":
    main()
