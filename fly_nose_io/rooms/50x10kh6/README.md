# Room Capture 3DFLP3TV

The original OpenPlan3D project is [openplan3d-project.zip](openplan3d-project.zip). Open it with **Export → Import project package** in the OpenPlan3D web editor. The package includes the manifest, plan, web project, baseline and ID mapping. The web project ID is `50x10kh6`.

SHA-256 of the original 71,079-byte attachment:

```text
39470a19fb278872989d1e1610e43b60c34d971011261e48b7e6f074c78b2db7
```

The interchange plan uses metres. Its 28 wall centerlines span 26.15 m by 28.42 m across one level. Those spans are the bounding box of wall endpoints. There are 12 doors, 12 windows and 31 furniture records. The three room labels have empty boundary lists. The capture provides no surveyed floor area, robot start pose, target or decoy position, measured Bluetooth field, or door-open state.

## Inspect and replay

Open [ground-floor.dxf](ground-floor.dxf) in CADCraft, or view [ground-floor.svg](ground-floor.svg). The DXF uses metres with x = plan.x and y = −plan.y. The layers preserve wall segments, door and window symbols, and rotated furniture footprints. CADCraft 0.21.0 read 129 polylines with zero skipped entities.

The simulator reads the original ZIP directly. Supply a rectangular trial boundary in the DXF frame because the room labels have no boundary polygons. Doors default to closed; use `--doors-open` only for an explicitly open-door scenario. Windows remain barriers. The footprint model treats each furniture rectangle as solid at robot height. The floor plan supplies obstacle geometry while simulated radio strength depends on distance. Obstruction losses and real radio readings are unmeasured.

From the repository root, this scripted probe approaches a chair from illustrative positions:

```sh
python -m fly_nose_io.simulation.openplan fly_nose_io/rooms/50x10kh6/openplan3d-project.zip \
  --arena -1.39 3.61 5.02 9.60 --start 2 6 --heading-rad 0 \
  --target 4.3 6 --decoy 2 7 > chair-trial.json
```

The independent obstacle check stopped that probe after 1.02 m at 2.20 simulated seconds. For a separate circuit smoke test, use the [model environment](../../integration/README.md), start at `0 7`, target `1 7`, decoy `0 5`, and append `--controller circuit --controller-version f48da07`. Brian’s unchanged circuit reached the simulated arrival radius at 4.05 s after 0.93 m. Both runs used chosen positions and synthetic motion. Neither establishes physical stopping distance or search performance.
