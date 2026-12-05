"""Build the Fly Nose venue level: floor, walls, furniture, phones, robot, camera.

Run inside UE 5.8 via:
    UnrealEditor-Cmd.exe <project>.uproject -ExecutePythonScript=".../build_level.py" \
        -unattended -nop4 -nosplash -NoSound -RenderOffScreen

Output: /Game/Maps/Venue plus a handful of materials under /Game/Materials.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import unreal  # type: ignore[import-not-found]

SCRIPTS_DIR = Path(__file__).resolve().parent
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from common import load_venue, arkit_floor_to_unreal  # noqa: E402

REPO = Path(__file__).resolve().parents[2]
TRAJ_DIR = REPO / "unreal" / "trajectories"

ENGINE_CUBE = "/Engine/BasicShapes/Cube.Cube"
ENGINE_SPHERE = "/Engine/BasicShapes/Sphere.Sphere"

MAP_PATH = "/Game/Maps/Venue"
MATERIALS_FOLDER = "/Game/Materials"


def log(msg: str) -> None:
    unreal.log(f"[flynose] {msg}")


def _make_color_material(name: str, rgba, emissive: float = 0.0) -> unreal.MaterialInterface:
    pkg = f"{MATERIALS_FOLDER}/{name}"
    if unreal.EditorAssetLibrary.does_asset_exist(pkg):
        return unreal.EditorAssetLibrary.load_asset(pkg)
    mat: unreal.Material = unreal.AssetToolsHelpers.get_asset_tools().create_asset(
        asset_name=name, package_path=MATERIALS_FOLDER,
        asset_class=unreal.Material, factory=unreal.MaterialFactoryNew()
    )
    color_node = unreal.MaterialEditingLibrary.create_material_expression(
        mat, unreal.MaterialExpressionVectorParameter, -400, 0
    )
    color_node.set_editor_property("parameter_name", "Color")
    color_node.set_editor_property("default_value", unreal.LinearColor(*rgba))
    unreal.MaterialEditingLibrary.connect_material_property(
        color_node, "", unreal.MaterialProperty.MP_BASE_COLOR
    )
    if emissive > 0.0:
        mult = unreal.MaterialEditingLibrary.create_material_expression(
            mat, unreal.MaterialExpressionMultiply, -400, 200
        )
        scalar = unreal.MaterialEditingLibrary.create_material_expression(
            mat, unreal.MaterialExpressionScalarParameter, -600, 200
        )
        scalar.set_editor_property("parameter_name", "EmissiveIntensity")
        scalar.set_editor_property("default_value", emissive)
        unreal.MaterialEditingLibrary.connect_material_expressions(color_node, "", mult, "A")
        unreal.MaterialEditingLibrary.connect_material_expressions(scalar, "", mult, "B")
        unreal.MaterialEditingLibrary.connect_material_property(
            mult, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR
        )
    unreal.MaterialEditingLibrary.recompile_material(mat)
    unreal.EditorAssetLibrary.save_asset(pkg)
    return mat


def _ensure_materials() -> dict:
    unreal.EditorAssetLibrary.make_directory(MATERIALS_FOLDER)
    return {
        "floor": _make_color_material("M_Floor", (0.55, 0.60, 0.65, 1.0)),
        "wall": _make_color_material("M_Wall", (0.80, 0.82, 0.85, 1.0)),
        "furniture": _make_color_material("M_Furniture", (0.55, 0.45, 0.40, 1.0)),
        "robot": _make_color_material("M_Robot", (1.0, 0.75, 0.15, 1.0), emissive=1.2),
        "target": _make_color_material("M_Target", (0.1, 1.0, 0.25, 1.0), emissive=4.0),
        "decoy": _make_color_material("M_Decoy", (1.0, 0.1, 0.15, 1.0), emissive=3.0),
    }


def _spawn_cube(loc, rot, scale, material, label, mobility=unreal.ComponentMobility.STATIC):
    cube = unreal.EditorAssetLibrary.load_asset(ENGINE_CUBE)
    actor = unreal.EditorLevelLibrary.spawn_actor_from_object(cube, loc, rot)
    actor.set_actor_scale3d(scale)
    actor.static_mesh_component.set_material(0, material)
    actor.set_actor_label(label)
    actor.root_component.set_mobility(mobility)
    return actor


def _spawn_sphere(loc, scale, material, label, mobility=unreal.ComponentMobility.STATIC):
    sphere = unreal.EditorAssetLibrary.load_asset(ENGINE_SPHERE)
    actor = unreal.EditorLevelLibrary.spawn_actor_from_object(sphere, loc, unreal.Rotator(0, 0, 0))
    actor.set_actor_scale3d(unreal.Vector(scale, scale, scale))
    actor.static_mesh_component.set_material(0, material)
    actor.set_actor_label(label)
    actor.root_component.set_mobility(mobility)
    return actor


def build_level() -> None:
    unreal.EditorAssetLibrary.make_directory("/Game/Maps")
    unreal.EditorLevelLibrary.new_level(MAP_PATH)
    log(f"created level {MAP_PATH}")

    mats = _ensure_materials()
    venue = load_venue()
    log(f"venue: {len(venue.walls)} walls, {len(venue.furniture)} furniture")

    minx, miny, maxx, maxy = venue.bounds_cm
    pad = 300.0
    fx = (minx + maxx) / 2
    fy = (miny + maxy) / 2
    fw = (maxx - minx) + 2 * pad
    fd = (maxy - miny) + 2 * pad
    _spawn_cube(
        unreal.Vector(fx, fy, -5.0),
        unreal.Rotator(0, 0, 0),
        unreal.Vector(fw / 100.0, fd / 100.0, 0.1),
        mats["floor"], "Floor",
    )

    for i, w in enumerate(venue.walls):
        _spawn_cube(
            unreal.Vector(w.x_cm, w.y_cm, w.z_cm),
            unreal.Rotator(0.0, 0.0, w.yaw_deg),
            unreal.Vector(w.length_cm / 100.0, w.thickness_cm / 100.0, w.height_cm / 100.0),
            mats["wall"], f"Wall_{i:02d}",
        )

    for i, f in enumerate(venue.furniture):
        _spawn_cube(
            unreal.Vector(f.x_cm, f.y_cm, f.z_cm),
            unreal.Rotator(0.0, 0.0, f.yaw_deg),
            unreal.Vector(f.width_cm / 100.0, f.depth_cm / 100.0, f.height_cm / 100.0),
            mats["furniture"], f"Furn_{i:02d}_{f.category}",
        )

    # Lighting.
    unreal.EditorLevelLibrary.spawn_actor_from_class(
        unreal.SkyAtmosphere, unreal.Vector(0, 0, 0), unreal.Rotator(0, 0, 0)
    )
    sun = unreal.EditorLevelLibrary.spawn_actor_from_class(
        unreal.DirectionalLight, unreal.Vector(0, 0, 1000), unreal.Rotator(roll=0.0, pitch=-50.0, yaw=30.0)
    )
    sun.set_actor_label("Sun")
    sun.light_component.set_editor_property("intensity", 8.0)

    sky = unreal.EditorLevelLibrary.spawn_actor_from_class(
        unreal.SkyLight, unreal.Vector(0, 0, 500), unreal.Rotator(0, 0, 0)
    )
    sky.light_component.set_editor_property("source_type", unreal.SkyLightSourceType.SLS_CAPTURED_SCENE)
    sky.light_component.set_editor_property("intensity", 1.5)

    # Pick trajectories: random-draw venue-5014 first (orchestrator final source),
    # then hand-picked venue5045 (pipeline reference), else our fakes.
    for prefix in ("venue-5014_", "venue5045_", ""):
        pattern = f"{prefix}*.csv" if prefix else "connectome.csv"
        real = sorted(TRAJ_DIR.glob(pattern))
        if real:
            break
    traj_sources = [(p.stem, p) for p in real]
    meta_path = TRAJ_DIR / f"{traj_sources[0][0].split('_')[0]}_connectome.json" if "_" in traj_sources[0][0] else TRAJ_DIR / "connectome.json"
    if not meta_path.exists():
        # fall back to first trajectory's own json
        meta_path = traj_sources[0][1].with_suffix(".json")

    # Phones — chunky glowing beacons visible from top-down.
    with open(meta_path) as f:
        meta = json.load(f)
    tx, tz, _ = arkit_floor_to_unreal(*meta["target"])
    dx, dy, _ = arkit_floor_to_unreal(*meta["decoy"])
    _spawn_sphere(unreal.Vector(tx, tz, 50.0), 1.0, mats["target"], "TargetPhone")
    _spawn_sphere(unreal.Vector(dx, dy, 50.0), 1.0, mats["decoy"], "DecoyPhone")

    # Trail dots for each trajectory — small colored markers along the path, so
    # viewers see the whole search before the robot gets there.
    def _palette_for(name: str):
        suffix = name.split("_")[-1]
        return {
            "connectome": ((1.0, 0.95, 0.3, 1.0), (0.3, 0.6, 1.0, 1.0)),
            "baseline":   ((1.0, 0.35, 0.3, 1.0), (0.9, 0.5, 0.4, 1.0)),
            "shuffled":   ((0.9, 0.3, 1.0, 1.0),  (0.6, 0.3, 0.9, 1.0)),
            "random":     ((0.3, 1.0, 0.6, 1.0),  (0.3, 0.9, 0.6, 1.0)),
        }.get(suffix, ((1.0, 1.0, 1.0, 1.0), (0.6, 0.6, 0.6, 1.0)))
    import csv as _csv
    for traj_name, csv_path in traj_sources:
        surge_rgba, cast_rgba = _palette_for(traj_name)
        # Material names can't contain '-' in some UE versions; sanitize.
        safe = traj_name.replace("-", "_")
        surge_mat = _make_color_material(f"M_Trail_{safe}_surge", surge_rgba, emissive=3.0)
        cast_mat = _make_color_material(f"M_Trail_{safe}_cast", cast_rgba, emissive=3.0)
        with csv_path.open() as f:
            rows = list(_csv.DictReader(f))
        for i, row in enumerate(rows[::2]):  # every 2nd sample (real data is 2 Hz)
            x_cm, y_cm, _ = arkit_floor_to_unreal(float(row["x_m"]), float(row["z_m"]))
            m = surge_mat if row.get("mode", "surge") == "surge" else cast_mat
            _spawn_sphere(unreal.Vector(x_cm, y_cm, 10.0), 0.12, m, f"Trail_{traj_name}_{i:04d}")

    # Robot: movable cube, 3x bigger so it reads from top-down.
    # Start pose from the first sample of whichever trajectory is active.
    import csv as _csv2
    first_csv = traj_sources[0][1]
    with first_csv.open() as f:
        first_row = next(_csv2.DictReader(f))
    sx, sz, _ = arkit_floor_to_unreal(float(first_row["x_m"]), float(first_row["z_m"]))
    _spawn_cube(
        unreal.Vector(sx, sz, 30.0),
        unreal.Rotator(0, 0, 0),
        unreal.Vector(0.80, 0.50, 0.30),  # ~80 x 50 x 30 cm — clearly readable
        mats["robot"], "Robot",
        mobility=unreal.ComponentMobility.MOVABLE,
    )

    # Post-process volume: disable auto exposure (scene was blown out white).
    ppv = unreal.EditorLevelLibrary.spawn_actor_from_class(
        unreal.PostProcessVolume, unreal.Vector(0, 0, 100),
        unreal.Rotator(roll=0.0, pitch=0.0, yaw=0.0),
    )
    ppv.set_actor_label("PPV_Global")
    ppv.set_editor_property("unbound", True)
    settings = ppv.settings
    settings.override_auto_exposure_method = True
    settings.auto_exposure_method = unreal.AutoExposureMethod.AEM_MANUAL
    settings.override_auto_exposure_bias = True
    settings.auto_exposure_bias = 7.5
    settings.override_auto_exposure_min_brightness = True
    settings.auto_exposure_min_brightness = 1.0
    settings.override_auto_exposure_max_brightness = True
    settings.auto_exposure_max_brightness = 1.0
    settings.override_vignette_intensity = True
    settings.vignette_intensity = 0.0
    settings.override_bloom_intensity = True
    settings.bloom_intensity = 0.3
    settings.override_motion_blur_amount = True
    settings.motion_blur_amount = 0.0
    ppv.settings = settings

    # Top-down cine camera that frames the venue.
    cx = (minx + maxx) / 2
    cy = (miny + maxy) / 2
    span = max(maxx - minx, maxy - miny) + 400.0
    cam_height = span * 0.90
    cam = unreal.EditorLevelLibrary.spawn_actor_from_class(
        unreal.CineCameraActor, unreal.Vector(cx, cy, cam_height),
        unreal.Rotator(roll=0.0, pitch=-90.0, yaw=0.0),
    )
    cam.set_actor_label("TopDownCam")
    cam.camera_component.set_editor_property("current_focal_length", 18.0)

    # PlayerStart at the same pose so the default spectator pawn spawns there
    # and we get a top-down view even if the LevelSequence camera cut fails to
    # bind (which it does in headless -game capture).
    ps = unreal.EditorLevelLibrary.spawn_actor_from_class(
        unreal.PlayerStart, unreal.Vector(cx, cy, cam_height),
        unreal.Rotator(roll=0.0, pitch=-90.0, yaw=0.0),
    )
    ps.set_actor_label("TopDownStart")

    unreal.EditorLevelLibrary.save_current_level()
    log("saved level")


build_level()
log("done")
