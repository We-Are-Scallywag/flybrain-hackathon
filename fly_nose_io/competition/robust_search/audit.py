"""Replay prior fit-controller traces and audit its odometry and path-loss residuals."""
import gzip
import json
import math
from pathlib import Path
from statistics import median

import numpy as np
from fly_nose_io.competition.navigation.policies import ActiveProbe

HERE = Path(__file__).parent


def audit():
    old = HERE.parent / "navigation/results"
    cases = {r["seed"]: r for r in json.loads((old/"transfer.json").read_text())["cases"]}
    result = {}
    with gzip.open(old/"transfer-traces.jsonl.gz", "rt") as stream:
        for line in stream:
            trace = json.loads(line)
            if trace["policy"] != "fit":
                continue
            ground = cases[trace["seed"]]
            truth = np.array(ground["target"]) - ground["start"]
            startup = np.array(ground["start"])
            model = ActiveProbe(1)
            positions, levels, actual = [], [], []
            max_drift = 0.0
            for obs, issued, accepted, reason, xy in trace["windows"]:
                count = model.fit.count
                if model(obs) != issued:
                    raise ValueError("saved command differs from rerun of policy")
                if issued and issued["action"] != "stop" and accepted != issued["action"]:
                    raise ValueError("nonstop command rejected in recorded window")
                relative_xy = np.array(xy) - startup
                max_drift = max(max_drift, math.dist(relative_xy, model.pos))
                if model.fit.count != count:
                    positions.append(tuple(model.pos))
                    actual.append(relative_xy)
                    levels.append(obs["median_rssi_dbm"])
            if len(levels) < 3:
                raise ValueError("insufficient samples")
            estimate = np.array(model.fit.estimate())
            def residual(points, loc):
                dsq = np.sum((np.asarray(points) - loc)**2, axis=1)
                return float(np.std(np.asarray(levels) + 10*np.log10(dsq + 0.12**2)))
            final = ground["conditions"][trace["condition"]]["fit"]
            result.setdefault(trace["condition"], []).append({
                "seed": trace["seed"], "outcome": final["outcome"], "unique_cells": len(levels),
                "fitted_source_error_m": float(np.linalg.norm(estimate-truth)),
                "max_nominal_odometry_error_m": max_drift,
                "residual_at_truth_using_actual_odometry_db": residual(actual, truth),
                "residual_at_truth_using_nominal_odometry_db": residual(positions, truth),
                "residual_at_best_grid_using_nominal_odometry_db": residual(positions, estimate)})
    report={}
    for mode, rows in result.items():
        report[mode] = {key:median(row[key] for row in rows) for key in rows[0]
                        if key not in ("seed","outcome")}
    return {"medians":report, "by_seed":result}


if __name__ == "__main__":
    report=audit()
    (HERE/"audit.json").write_text(json.dumps(report,indent=1)+"\n")
    print(json.dumps(report["medians"],indent=2))
