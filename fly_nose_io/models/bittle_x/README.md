# Bittle X 3D model

These articulated glTF files reproduce the Bittle X V1 MuJoCo visual model in two poses. Our search on 2026-12-05 found reusable V1 geometry and loose printable parts. For the arm-free V2 appearance and an editable STEP assembly, see the [V2 photo-based model](../bittle_x_v2/README.md). Exact V2 joint geometry remains unverified.

| File | What it is |
|---|---|
| `bittle_x_v1_stand.glb` | The 41 visual parts, posed at the MJCF `stand` keyframe. Feet rest on the ground plane. |
| `bittle_x_v1_zero.glb` | The same model with every hinge at 0 rad. Thighs point backward and shanks forward. |
| `model_manifest.json` | Units, frames, joints, leg measurements, bounding boxes and SHA-256 hashes of the sources and outputs. |
| `preview_stand.png` | Three views of the stand GLB, rendered from the file itself. |
| `build_glb.py` | Rebuilds the GLBs and the manifest. Needs only numpy. |
| `verify_glb.py` | Checks both GLBs against MuJoCo forward kinematics. |
| `licenses/` | Upstream license texts. They must ship with the GLBs. |

## Structure

- **Units:** metres, at a mesh scale of 0.001 from the source's millimetre OBJs.
- **Axes:** the root node `bittle_x_v1_zup_to_yup` rotates the model into glTF's Y-up convention. Inside it, every frame uses MuJoCo axes: +X forward, +Y left, +Z up.
- **Node tree:** the nodes follow the MJCF body tree. Each hinge is a `joint:<name>` node. Set its `rotation` to the quaternion for the angle about the axis given in its `extras`, and the subtree moves correctly.
- **Colours:** placeholders from the upstream MJCF, not the real Bittle X colours.

| Joint | Function | Axis (local) | Range (rad) | Stand (rad) |
|---|---|---|---|---|
| `neck_joint` | Head pan/tilt (unactuated in the source) | (-0.5, 0, -0.866) | ±0.5 | -0.48 |
| `sh{rf,lf}s_joint` | Front shoulders | +Y | ±2.6 | -0.7854 |
| `sh{rr,lr}s_joint` | Rear shoulders | -Y | ±2.6 | +0.7854 |
| `sh{rf,rr,lf,lr}t_joint` | Knees | +Y | -1.2217 to 2.6 | +1.9199 |

## Checks

All of these were run on 2026-12-05.

- An independent trimesh loader found the same 41 named parts and 336,938 triangles in each pose as MuJoCo 3.3.7. After axis conversion and floor alignment, the largest distance from any vertex to its nearest vertex on the same part in the other model was 0.000008 mm. The verifier checks both directions, each part’s face count and the part names.
- The standing GLB measures 187.5 × 110.1 × 155.9 mm (length × width × height). The zero pose measures 204.4 × 110.1 × 88.2 mm. Petoi lists 190 × 153 × 107 mm. The available data do not establish the reason for the different dimensions.
- **Legs:**
  - Shoulder axes are 105.0 mm apart front to back and 97.0 mm side to side.
  - Shoulder axis to knee axis is 46.0 mm on all four legs.
  - Knee axis to shank tip is 53.5 mm. OpenCat-Gym uses 45 and 50 mm.
- **Stand height:** in the stand pose the shoulder axis sits 90.4 mm above the lowest shank vertex. The upstream model reports 90 mm measured on a real Bittle X in `kbalance`.
- **Known upstream defect:** the MJCF `*_foot_site` points are 29 mm from the knee axis, off the shank mesh, which reaches 53.5 mm. Upstream's CHANGELOG notes the same problem. Use the shank tips, not the sites, for contact or clearance work.
- **Mass:** a GLB carries none. The source MJCF totals 273.5 g, measured on a V1 unit. Petoi gives 269–353 g for the Bittle X, including the arm option, and retailers 265–290 g.

## Using the model in a V2 scene

The source describes a V1 unit. Petoi documents the BiBoard V1 in the V2 product guide. Board, servo and optional gripper geometry would need separate verification to model the team configuration. The V2 link lengths, mass distribution and clearance remain unmeasured. [Petoi V2 guide](https://guide.petoi.com/product/bittle-x-v2.md)

## Rebuild

```sh
git clone https://github.com/MarcHesse/bittle-mujoco.git /tmp/flynose-research-mujoco
git -C /tmp/flynose-research-mujoco checkout --detach e00a6ab1495c421c0ed522cdf4eb1d3fc436c249
python3 -I fly_nose_io/models/bittle_x/build_glb.py /tmp/flynose-research-mujoco
uv run --no-project --python 3.12 --with mujoco==3.3.7 --with trimesh --with scipy \
  python -I fly_nose_io/models/bittle_x/verify_glb.py /tmp/flynose-research-mujoco fly_nose_io/models/bittle_x
```

Sources and attribution are in [SOURCES.md](SOURCES.md).
