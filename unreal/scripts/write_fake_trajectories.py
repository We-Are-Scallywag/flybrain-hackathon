"""Write plausible fake trajectories so the render pipeline is never blocked.

Trajectory CSV header: t_s,x_m,z_m,heading_rad,mode,rssi_dbm
Coordinates are ARKit floor-plane metres (x, z), same frame as room-0.json.
Sidecar JSON: {"controller","target","decoy","success"}.
"""

from __future__ import annotations

import csv
import json
import math
import random
from pathlib import Path


TRAJ = Path(__file__).resolve().parents[1] / "trajectories"
TRAJ.mkdir(parents=True, exist_ok=True)

# ARKit floor coords from the real room-0.json (sections read via common.py).
# kitchen section ≈ start; diningRoom section ≈ target; a decoy in an
# "unidentified" corner so the controller has to discriminate.
START = (-5.34, -0.56)
TARGET = (0.56, 0.92)
DECOY = (-4.46, 3.77)
DT = 0.1  # 10 Hz


def rssi_from_distance(d_m: float, tx: float = -45.0, n: float = 2.2) -> float:
    """Log-distance path loss. RSSI gets less negative as distance shrinks."""
    d = max(d_m, 0.3)
    return tx - 10.0 * n * math.log10(d / 1.0)


def _write(name: str, meta: dict, samples: list[tuple[float, float, float, float, str, float | None]]) -> None:
    csv_path = TRAJ / f"{name}.csv"
    json_path = TRAJ / f"{name}.json"
    with csv_path.open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["t_s", "x_m", "z_m", "heading_rad", "mode", "rssi_dbm"])
        for t, x, z, h, mode, rssi in samples:
            w.writerow([f"{t:.3f}", f"{x:.4f}", f"{z:.4f}", f"{h:.4f}", mode,
                        "" if rssi is None else f"{rssi:.1f}"])
    json_path.write_text(json.dumps(meta, indent=2))


def connectome_run(seed: int = 7) -> None:
    """Surge-cast run that finds the target. Bursts of forward motion when
    the heading aligns with rising signal, side-to-side casting when it loses it."""
    rng = random.Random(seed)
    x, z = START
    h = math.atan2(TARGET[1] - z, TARGET[0] - x)  # initial heuristic facing
    samples: list[tuple[float, float, float, float, str, float | None]] = []
    t = 0.0
    for _ in range(600):  # up to 60 s
        d = math.hypot(TARGET[0] - x, TARGET[1] - z)
        if d < 0.3:
            samples.append((t, x, z, h, "stop", rssi_from_distance(d)))
            break
        # a plume-following heuristic: 60 % of the time surge toward target with
        # noise; 40 % cast sideways around the current heading.
        if rng.random() < 0.65:
            mode = "surge"
            bearing = math.atan2(TARGET[1] - z, TARGET[0] - x)
            # gradually align, with wiggle
            h += 0.4 * _wrap(bearing - h) + rng.gauss(0, 0.08)
            speed = 0.18  # m/s
        else:
            mode = "cast"
            h += rng.choice([-1.0, 1.0]) * rng.uniform(0.3, 0.9)
            speed = 0.06
        x += speed * math.cos(h) * DT
        z += speed * math.sin(h) * DT
        samples.append((t, x, z, h, mode, rssi_from_distance(d) + rng.gauss(0, 2.5)))
        t += DT
    _write(
        "connectome",
        {
            "controller": "connectome",
            "target": list(TARGET),
            "decoy": list(DECOY),
            "success": True,
            "notes": "Fake surge/cast trace. Replace with Mac sim lane export when it lands.",
        },
        samples,
    )


def baseline_run(seed: int = 7) -> None:
    """Turn-toward-strongest baseline. Smooth but walks into a wall direction
    at first because the nearby decoy is bigger than the target at range."""
    rng = random.Random(seed)
    x, z = START
    h = 0.0
    samples: list[tuple[float, float, float, float, str, float | None]] = []
    t = 0.0
    for _ in range(700):
        d_target = math.hypot(TARGET[0] - x, TARGET[1] - z)
        d_decoy = math.hypot(DECOY[0] - x, DECOY[1] - z)
        rssi_target = rssi_from_distance(d_target) + rng.gauss(0, 3.0)
        rssi_decoy = rssi_from_distance(d_decoy) + rng.gauss(0, 3.0)
        # chase whichever is stronger — decoy wins when the robot is closer to it
        if rssi_decoy > rssi_target:
            tgt_x, tgt_z, rssi = DECOY[0], DECOY[1], rssi_decoy
        else:
            tgt_x, tgt_z, rssi = TARGET[0], TARGET[1], rssi_target
        d = min(d_target, d_decoy)
        bearing = math.atan2(tgt_z - z, tgt_x - x)
        h += 0.25 * _wrap(bearing - h)
        if d < 0.3:
            # arrived — may be the wrong device
            mode = "stop"
            samples.append((t, x, z, h, mode, rssi))
            break
        speed = 0.14
        x += speed * math.cos(h) * DT
        z += speed * math.sin(h) * DT
        samples.append((t, x, z, h, "surge", rssi))
        t += DT
    # verdict: baseline reached whichever it chased last
    last_x, last_z = samples[-1][1], samples[-1][2]
    success = math.hypot(last_x - TARGET[0], last_z - TARGET[1]) < 0.5
    _write(
        "baseline",
        {
            "controller": "baseline",
            "target": list(TARGET),
            "decoy": list(DECOY),
            "success": success,
            "notes": "Fake 'turn toward strongest' baseline. Often locks onto the decoy.",
        },
        samples,
    )


def _wrap(a: float) -> float:
    return (a + math.pi) % (2 * math.pi) - math.pi


if __name__ == "__main__":
    connectome_run()
    baseline_run()
    print(f"wrote {TRAJ / 'connectome.csv'}")
    print(f"wrote {TRAJ / 'baseline.csv'}")
