# Fly Nose replay rough cut

[Play the silent 25-second film](fly-nose-replay.mp4). This is a technical rough cut from three saved trials against OpenPlan3D project `50x10kh6`. The captured wall and furniture geometry is real. Phone positions, packet reports, virtual receiver, point motion and headings are simulated. The render replays the supplied records without invoking a controller. Path, time, receiver state and latest command are read from the trial log. Simulation time is shown on screen because playback speed changes between shots.

| Film time | Trial | Recorded event |
|---|---|---|
| 0–3 s | Room overview | Gold rectangle marks the arena in all three trials. |
| 3–10 s | Circuit, target 1 m directly ahead | Entered the 0.07 m arrival radius at 4.05 simulated seconds after 0.93 m. |
| 10–18 s | Same circuit, target 2.30 m away | Traveled 0.15 m and timed out at 15 simulated seconds. |
| 18–25 s | Independent obstacle test at the harder pose | The scripted forward controller kept requesting motion. The receiver stopped at 2.20 simulated seconds after 1.02 m, with target reports continuing. The cut ends at simulated t = 3 s; the full log extends to 15 s. |

The circuit is the `connectome` variant at `f48da07`. Each test uses the enrolled UUID selector and a synthetic distance-only field. These examples do not establish learned phone recognition, biological superiority, physical gait performance or hardware stopping time.

## Re-render

With Python, Pillow, Liberation fonts and FFmpeg (including libx264) installed, run from the checkout root:

```sh
python docs/research/fly-nose-video/render.py
ffprobe -v error -show_entries stream=codec_name,width,height,nb_frames -show_entries format=duration docs/research/fly-nose-video/fly-nose-replay.mp4
```

The three compressed trial logs are exact copies of the saved records. The renderer verifies the room ZIP against the SHA-256 in each record. [Room replay commands and coordinate frame](../../../fly_nose_io/rooms/50x10kh6/README.md) give the simulation entry point. To regenerate the harder circuit trial, use the chair-probe coordinates with the same circuit options as the documented straight-ahead trial. All trial coordinates are in metres.

## Separate 3D gait insert

[Play the 12-second Bittle gait experiment](bittle-gait-stop.mp4). This is a second experiment on a virtual floor with the pinned, articulated V1 Bittle X model. The receiver's 500 ms lease selects the walk gait until its expiry, then selects powered standing. The camera is fixed and playback slows simulation time sixfold, with still frames at the ends. Travel sums horizontal movement of the free body at each 2 ms physics step. Maximum excursion measures the greatest horizontal displacement from its position at cutoff. Both metrics cover the simulated second after cutoff. The visual meshes use the upstream source materials.

The renderer calls the [existing experiment](../../../fly_nose_io/dynamics/README.md) and records its generalized coordinates after the original integrator runs. It verifies both displayed metrics against the fixture's returned values. The circuit room trials use a point-motion model, while this insert shows the isolated gait fixture.

```sh
MUJOCO_GL=egl uv run --no-project --python 3.12 --with mujoco==3.3.7 --with pillow \
  python docs/research/fly-nose-video/render_gait.py /tmp/flynose-bittle-model
```

Use the pinned checkout and license files specified in the dynamics guide. The [measurement JSON](gait-measurement.json) records the full-precision displayed metrics rounded to three decimal places.

## Brain activity insert

[Kenyon-cell pattern still](kenyon-replay.png) is a 1600 × 900 frame for the edit. Its 53 × 49 layout shows all 2,597 cells in fixed pack order. Layout positions are indices, not anatomical coordinates. Color indicates membership in the active and taught patterns. Three separately presented synthetic sessions/windows are shown (two distinct UUIDs). The scores and active counts are in [kenyon-replay.json](kenyon-replay.json). With the team model on PYTHONPATH and Pillow, NumPy, pandas and pyarrow installed, run `python kenyon.py` from this directory. The [edit and narration plan](EDIT.md) assigns each clip its evidence and remaining physical shot.
