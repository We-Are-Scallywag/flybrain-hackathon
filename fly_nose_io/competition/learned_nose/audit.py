"""Independent raw-file audit of learned_nose/dev. Standard library only; no inference."""

import csv
import gzip
import hashlib
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

d = Path(sys.argv[1] if len(sys.argv) > 1 else Path(__file__).parent / "dev")
for line in (d / "SHA256SUMS").read_text().splitlines():
    h, f = line.split()
    assert hashlib.sha256((d / f).read_bytes()).hexdigest() == h, f
run = json.loads((d / "run.json").read_text())
summary = json.loads((d / "summary.json").read_text())
train, novel = set(run["split"]["train"]), set(run["split"]["novel"])
assert len(train) == 35 and len(novel) == 20 and not train & novel
with gzip.open(d / "predictions.csv.gz", "rt", newline="") as f:
    rows = list(csv.DictReader(f))
correct, n, keys = Counter(), Counter(), defaultdict(set)
for r in rows:
    assert r["odor"] in novel and r["predicted"] in novel, "non-novel chemical in test"
    assert int(r["correct"]) == (r["odor"] == r["predicted"])
    assert 619400 <= int(r["episode"]) <= 619499
    a = r["representation"]
    correct[a] += int(r["correct"])
    n[a] += 1
    keys[a].add((r["network_seed"], r["episode"], r["query"], r["odor"]))
ref = keys["flynose_connectome"]
assert all(k == ref for k in keys.values()), "arms not paired on identical queries"
assert all(v == 3600 for v in n.values())
for a in n:
    assert summary["arms"][a]["correct"] == correct[a], a
# each episode: 12 distinct true odors, every prediction inside that episode's gallery
gallery = defaultdict(set)
for r in rows:
    gallery[(r["representation"], r["network_seed"], r["episode"])].add(r["odor"])
for r in rows:
    g = gallery[(r["representation"], r["network_seed"], r["episode"])]
    assert len(g) == 12 and r["predicted"] in g
test_h = {l.split()[0] for l in (d / "test_inputs.sha256").read_text().splitlines()}
train_h = {l.split()[0] for l in (d / "train_inputs.sha256").read_text().splitlines()}
assert len(test_h) == 100 and len(train_h) == 256 and not test_h & train_h
print(json.dumps({"rows": len(rows), "arms": len(n), "ok": True, "correct": dict(sorted(correct.items()))}))
