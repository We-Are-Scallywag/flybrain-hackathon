# Sources and attribution

## Geometry used

The GLB geometry comes from three sources, each built on the one before.

1. **PetoiCamp/ros_opencat, `bittle_description`.** This is Petoi's official URDF and STL meshes of the Bittle.
   - License: MIT, Copyright (c) 2018 Toshinori Kitamura. The text is in `licenses/ros_opencat_LICENSE_MIT.txt`.
   - Repository: https://github.com/PetoiCamp/ros_opencat/tree/ros1/petoi_ROS_model_docs/bittle_ros/bittle_description
2. **gravesreid/mujoco_mpc_bittle.** Converted the meshes to OBJ and wrote the MJCF structure. License: Apache-2.0.
   - Repository: https://github.com/gravesreid/mujoco_mpc_bittle
3. **MarcHesse/bittle-mujoco, commit `e00a6ab1495c421c0ed522cdf4eb1d3fc436c249`.** This is the "Bittle X V1" MJCF, with mass, joint and knee calibration from measurements of a real unit. Our build reads its `bittle.xml` and `meshes_obj/`.
   - License: Apache-2.0, Copyright 2024 Marc Hesse. The texts are in `licenses/bittle-mujoco_LICENSE_Apache-2.0.txt` and `licenses/bittle-mujoco_LICENSE_BITTLE.txt`.
   - Repository: https://github.com/MarcHesse/bittle-mujoco/tree/e00a6ab1495c421c0ed522cdf4eb1d3fc436c249

We changed the following. The meshes are scaled to metres and placed per the MJCF body tree as articulated glTF nodes. Both poses were exported. Collision geoms, inertials, actuators and the floor are omitted. If you redistribute the GLBs, include the `licenses/` folder and this file.

`model_manifest.json` records SHA-256 hashes of the source `bittle.xml`, every OBJ, and both outputs.

## Checked, not used

| Source | Why not used |
|---|---|
| [PetoiCamp/NonCodeFiles `stl/Bittle & BittleX/`](https://github.com/PetoiCamp/NonCodeFiles) | Official printable STL parts, plus STEP for the head group and neck lock. They are non-commercial (CC BY-NC-SA 4.0). They are loose parts, not an assembly. |
| AIWintermuteAI/Bittle_URDF and its derivatives (Bittle-IsaacSim, bittlejuice) | GPL-3.0 meshes. Some downstream copies relabel them as MIT, so their license is doubtful. |
| masaharu432/opencat-gym-onboard, LineChef/BittleX | Box primitives or OpenCat-Gym URDFs. No V2 meshes. |
| one-for-all/bittle-x-sim | No license. |
| Petoi product page (https://www.petoi.com/products/petoi-robot-dog-bittle-x-voice-controlled) | The CAD search received HTTP 429 fetching the page source directly. The independent V2 model uses visible product photographs. We found no confirmed exact factory assembly for redistribution. |

## V2 references

- Specifications: https://petoi.com/pages/robot-dog-bittle-x-technical-specifications
- V2 guide: https://guide.petoi.com/product/bittle-x-v2.md
- V2 assembly: https://guide.petoi.com/product/bittle-x-v2/quick-start-guide/assembling.md
- Arm upgrade for V1 and V2: https://guide.petoi.com/extensible-modules/robot-arm/upgrade-your-older-bittle-bittle-x-for-the-robotics-arm-gripper.md
