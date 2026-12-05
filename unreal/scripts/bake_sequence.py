"""Bake a trajectory CSV into a LevelSequence that drives the Robot actor
and binds the TopDownCam camera-cut. Run inside UE 5.8.

    UnrealEditor-Cmd.exe <project>.uproject -ExecutePythonScript="bake_sequence.py" \
        -unattended -nop4 -nosplash -NoSound -RenderOffScreen

Builds /Game/Sequences/connectome and /Game/Sequences/baseline.
"""

from __future__ import annotations

import csv
import math
import sys
from pathlib import Path

import unreal  # type: ignore[import-not-found]

SCRIPTS_DIR = Path(__file__).resolve().parent
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from common import arkit_floor_to_unreal  # noqa: E402

REPO = Path(__file__).resolve().parents[2]
TRAJ_DIR = REPO / "unreal" / "trajectories"
MAP_PATH = "/Game/Maps/Venue"
SEQ_FOLDER = "/Game/Sequences"
FPS = 30


def log(msg: str) -> None:
    unreal.log(f"[flynose] {msg}")


def _find_actor(label: str):
    for a in unreal.EditorLevelLibrary.get_all_level_actors():
        if a.get_actor_label() == label:
            return a
    return None


def _load_csv(path: Path):
    with path.open() as f:
        for row in csv.DictReader(f):
            yield (
                float(row["t_s"]),
                float(row["x_m"]),
                float(row["z_m"]),
                float(row["heading_rad"]),
                row["mode"],
            )


def _add_transform_keys(section, rows):
    """Linear transform keys on a MovieScene3DTransformSection.

    Channel order (5.x): LocX, LocY, LocZ, RotX(Roll), RotY(Pitch), RotZ(Yaw),
    ScaleX, ScaleY, ScaleZ. Each is a FloatChannel.
    """
    channels = section.get_all_channels()
    if len(channels) < 9:
        raise RuntimeError(f"transform section has {len(channels)} channels, expected >=9")

    for t, x_m, z_m, heading_rad, _mode in rows:
        ux, uy, uz = arkit_floor_to_unreal(x_m, z_m, 0.15)
        yaw_deg = math.degrees(-heading_rad)
        frame = unreal.FrameNumber(int(round(t * FPS)))
        values = [ux, uy, uz, 0.0, 0.0, yaw_deg, 1.0, 1.0, 1.0]
        for ch, val in zip(channels, values):
            ch.add_key(frame, float(val))


def bake(csv_path: Path):
    name = csv_path.stem
    rows = list(_load_csv(csv_path))
    if not rows:
        log(f"empty trajectory {csv_path}")
        return
    duration_s = rows[-1][0] + 0.5
    frame_count = int(round(duration_s * FPS))

    unreal.EditorAssetLibrary.make_directory(SEQ_FOLDER)
    seq_pkg = f"{SEQ_FOLDER}/{name}"
    if unreal.EditorAssetLibrary.does_asset_exist(seq_pkg):
        unreal.EditorAssetLibrary.delete_asset(seq_pkg)

    seq: unreal.LevelSequence = unreal.AssetToolsHelpers.get_asset_tools().create_asset(
        asset_name=name, package_path=SEQ_FOLDER,
        asset_class=unreal.LevelSequence, factory=unreal.LevelSequenceFactoryNew(),
    )
    seq.set_display_rate(unreal.FrameRate(FPS, 1))
    seq.set_playback_start(0)
    seq.set_playback_end(frame_count)

    robot = _find_actor("Robot")
    if robot is None:
        raise RuntimeError("Robot actor not found; run build_level.py first.")

    rb = seq.add_possessable(robot)
    rtrack = rb.add_track(unreal.MovieScene3DTransformTrack)
    rsection = rtrack.add_section()
    rsection.set_range(0, frame_count)
    _add_transform_keys(rsection, rows)

    cam = _find_actor("TopDownCam")
    if cam is not None:
        cb = seq.add_possessable(cam)
        cut_track = seq.add_track(unreal.MovieSceneCameraCutTrack)
        cut_section = cut_track.add_section()
        cut_section.set_range(0, frame_count)
        binding_id = seq.get_binding_id(cb)
        cut_section.set_camera_binding_id(binding_id)

    unreal.EditorAssetLibrary.save_asset(seq_pkg)
    log(f"baked {seq_pkg}  frames={frame_count}  samples={len(rows)}")


def main():
    unreal.EditorLoadingAndSavingUtils.load_map(MAP_PATH)
    for prefix in ("venue-5014_", "venue5045_"):
        real = sorted(TRAJ_DIR.glob(f"{prefix}*.csv"))
        if real:
            break
    names = [p.stem for p in real] if real else ["connectome", "baseline"]
    for name in names:
        p = TRAJ_DIR / f"{name}.csv"
        if p.exists():
            bake(p)
    unreal.EditorLevelLibrary.save_current_level()
    log("bake done")


main()
