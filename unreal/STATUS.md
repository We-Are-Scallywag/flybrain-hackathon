# Fly Nose - Unreal lane status

Owner: UE 5.8 session on scallywagai (RTX 4090). Branch: `ue-sim`.
Times in PT.

## Deadline

- Backup video: 3:30 PM PT
- Submission: 4:00 PM PT
- Orchestrator polish cap: 2:30 PM PT
- First rough MP4 target: 2:45 PM PT (hit at 1:39 PM PT)

## Deliverables on disk (as of 1:58 PM PT)

All under `unreal/renders/`. Not committed to git — orchestrator pulls via scp.

- `showcase_2x2.mp4` - 1920x1080, 180 s, four controllers side-by-side with labels, top banner reads `Fly Nose - simulated run on a hand-picked example field` / `Not representative - full held-out numbers in RESULTS-CARD.md`. Each panel labelled "Fly circuit (real wiring)", "Filtered-signal baseline", "Shuffled wiring (control)", "Random wiring (control)".
- `showcase_hero.mp4` - 1920x540, 180 s, connectome vs baseline side-by-side with labels and the same banner, panel captions name actual outcomes (`reached target 77.5 s` / `failed at 180 s`).
- `showcase_connectome.mp4` - 1920x1080, 78 s, connectome solo with caption. Good for a backup clip if the 2x2 feels busy.
- `venue5045_{connectome,baseline,shuffled,random}.mp4` - 1920x1080 unlabelled single-run clips at 30 fps.
- `shots/*.png` - frame-40 and frame-60 preview stills from the showcases.

Captions avoid any claim that the fly circuit wins, per the orchestrator's 1:15 PM note. The full held-out numbers live in `unreal/trajectories/RESULTS-CARD.md` (connectome 18.2% vs baseline 25.3% vs shuffled 18.7% - the connectome does **not** beat the baseline on steering; see the card for the one-shot recognition numbers too).

## Milestones

| | status | notes |
|-|-|-|
| a | venue visible + screenshot | done - see `unreal/renders/shots/venue_topdown.png` |
| b | robot + phones placed, replay from CSV works | done - four baked LevelSequences, each driving a possessable `Robot` cube with a linear transform track, plus trail-dot spheres at every 2nd sample |
| c | first MP4 rendered | done at 1:39 PM PT - `unreal/renders/connectome.mp4` (fake trajectory) |
| d | polished MP4 | done at 1:58 PM PT - showcases above, using the real orchestrator trajectories |

## Pipeline (end-to-end, re-runnable)

1. **Venue:** `unreal/scripts/common.py` reads `scans/.../rooms/room-0.json` and converts walls / furniture / sections into Unreal cm / +Z-up coordinates. Documented transform (one place, used everywhere): `UE.x = ARKit.x * 100`, `UE.y = -ARKit.z * 100`, `UE.z = (ARKit.y - floor_y) * 100`. Yaw: `yaw_ue_deg = atan2(-dz_arkit, dx_arkit)`. The 88 MB PLY is not used - RoomPlan JSON gives clean primitives.
2. **Build:** `unreal/scripts/build_level.py` run headless via `UnrealEditor-Cmd.exe -ExecutePythonScript=...` creates `/Game/Maps/Venue` with walls / furniture as scaled engine cubes, a floor plane, SkyAtmosphere + DirectionalLight + SkyLight + PostProcessVolume (manual exposure, bias 7.5, no motion blur, no vignette), two glowing-sphere phones (green target, red decoy from the trajectory JSON), a 3x-sized movable `Robot` cube, trail-dot spheres along every trajectory (`venue5045_*` if present, else the fake `connectome` / `baseline`), a top-down `CineCameraActor` and a `PlayerStart` at the same pose.
3. **Trajectories:**
   - `unreal/scripts/write_fake_trajectories.py` emits the fakes (kept in-tree so this lane could unblock itself before real data arrived).
   - The real data from the Mac sim lane landed at 1:40 PM PT as `unreal/trajectories/venue5045_{connectome,baseline,shuffled,random}.{csv,json}` plus `FROM-ORCHESTRATOR.md` and `RESULTS-CARD.md`. `build_level.py` and `bake_sequence.py` auto-pick `venue5045_*` when those files exist.
4. **Bake:** `unreal/scripts/bake_sequence.py` creates one `/Game/Sequences/<name>` per CSV. Transform track baked from the CSV with linear keys, camera-cut track bound to `TopDownCam` via `seq.get_binding_id(binding)` (do NOT construct `MovieSceneObjectBindingID` by hand - the hand-built one has the wrong `sequence_id`/`resolve_parent_index` defaults and the cut silently doesn't resolve in -game mode).
5. **Capture:** `UnrealEditor-Cmd.exe <project> /Game/Maps/Venue -game -MovieSceneCaptureType=/Script/MovieSceneCapture.AutomatedLevelSequenceCapture -LevelSequence=/Game/Sequences/<name>.<name> -MovieFolder=<frames_dir> -MovieName=<name> -MovieFormat=PNG -MovieFrameRate=30 -ResX=1920 -ResY=1080 -RenderOffScreen -unattended` writes PNG frames at ~170 fps on this box. All four trajectories captured in ~90 s wall-clock.
6. **Mux:** `unreal/scripts/mux.sh <frames_dir> <out.mp4> 30` uses ffmpeg at `C:\Users\brian\ffmpeg` to h264-encode.
7. **Showcase:** `unreal/scripts/showcase_filter.txt` (2x2) and `unreal/scripts/hero_filter.txt` (connectome-vs-baseline) wire the labelled clips together with `tpad` freeze + `hstack`/`vstack` + `drawtext`. `%` is a drawtext escape - keep it out of banner strings or use a `-filter_complex_script` so the shell doesn't mangle quoting.

## Gotchas captured for anyone rerunning from Git-Bash on this box

- Set `MSYS_NO_PATHCONV=1 MSYS2_ARG_CONV_EXCL="*"` on every UE command line, or MSYS rewrites `/Game/...` and `/Script/...` into `C:/Program Files/Git/Game/...`. Silent corruption.
- `-RenderOffScreen` is required - without it the headless editor fails to create a D3D12 viewport on this box.
- `GLTFImporter` plugin does not exist in UE 5.8; glTF import is handled by Interchange. The first `.uproject` enabling `GLTFImporter` aborted engine start before any Python ran.
- `unreal.Rotator` Python positional args are `(roll, pitch, yaw)`, NOT `(pitch, yaw, roll)`. The first camera render was unreadable because `Rotator(-90, 0, 0)` rolled the camera 90 degrees instead of pitching it down. Use keyword args everywhere. The orchestrator spotted this and edited the file; the bake + capture work now.
- The `mux.sh` regex originally picked `connectome.000` as prefix + 1 digit, so ffmpeg found 10 frames (0.33 s MP4). Non-greedy match on digits with `[^0-9]` fixed it.

## Files that matter (committed to `ue-sim`)

- `unreal/FlyNoseSim/FlyNoseSim.uproject` - minimal, enables PythonScriptPlugin, EditorScriptingUtilities, SequencerScripting, MovieRenderPipeline.
- `unreal/FlyNoseSim/Config/DefaultEngine.ini` - D3D12, Lumen off, dynamic GI method 1, Python developer mode on.
- `unreal/scripts/common.py`, `build_level.py`, `bake_sequence.py`, `write_fake_trajectories.py`, `create_mrq_preset.py`, `render_mrq.py` (unused backup), `mux.sh`, `render.ps1`, `showcase_filter.txt`, `hero_filter.txt`.
- `unreal/trajectories/*.csv`, `*.json` - our fakes plus `venue5045_*` from the orchestrator.
- `unreal/trajectories/FROM-ORCHESTRATOR.md`, `RESULTS-CARD.md` - kept verbatim.

Not committed (`unreal/.gitignore`): `unreal/FlyNoseSim/Content/`, `Intermediate/`, `Saved/`, `DerivedDataCache/`, `renders/*` (except `.gitkeep`).

## What I did NOT test / known holes

- The Bittle `.glb`: the robot is a coloured cube. Importing via UE Interchange is straightforward but was skipped so milestone (c) hit before 2:45 PM PT.
- Audio: none.
- `render_mrq.py` was written as a backup when the camera cut looked broken; the real bug turned out to be the `Rotator` positional-arg order. MRQ Python path is NOT used in the shipping pipeline.
- Exposure: better than the first pass but the floor still reads near-white because the sky-atmosphere light is strong. Not fixed; the trails, phones and walls are readable.
- The 2x2 showcase has all four trails visible at all times because they are placed statically in the level. The actively-playing trajectory's trail shares the frame with the other three. Not a problem per-panel (each panel only highlights one robot via emission), but it's busier than a "trail builds as the dog moves" treatment would be.

## Blockers / needs from orchestrator

- None. If the sim lane ships new trajectories by 2:50 PM, drop them into `unreal/trajectories/` matching the `venue5045_*.{csv,json}` convention and re-run `build_level` -> `bake_sequence` -> capture -> `showcase_filter.txt`.

## Trajectory format (shared contract)

- `unreal/trajectories/<name>.csv` header: `t_s,x_m,z_m,heading_rad,mode,rssi_dbm`
- `x_m, z_m` are ARKit floor coords (same frame as `scans/.../rooms/room-0.json`).
- `mode in {surge, cast, stop}` drives trail colour; `rssi_dbm` is optional.
- Sidecar `<name>.json`: `{"controller": ..., "target": [x,z], "decoy": [x,z], "success": bool, ...}`.

FIRST GOOD FRAME: `unreal/renders/shots/showcase_2x2_frame40s.png` (also `shots/venue5045_connectome_frame30s.png` for the solo clip).

## REAL PATHS RENDERED (2:14 PM PT)

Final deliverables are the venue-5014 random-draw clips (not venue5045 — that was a pipeline check only):

- `unreal/renders/venue-5014_connectome.mp4` (180.5 s, 1920x1080)
- `unreal/renders/venue-5014_baseline.mp4` (180.5 s, 1920x1080)
- `unreal/renders/venue-5014_shuffled.mp4` (148.0 s, 1920x1080)
- `unreal/renders/venue-5014_random.mp4` (180.5 s, 1920x1080)
- `unreal/renders/labeled/venue-5014_*.mp4` - same four with the required per-controller caption burned in: `<controller>: Simulated. One randomly drawn test room. Across 75 test rooms: baseline 25 percent, fly circuit 18 percent.` (Spelled "percent" in words because `%` is a drawtext expansion specifier and both `\%` and `%%` tripped ffmpeg's parser in our runs.)
- `unreal/renders/showcase_2x2.mp4` (180 s, 1920x1080) - 2x2 grid of the four labelled clips with top banner `Fly Nose - one randomly drawn test room` / subtitle with the across-75-rooms numbers.

In this room **only the shuffled wiring finds the phone**, shown as-is per orchestrator instructions. The fly circuit does NOT beat the baseline overall (18.2% vs 25.3% across 75 held-out rooms, see `unreal/trajectories/RESULTS-CARD.md`).

The earlier venue5045 clips are still on disk (`unreal/renders/venue5045_*.mp4`, `showcase_hero.mp4`) as a pipeline-reference artefact but must not be used for the submission.

Fake trajectories (`connectome.csv`, `baseline.csv`) were deleted at 2:00 PM PT per orchestrator instruction.
