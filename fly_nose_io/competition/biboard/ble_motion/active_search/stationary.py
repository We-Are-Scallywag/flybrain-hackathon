"""Replay the production trend test on a stationary negative control. No hardware IO."""
from collections import Counter
import argparse
import json
from pathlib import Path
import re
import statistics
import subprocess
import tempfile

HERE = Path(__file__).resolve().parent
CAPTURE = HERE.parents[2]/"direction_trials/evidence/unknown-heading-sniff-events.jsonl"

def main(capture):
    packets, selections, compute, gaps = [], Counter(), [], []
    lost = None
    active = False
    for line in capture.read_text().splitlines():
        entry = json.loads(line)
        text = entry.get("rx","")
        if m := re.fullmatch(r"FN packet=(\d+),(\d+),(-?\d+)",text):
            packets.append(tuple(map(int,m.groups())))
        if m := re.search(r"selected=(\w+) us=(\d+)",text):
            selections[m[1]] += 1
            if m[1] == "target": compute.append(int(m[2]))
        if m := re.search(r"shadow eligible=(\d)",text):
            if m[1] == "1":
                if lost is not None: gaps.append(entry["elapsed_ms"]-lost)
                active, lost = True, None
            elif active:
                active, lost = False, entry["elapsed_ms"]
    assert packets == sorted(packets,key=lambda p:p[0])
    # Fixed, disjoint comparisons. Two stable dwells sampled 620 ms apart
    # end-to-start (320 ms hypothetical probe + 300 ms hypothetical return to stand).
    span = 2*1100 + 320 + 300
    sets = []
    for start in range(6000, packets[-1][0]-span+1,span):
        group = [p for p in packets if start <= p[0] < start+span]
        sets.append(f"{start} {len(group)}\n"+"\n".join(" ".join(map(str,p)) for p in group))
    with tempfile.TemporaryDirectory() as temp:
        exe = Path(temp)/"stationary"
        subprocess.run(["c++","-std=c++11",HERE/"stationary.cpp","-o",exe],check=True)
        out = subprocess.run([exe],input="\n".join(sets),text=True,capture_output=True,check=True)
    rows = [list(map(int,line.split())) for line in out.stdout.splitlines()]
    print(json.dumps(dict(decisions=selections, enrolled_packets=len(packets),
          median_target_compute_us=statistics.median(compute),
          observed_shadow_gap_ms=gaps, comparison_count=len(rows),
          simulated_dwell_outputs=rows),indent=2))

if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("capture", nargs="?", type=Path, default=CAPTURE)
    main(parser.parse_args().capture)
