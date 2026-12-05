"""Compare both visual GLBs with the pinned MJCF using an independent loader."""
import argparse
from pathlib import Path

import mujoco
import numpy as np
import trimesh
from scipy.spatial import cKDTree


def reference_parts(model, data):
    """Map visual mesh names to MuJoCo world vertices and triangle counts."""
    parts = {}
    for geom in range(model.ngeom):
        if model.geom_type[geom] != mujoco.mjtGeom.mjGEOM_MESH or model.geom_group[geom] != 0:
            continue
        mesh = model.geom_dataid[geom]
        first = model.mesh_vertadr[mesh]
        vertices = model.mesh_vert[first:first + model.mesh_vertnum[mesh]]
        rotation = data.geom_xmat[geom].reshape(3, 3)
        world = vertices @ rotation.T + data.geom_xpos[geom]
        parts["geom:" + model.mesh(mesh).name] = (world, int(model.mesh_facenum[mesh]))
    return parts


def verify_pose(model, path, pose):
    data = mujoco.MjData(model)
    mujoco.mj_resetDataKeyframe(model, data, model.key("stand").id)
    data.qpos[:3] = 0
    if pose == "zero":
        data.qpos[7:] = 0
    mujoco.mj_kinematics(model, data)
    parts = reference_parts(model, data)
    floor_z = min(vertices[:, 2].min() for vertices, _ in parts.values())
    scene = trimesh.load_scene(path, process=False)
    if set(scene.graph.nodes_geometry) != set(parts):
        raise ValueError(f"{pose}: the visual part names differ from the MJCF")
    max_error = 0.0
    face_count = 0
    for name, (expected, triangles) in parts.items():
        transform, geometry = scene.graph[name]
        mesh = scene.geometry[geometry]
        if len(mesh.faces) != triangles:
            raise ValueError(f"{pose}: {name} triangle count differs from the MJCF")
        face_count += triangles
        vertices = trimesh.transform_points(mesh.vertices, transform)
        # glTF is Y-up. Return to MJCF Z-up and remove the export's floor alignment.
        actual = np.column_stack((vertices[:, 0], -vertices[:, 2], vertices[:, 1] + floor_z))
        # Loaders may reorder and weld vertices. Check every vertex in both directions.
        errors = [cKDTree(a).query(b)[0].max() for a, b in ((expected, actual), (actual, expected))]
        error = max(errors)
        if error > 1e-7:
            raise ValueError(f"{pose}: {name} deviates by {error * 1000:.6f} mm")
        max_error = max(max_error, error)
    print(f"{pose}: {len(parts)} parts, {face_count} triangles, "
          f"maximum vertex deviation {max_error * 1000:.6f} mm")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("glbdir", type=Path)
    args = parser.parse_args()
    model = mujoco.MjModel.from_xml_path(str(args.source / "bittle.xml"))
    for pose in ("stand", "zero"):
        verify_pose(model, args.glbdir / f"bittle_x_v1_{pose}.glb", pose)
