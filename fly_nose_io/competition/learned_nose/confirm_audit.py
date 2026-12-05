"""Independent raw-file audit of learned_nose/confirm. Standard library only; no inference, no numpy."""

import csv
import gzip
import hashlib
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

here = Path(__file__).parent
d = Path(sys.argv[1] if len(sys.argv) > 1 else here / "confirm")
for line in (d / "SHA256SUMS").read_text().splitlines():
    h, f = line.split()
    assert hashlib.sha256((d / f).read_bytes()).hexdigest() == h, f
run = json.loads((d / "run.json").read_text())
summary = json.loads((d / "summary.json").read_text())
lock_path = Path(sys.argv[2]) if len(sys.argv) > 2 else here / "CONFIRM_LOCK.json"
lock = json.loads(lock_path.read_text())
started = json.loads((d / "STARTED").read_text())

# Provenance: the run used the committed lock, and the lock still matches the locked files.
assert run["provenance"]["lock_sha256"] == started["lock_sha256"] == hashlib.sha256(lock_path.read_bytes()).hexdigest()
assert run["provenance"]["head"] == started["head"]
for f, h in lock["sha256"].items():
    assert hashlib.sha256((here / f).read_bytes()).hexdigest() == h, f

ARMS = {"flynose_connectome", "flynose_rewired", "flynose_random", "class_mean", "mlp_paired@0", "mlp_paired@256", "mlp_permuted@256"}
SEEDS = {str(s) for s in range(63070, 63077)}
reserved, train = set(run["pools"]["test_reserved"]), set(run["pools"]["train"])
dev_run = json.loads((here / "dev/run.json").read_text())
assert len(reserved) == 55 and len(train) == 35 and not reserved & train
assert train == set(dev_run["split"]["train"]), "training chemicals differ from DEV"
assert not reserved & (set(dev_run["split"]["train"]) | set(dev_run["split"]["novel"])), "reserved pool overlaps DEV"

with gzip.open(d / "predictions.csv.gz", "rt", newline="") as f:
    rows = list(csv.DictReader(f))
correct, n, keys, gallery = Counter(), Counter(), defaultdict(set), defaultdict(set)
for r in rows:
    assert r["representation"] in ARMS and r["network_seed"] in SEEDS
    assert r["odor"] in reserved and r["predicted"] in reserved, "non-reserved chemical in test"
    assert 639500 <= int(r["episode"]) <= 639599
    assert int(r["correct"]) == (r["odor"] == r["predicted"]) == (r["rank_of_truth"] == "1")
    assert 1 <= int(r["rank_of_truth"]) <= 12 and int(r["tied_at_max"]) >= 1
    a = r["representation"]
    correct[a] += int(r["correct"])
    n[a] += 1
    keys[a].add((r["network_seed"], r["episode"], r["query"], r["odor"]))
    gallery[(a, r["network_seed"], r["episode"])].add(r["odor"])
assert set(n) == ARMS and all(v == 7 * 100 * 12 for v in n.values())
ref = keys["flynose_connectome"]
assert all(k == ref for k in keys.values()), "arms not paired on identical queries"
for r in rows:
    g = gallery[(r["representation"], r["network_seed"], r["episode"])]
    assert len(g) == 12 and r["predicted"] in g
for a in ARMS:
    assert summary["arms"][a]["correct"] == correct[a], a

# Point estimates of every contrast, recomputed from raw rows.
y = {(r["representation"], r["network_seed"], r["episode"], r["query"]): int(r["correct"]) for r in rows}
qs = sorted({k[1:] for k in y})
for name, c in summary["contrasts"].items():
    a, b = name.split(" - ")
    diff = 100 * sum(y[(a, *q)] - y[(b, *q)] for q in qs) / len(qs)
    assert abs(diff - c["diff_pp"]) < 1e-9, name
    lo, hi = c["paired_ci95_pp"]
    assert c["excludes_zero_positive"] == (lo > 0) and c["excludes_zero_negative"] == (hi < 0)

# Verdict re-derived from the committed rule.
C = summary["contrasts"]
primary = all(C[k]["excludes_zero_positive"] for k in ("flynose_connectome - mlp_paired@256", "flynose_connectome - flynose_rewired", "flynose_connectome - flynose_random"))
valid = all(C[k]["excludes_zero_positive"] for k in ("mlp_paired@256 - mlp_paired@0", "mlp_paired@256 - mlp_permuted@256"))
expect = ("INCONCLUSIVE" if not valid else "CONFIRMED" if primary else
          "REVERSED" if C["flynose_connectome - mlp_paired@256"]["excludes_zero_negative"] else "NOT CONFIRMED")
assert summary["verdict"]["label"].startswith(expect), (expect, summary["verdict"]["label"])

# Controls self-audit.
test_h = [l.split()[0] for l in (d / "test_inputs.sha256").read_text().splitlines()]
train_h = {l.split()[0] for l in (here / "dev/train_inputs.sha256").read_text().splitlines()}
assert len(set(test_h)) == 100 and len(train_h) == 256 and not set(test_h) & train_h
ck = dict(reversed(l.split()) for l in (d / "checkpoints.sha256").read_text().splitlines())
for s in SEEDS:
    assert ck[f"mlp_paired@0/{s}"] == ck[f"mlp_permuted@0/{s}"], "untrained init differs between conditions"
    assert len({ck[f"mlp_paired@0/{s}"], ck[f"mlp_paired@256/{s}"], ck[f"mlp_permuted@256/{s}"]}) == 3
    w = run["wiring"]
    assert w[f"connectome/{s}"]["sha256"] not in (w[f"rewired/{s}"]["sha256"], w[f"random/{s}"]["sha256"])
assert len({run["wiring"][f"connectome/{s}"]["sha256"] for s in SEEDS}) == 1, "connectome should not depend on seed"
assert len({run["wiring"][f"rewired/{s}"]["sha256"] for s in SEEDS}) == 7, "rewired controls should differ per seed"
assert run["parity"]["top1_mismatches"] == 0, "CPU/GPU top-1 parity failed"

print(json.dumps({"rows": len(rows), "arms": len(n), "ok": True, "verdict": summary["verdict"]["label"],
                  "correct": dict(sorted(correct.items())), "parity": run["parity"]}))
