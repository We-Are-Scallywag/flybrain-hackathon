"""Build an articulated Bittle X GLB from the pinned bittle-mujoco checkout.

Geometry source: MarcHesse/bittle-mujoco (Bittle X V1 model) at a pinned commit,
whose meshes derive from PetoiCamp/ros_opencat (MIT) via gravesreid/mujoco_mpc_bittle
(Apache-2.0). See SOURCES.md. Only numpy and the standard library are used.

Usage (from the repository root):
    python -I fly_nose_io/models/bittle_x/build_glb.py /tmp/flynose-research-mujoco

Writes, next to this script:
    bittle_x_v1_stand.glb  articulated model posed at the MJCF `stand` keyframe
    bittle_x_v1_zero.glb   the same model with every hinge at 0 rad
    model_manifest.json    units, frames, parts, joints, measured checks, source hashes
"""

from __future__ import annotations

import hashlib
import json
import struct
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
PINNED_COMMIT = "e00a6ab1495c421c0ed522cdf4eb1d3fc436c249"
SOURCE_REPO = "https://github.com/MarcHesse/bittle-mujoco"


def vec(text: str | None, default=(0.0, 0.0, 0.0)) -> np.ndarray:
    return np.array([float(x) for x in text.split()] if text else default, dtype=float)


def read_obj(path: Path) -> tuple[np.ndarray, np.ndarray]:
    verts, faces = [], []
    with path.open() as fh:
        for line in fh:
            if line.startswith("v "):
                verts.append([float(x) for x in line.split()[1:4]])
            elif line.startswith("f "):
                idx = [int(tok.split("/")[0]) - 1 for tok in line.split()[1:]]
                for k in range(1, len(idx) - 1):  # fan-triangulate polygons
                    faces.append([idx[0], idx[k], idx[k + 1]])
    return np.asarray(verts, dtype=float), np.asarray(faces, dtype=np.uint32)


def axis_angle_quat(axis: np.ndarray, angle: float) -> np.ndarray:
    """glTF quaternion order: x, y, z, w."""
    a = axis / np.linalg.norm(axis)
    s = np.sin(angle / 2)
    return np.array([a[0] * s, a[1] * s, a[2] * s, np.cos(angle / 2)])


def rot_matrix(axis: np.ndarray, angle: float) -> np.ndarray:
    a = axis / np.linalg.norm(axis)
    K = np.array([[0, -a[2], a[1]], [a[2], 0, -a[0]], [-a[1], a[0], 0]])
    return np.eye(3) + np.sin(angle) * K + (1 - np.cos(angle)) * K @ K


class Model:
    def __init__(self, src: Path):
        self.src = src
        self.root = ET.parse(src / "bittle.xml").getroot()
        comp = self.root.find("compiler")
        assert comp is not None and comp.get("angle") == "radian"
        self.meshdir = src / comp.get("meshdir", ".")
        default_mesh = self.root.find("default/mesh")
        self.mesh_scale = vec(default_mesh.get("scale") if default_mesh is not None else None, (1, 1, 1))
        self.mesh_files = {m.get("name"): m.get("file") for m in self.root.iter("mesh") if m.get("file")}
        self.materials = {m.get("name"): vec(m.get("rgba"), (0.5, 0.5, 0.5, 1)) for m in self.root.find("asset").iter("material") if m.get("rgba")}
        for el in self.root.iter():
            for attr in ("quat", "euler", "axisangle", "xyaxes", "zaxis"):
                if el.tag in ("body", "geom") and el.get(attr):
                    raise SystemExit(f"{el.tag} {el.get('name')} has {attr}; this builder handles translations only")
        self.torso = self.root.find("worldbody/body[@name='torso']")
        self.joints = [j for j in self.torso.iter("joint")]
        key = self.root.find("keyframe/key[@name='stand']")
        qpos = vec(key.get("qpos"))
        self.stand_root_pos = qpos[:3]
        self.stand = {j.get("name"): float(q) for j, q in zip(self.joints, qpos[7:], strict=True)}


def visual_geoms(body: ET.Element):
    for g in body.findall("geom"):
        if g.get("class") == "visual" and g.get("type") == "mesh":
            yield g


def forward(model: Model, pose: dict[str, float]):
    """World (MJCF Z-up, metres) frame of every body, joint world data and foot sites."""
    out, joints, sites = {}, {}, {}

    def walk(body, R, p):
        p_body = p + R @ vec(body.get("pos"))
        R_body = R
        for j in body.findall("joint"):
            jp = p_body + R_body @ vec(j.get("pos"))
            ax = vec(j.get("axis"), (0, 0, 1))
            joints[j.get("name")] = {"pos": jp, "axis": R_body @ ax, "body": body.get("name")}
            # Hinge about a point: rotate frame and shift origin.
            Rj = rot_matrix(ax, pose.get(j.get("name"), 0.0))
            jl = vec(j.get("pos"))
            p_body = p_body + R_body @ (jl - Rj @ jl)
            R_body = R_body @ Rj
        out[body.get("name")] = (R_body, p_body)
        for s in body.findall("site"):
            sites[s.get("name")] = p_body + R_body @ vec(s.get("pos"))
        for child in body.findall("body"):
            walk(child, R_body, p_body)

    # Start at minus the torso offset so every result is in the torso body frame.
    walk(model.torso, np.eye(3), -vec(model.torso.get("pos")))
    return out, joints, sites


class GLB:
    def __init__(self):
        self.bin = bytearray()
        self.doc = {"asset": {"version": "2.0", "generator": "fly_nose_io bittle_x build_glb.py"},
                    "scene": 0, "scenes": [{"nodes": []}], "nodes": [], "meshes": [],
                    "materials": [], "accessors": [], "bufferViews": [], "buffers": []}

    def _view(self, data: bytes, target: int) -> int:
        while len(self.bin) % 4:
            self.bin.append(0)
        self.doc["bufferViews"].append({"buffer": 0, "byteOffset": len(self.bin), "byteLength": len(data), "target": target})
        self.bin.extend(data)
        return len(self.doc["bufferViews"]) - 1

    def add_mesh(self, name: str, verts: np.ndarray, faces: np.ndarray, material: int) -> int:
        v = verts.astype(np.float32)
        pv = self._view(v.tobytes(), 34962)
        self.doc["accessors"].append({"bufferView": pv, "componentType": 5126, "count": len(v), "type": "VEC3",
                                      "min": v.min(0).tolist(), "max": v.max(0).tolist()})
        pa = len(self.doc["accessors"]) - 1
        f = faces.astype(np.uint32).ravel()
        iv = self._view(f.tobytes(), 34963)
        self.doc["accessors"].append({"bufferView": iv, "componentType": 5125, "count": len(f), "type": "SCALAR"})
        ia = len(self.doc["accessors"]) - 1
        self.doc["meshes"].append({"name": name, "primitives": [{"attributes": {"POSITION": pa}, "indices": ia, "material": material}]})
        return len(self.doc["meshes"]) - 1

    def add_node(self, node: dict, parent: int | None) -> int:
        self.doc["nodes"].append(node)
        idx = len(self.doc["nodes"]) - 1
        if parent is None:
            self.doc["scenes"][0]["nodes"].append(idx)
        else:
            self.doc["nodes"][parent].setdefault("children", []).append(idx)
        return idx

    def write(self, path: Path):
        while len(self.bin) % 4:
            self.bin.append(0)
        self.doc["buffers"] = [{"byteLength": len(self.bin)}]
        js = json.dumps(self.doc, separators=(",", ":")).encode()
        js += b" " * ((4 - len(js) % 4) % 4)
        total = 12 + 8 + len(js) + 8 + len(self.bin)
        with path.open("wb") as fh:
            fh.write(struct.pack("<4sII", b"glTF", 2, total))
            fh.write(struct.pack("<I4s", len(js), b"JSON") + js)
            fh.write(struct.pack("<I4s", len(self.bin), b"BIN\x00") + bytes(self.bin))


def build_glb(model: Model, pose: dict[str, float], root_height: float, path: Path, mesh_cache: dict):
    g = GLB()
    mat_index = {}
    for name, rgba in model.materials.items():
        if name == "grid":
            continue
        mat_index[name] = len(g.doc["materials"])
        g.doc["materials"].append({"name": name, "pbrMetallicRoughness": {
            "baseColorFactor": [float(x) for x in rgba], "metallicFactor": 0.0, "roughnessFactor": 0.6}})
    # MJCF is Z-up/X-forward; glTF is Y-up. Rotate -90 deg about X so +Z(MJCF) -> +Y(glTF).
    root = g.add_node({"name": "bittle_x_v1_zup_to_yup", "rotation": axis_angle_quat(np.array([1.0, 0, 0]), -np.pi / 2).tolist(),
                       "extras": {"note": "Child frames are MJCF: metres, +X forward, +Y left, +Z up"}}, None)

    def walk(body, parent, is_root=False):
        name = body.get("name")
        t = vec(body.get("pos")) if not is_root else np.array([0, 0, root_height])
        node = g.add_node({"name": name, "translation": t.tolist()}, parent)
        attach = node
        for j in body.findall("joint"):
            angle = pose.get(j.get("name"), 0.0)
            jp = vec(j.get("pos"))
            pivot = g.add_node({"name": f"joint:{j.get('name')}", "translation": jp.tolist(),
                                "rotation": axis_angle_quat(vec(j.get("axis")), angle).tolist(),
                                "extras": {"type": "hinge", "axis": vec(j.get("axis")).tolist(), "range_rad": vec(j.get("range")).tolist(),
                                           "angle_rad": angle}}, attach)
            attach = g.add_node({"name": f"{name}:post_{j.get('name')}", "translation": (-jp).tolist()}, pivot)
        for geom in visual_geoms(body):
            mname = geom.get("mesh")
            if mname not in mesh_cache:
                v, f = read_obj(model.meshdir / model.mesh_files[mname])
                mesh_cache[mname] = (v * model.mesh_scale, f)
            v, f = mesh_cache[mname]
            mi = g.add_mesh(mname, v, f, mat_index[geom.get("material")])
            g.add_node({"name": f"geom:{mname}", "mesh": mi, "translation": vec(geom.get("pos")).tolist()}, attach)
        for child in body.findall("body"):
            walk(child, attach)

    walk(model.torso, root, is_root=True)
    g.write(path)


def world_bbox(model: Model, frames, mesh_cache):
    pts = []
    for body in model.torso.iter("body"):
        R, p = frames[body.get("name")]
        for geom in visual_geoms(body):
            v, _ = mesh_cache[geom.get("mesh")]
            pts.append((v + vec(geom.get("pos"))) @ R.T + p)
    pts = np.vstack(pts)
    return pts.min(0), pts.max(0)


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    src = Path(sys.argv[1]).resolve()
    try:
        head = subprocess.run(["git", "-C", str(src), "rev-parse", "HEAD"], capture_output=True, text=True, check=True).stdout.strip()
    except (subprocess.CalledProcessError, FileNotFoundError):
        head = "unknown"
    if head != PINNED_COMMIT:
        print(f"warning: source HEAD {head} != pinned {PINNED_COMMIT}", file=sys.stderr)
    model = Model(src)
    cache: dict = {}
    zero = {j.get("name"): 0.0 for j in model.joints}
    # Load meshes, then place each file's torso so its lowest vertex rests on the ground plane (glTF y = 0).
    for body in model.torso.iter("body"):
        for geom in visual_geoms(body):
            n = geom.get("mesh")
            if n not in cache:
                v, f = read_obj(model.meshdir / model.mesh_files[n])
                cache[n] = (v * model.mesh_scale, f)
    ground = {}
    for label, pose in (("stand", model.stand), ("zero", zero)):
        lo, _ = world_bbox(model, forward(model, pose)[0], cache)
        ground[label] = -float(lo[2])
    build_glb(model, model.stand, ground["stand"], HERE / "bittle_x_v1_stand.glb", cache)
    build_glb(model, zero, ground["zero"], HERE / "bittle_x_v1_zero.glb", cache)

    report = {}
    for label, pose in (("zero", zero), ("stand", model.stand)):
        frames, joints, sites = forward(model, pose)
        lo, hi = world_bbox(model, frames, cache)
        feet_z = {k: round(float(v[2]) * 1000, 2) for k, v in sites.items() if k.endswith("foot_site")}
        report[label] = {"bbox_torso_frame_mm": {"min": (lo * 1000).round(2).tolist(), "max": (hi * 1000).round(2).tolist(),
                                                 "size_LxWxH": ((hi - lo) * 1000).round(2).tolist()},
                         "foot_site_z_torso_frame_mm": feet_z,
                         "lowest_geometry_z_torso_frame_mm": round(float(lo[2]) * 1000, 2),
                         "glb_torso_height_above_ground_mm": round(ground[label] * 1000, 2)}
        if label == "zero":
            joint_table = {n: {"body": d["body"], "pos_torso_frame_mm": (d["pos"] * 1000).round(3).tolist(),
                               "axis_torso_frame": d["axis"].round(6).tolist()} for n, d in joints.items()}
            legs = {}
            for leg in ("rf", "rr", "lf", "lr"):
                sh = joints[f"sh{leg}s_joint"]["pos"]
                kn = joints[f"sh{leg}t_joint"]["pos"]
                ft = sites[f"{leg}_foot_site"]
                shank = next(b for b in model.torso.iter("body") if b.get("name") == f"shank_{leg}_1")
                R, p = frames[shank.get("name")]
                g0 = next(visual_geoms(shank))
                tip = (cache[g0.get("mesh")][0] + vec(g0.get("pos"))) @ R.T + p
                # Distance in the sagittal (x, z) plane, as the hinge axes are along y.
                d = np.hypot(tip[:, 0] - kn[0], tip[:, 2] - kn[2])
                legs[leg] = {"shoulder_to_knee_axis_mm": round(float(np.hypot(*(kn - sh)[[0, 2]])) * 1000, 2),
                             "knee_axis_to_shank_mesh_tip_mm": round(float(d.max()) * 1000, 2),
                             "knee_axis_to_mjcf_foot_site_mm": round(float(np.hypot(*(ft - kn)[[0, 2]])) * 1000, 2),
                             "mjcf_foot_site_inside_shank_mesh_bbox": bool(np.all(ft >= tip.min(0)) and np.all(ft <= tip.max(0)))}
    sh = {leg: joint_table[f"sh{leg}s_joint"]["pos_torso_frame_mm"] for leg in ("rf", "rr", "lf", "lr")}
    for j in model.joints:
        joint_table[j.get("name")].update(range_rad=vec(j.get("range")).tolist(), axis_local=vec(j.get("axis")).tolist(),
                                          stand_rad=model.stand[j.get("name")])
    tri = {k: int(len(f)) for k, (v, f) in cache.items()}
    manifest = {
        "model": "Petoi Bittle X — articulated V1 visual geometry",
        "units": "metres in GLB; mm in this report",
        "frames": "Report values are in the MJCF torso frame: +X forward, +Y left, +Z up, origin at torso body origin. "
                  "GLB root node rotates MJCF Z-up into glTF Y-up; in each file the torso node is raised so the lowest vertex touches glTF y = 0.",
        "source": {"repo": SOURCE_REPO, "commit": head, "pinned_commit": PINNED_COMMIT,
                   "bittle_xml_sha256": sha256(src / "bittle.xml"),
                   "mesh_sha256": {n: sha256(model.meshdir / f) for n, f in sorted(model.mesh_files.items())}},
        "mesh_scale_applied": model.mesh_scale.tolist(),
        "parts": {"visual_mesh_count": len(tri), "triangles_total": sum(tri.values()), "triangles_per_mesh": tri},
        "joints": joint_table,
        "leg_geometry_zero_pose": legs,
        "shoulder_axis_spacing_mm": {"front_to_rear_x": round(sh["rf"][0] - sh["rr"][0], 2), "left_to_right_y": round(sh["lf"][1] - sh["rf"][1], 2)},
        "poses": report,
        "outputs": {p.name: {"bytes": p.stat().st_size, "sha256": sha256(p)} for p in (HERE / "bittle_x_v1_stand.glb", HERE / "bittle_x_v1_zero.glb")},
    }
    (HERE / "model_manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    print(json.dumps({k: manifest[k] for k in ("parts", "leg_geometry_zero_pose", "shoulder_axis_spacing_mm", "poses", "outputs")}, indent=1, default=str)[:4000])


if __name__ == "__main__":
    main()
