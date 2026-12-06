"""Two gate-checked, equal-budget motor programs for the free Bittle body."""

import math
from pathlib import Path

from fly_nose_io.actuator.mock import MockActuator
from fly_nose_io.competition.embodied.run import Body, load_source
from fly_nose_io.competition.venue_body.run import (
    MARGIN,
    closest,
    load_solids,
    room_body,
    room_pose,
)

START = (0.0, 7.0)
LEASE = 250
SWAP = 6000
CUT = 2 * SWAP
END = CUT + 1000
ACTIONS = {"A": ("forward", "left"), "B": ("left", "forward")}


def setup(root):
    solids = load_solids()
    base = load_source(Path(root))
    body = room_body(Path(root), base, START, solids)
    return (body.model, *base[1:]), solids


def advance(source, solids, choose, phase, *, capture=False):
    body = Body(*source, resume_phase=True)
    body.active_ms.update(zip(("forward", "left"), phase, strict=True))
    position = room_pose(body, START)
    if (
        math.dist(position[:2], START) > 0.025
        or closest(*position[:3], solids)[0] <= MARGIN
    ):
        raise ValueError("decision point is out of sensor range or obstructed")
    choice = choose()  # No position, scorer or molecular ID reaches the handler.
    if callable(capture):
        capture = capture(choice)
    actor = MockActuator()
    ids = {body.model.geom(s.identifier).id for s in solids}
    min_clear = math.inf
    contacts = 0
    hazard = False
    commands = []
    poses = []
    for t in range(0, END, 2):
        state = actor.tick(t)
        if t % 20 == 0:
            x, y, z, yaw = room_pose(body, START)
            clear, _ = closest(x, y, z, solids)
            min_clear = min(min_clear, clear)
            hazard |= clear <= MARGIN
            state = actor.update_safety(
                t, obstacle=hazard, stop=t >= CUT, signal_ok=True
            )
            if capture:
                poses.append([t, x, y, z, yaw, *body.data.qpos.tolist()])
        if t < CUT and t % LEASE == 0 and not hazard:
            action = ACTIONS[choice][t >= SWAP]
            actor.arm(t)
            state = actor.command(
                t, {"action": action, "duration_ms": LEASE, "seq": len(commands)}
            )
            if state["motion"] != action:
                raise RuntimeError(state)
            commands.append(action)
        contacts += sum(
            int(g1) in ids or int(g2) in ids for g1, g2 in body.data.contact.geom
        )
        body.advance(t, state["motion"])
    final = room_pose(body, START)
    if capture:
        poses.append([END, *final, *body.data.qpos.tolist()])
    return {
        "issued_route": choice,
        "sniff_pose": position,
        "final": final,
        "qpos": body.data.qpos.tolist(),
        "clearance_m": min_clear,
        "scan_contacts": contacts,
        "path_m": body.path,
        "hazard": bool(hazard),
        "commands": commands,
        "poses": poses,
        "receiver_at_end": actor.tick(END)["motion"],
    }


if __name__ == "__main__":
    import json
    import sys

    src, solids = setup(sys.argv[1])
    print(
        json.dumps(
            {arm: advance(src, solids, lambda arm=arm: arm, (0, 0)) for arm in ACTIONS},
            indent=2,
        )
    )
