"""Transfer audit with a distribution shift and model-free local gradient comparator."""

import argparse
import gzip
import io
import json
import math
import time
from pathlib import Path

import numpy as np

from fly_nose_io.integration.circuit import CircuitPolicy
from fly_nose_io.simulation.room import TARGET

from .experiment import paired, stats, trial
from .field import Arena, Field
from .policies import ActiveProbe, CachedFly, Probe

HERE = Path(__file__).parent


class Stress(Field):
    def __init__(self, arena, seed):
        super().__init__(arena, seed)
        self.phase_tick = (seed * 1667) % 19_000

    def packets(self, now, pos):
        if (now + self.phase_tick) % 19_000 < 2000:
            return
        for pkt in super().packets(now, pos):
            a, b = self.phase[pkt["session_id"]]
            x, y = pos
            db = 3 * math.sin(11 * x + 6 * y + a) + 2 * math.sin(-3 * x + 14 * y + b)
            db -= 3.5 * (1 + math.cos(now * math.tau / 8300 + a))
            yield {**pkt, "rssi_dbm": round(pkt["rssi_dbm"] + db)}


class Gradient:
    def __init__(self):
        self.cells = set()
        self.xy = []
        self.levels = []
        self.current = (0.0, 0.0)

    @property
    def count(self):
        return len(self.xy)

    def add(self, x, y, level):
        self.current = (x, y)
        cell = (round(x / 0.06), round(y / 0.06))
        if cell not in self.cells:
            self.xy.append((x, y))
            self.levels.append(level)
            self.cells.add(cell)

    def estimate(self):
        xy = np.array(self.xy) - self.current
        weights = np.exp(-np.sum(xy**2, axis=1) / (2 * 0.5**2))
        weights /= weights.sum()
        centered = xy - np.sum(weights[:, None] * xy, axis=0)
        weighted = centered.T * weights
        slope = np.linalg.solve(
            weighted @ centered + np.eye(2) * 0.01, weighted @ self.levels
        )
        return np.array(self.current) + 0.6 * slope / max(np.linalg.norm(slope), 1e-9)


def run(out):
    start = time.perf_counter()
    out.mkdir(parents=True, exist_ok=True)
    arena, model = Arena(), CachedFly()
    records = []
    with (
        gzip.GzipFile(
            filename=str(out / "transfer-traces.jsonl.gz"),
            mode="wb",
            mtime=0,
            compresslevel=6,
        ) as gz,
        io.TextIOWrapper(gz) as stream,
    ):
        for seed in range(2000, 2048):
            record = {"seed": seed, "conditions": {}}
            for condition, field in (("original", Field), ("stress", Stress)):
                scene = field(arena, seed)
                gradient = ActiveProbe(1)
                gradient.fit = Gradient()
                policies = {
                    "probe": Probe(0),
                    "stock_fly": CircuitPolicy(model, TARGET),
                    "fit": ActiveProbe(1),
                    "flyfit": ActiveProbe(1, model, 0.2),
                    "gradient": gradient,
                }
                results = {}
                for name, policy in policies.items():
                    summary, log = trial(arena, scene, policy)
                    results[name] = summary
                    stream.write(
                        json.dumps(
                            {
                                "seed": seed,
                                "condition": condition,
                                "policy": name,
                                **log,
                            },
                            separators=(",", ":"),
                        )
                        + "\n"
                    )
                record.update(
                    start=scene.start,
                    start_heading=scene.heading,
                    target=scene.target,
                    decoy=scene.decoy,
                )
                record["conditions"][condition] = results
            records.append(record)
    metrics = {
        condition: {
            name: stats([r["conditions"][condition][name] for r in records])
            for name in policies
        }
        for condition in ("original", "stress")
    }
    contrasts = {
        c: [
            paired([r["conditions"][c] for r in records], a, b)
            for a, b in (("fit", "gradient"), ("fit", "probe"), ("flyfit", "fit"))
        ]
        for c in ("original", "stress")
    }
    shifts = {
        name: paired(
            [
                {c: r["conditions"][c][name] for c in ("original", "stress")}
                for r in records
            ],
            "stress",
            "original",
        )
        for name in policies
    }
    (out / "transfer.json").write_text(
        json.dumps(
            {
                "summary": metrics,
                "comparisons": contrasts,
                "shift": shifts,
                "cases": records,
            },
            indent=1,
        )
        + "\n"
    )
    print(
        json.dumps(
            {
                "arrivals": {
                    c: {n: v["arrivals"] for n, v in a.items()}
                    for c, a in metrics.items()
                },
                "wall_seconds": time.perf_counter() - start,
            }
        )
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=HERE / "results")
    run(parser.parse_args().out)
