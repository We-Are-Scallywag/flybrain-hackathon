"""Archive enrolled radio data and motor decisions from a completed JSONL observer capture."""
import argparse
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path
import re
from statistics import median
from fly_nose_io.competition.biboard.module.tests.check_trace import PACKET, WINDOW, check


def audit(source, prefix, target, control):
    raw = source.read_bytes()
    rows = list(map(json.loads, raw.splitlines()))
    if not rows or any(rows[i]["elapsed_ms"] < rows[i-1]["elapsed_ms"] for i in range(1,len(rows))):
        raise ValueError("empty or nonmonotonic trace")
    kept = [r for r in rows if "tx" in r or
            r.get("rx","").startswith(("FN ", "Touched:", "EXCEPTION:", "Low power:")) or
            r.get("rx") in ("Bittle X","B10_250717","d","up","k")]
    lines = [r["rx"] for r in kept if "rx" in r]
    diags = [m for row in lines if (m := WINDOW.fullmatch(row))]
    pkt = [m for row in lines if (m := PACKET.fullmatch(row))]
    choices = Counter(m[6] for m in diags)
    interval = next((int(s.split("=")[1]) for s in lines if s.startswith("FN interval_ms=")),500)
    per_window = defaultdict(lambda:[[],[]])
    for m in pkt:
        per_window[(int(m[1])//interval+1)*interval][int(m[2])].append(int(m[3]))
    stronger = Counter()
    exact = Counter()
    taught = False
    for m in diags:
        if m[6]=="teaching":
            taught=True
            continue
        if not taught:
            continue
        levels=per_window[int(m[1])]
        t,d=[median(v) if v else None for v in levels]
        if t is not None and d is not None:
            strongest="target" if t>d else "decoy" if t<d else "tie"
            stronger[f"circuit_{m[6]}_stronger_{strongest}"] += 1
        selector="target" if t is not None else "none"
        exact[f"circuit_{m[6]}_exact_{selector}"] += 1

    level_decisions = [r for r in kept if r.get("rx","").startswith("FN level end ")]
    ending = [m for line in lines if (m := re.fullmatch(
        r"FN (follow|trail|contact) ended=(\S+) frames=(\d+) elapsed_ms=(\d+)", line))]
    if len(ending)>1: raise ValueError("multiple gait attempts in one capture")
    result = None
    if ending:
        mode,reason,frames,duration = ending[0].groups()
        result = {"mode":mode,"termination":reason,"requested_gait_frames":int(frames),
                  "device_reported_gait_ms":int(duration),
                  "physical_endpoint":"Requires operator observation or independent tracking."}
    summary = {
        "gait": result,
        "stationary_imu_checks": level_decisions,
        "source_sha256": hashlib.sha256(raw).hexdigest(),
        "enrolled_reports": [sum(int(m[2]) == i for m in pkt) for i in [0,1]],
        "median_packet_rssi_dbm": [
            median(vals) if (vals := [int(m[3]) for m in pkt if int(m[2]) == i]) else None
            for i in [0,1]],
        "closed_windows": len(diags), "simultaneous_windows": sum(int(m[2])>0 and int(m[3])>0 for m in diags),
        "device_choices": dict(choices),
        "both_present_post_teach_comparison_with_stronger_median_rssi": dict(stronger),
        "post_teach_comparison_with_known_exact_target_selector": dict(exact),
        "compute_median_us_by_choice": {
            c:median(int(m[7]) for m in diags if m[6]==c) for c in choices},
        "motion_events": [r for r in kept if r.get("rx","").startswith(
            ("FN contact ", "FN follow ", "FN trail ", "FN head ", "FN shadow ", "FN rejected ", "FN override ", "EXCEPTION:"))],
        "last_host_command": next((r for r in reversed(kept) if "tx" in r), None),
        "last_rx_record": next((r for r in reversed(kept) if "rx" in r), None),
        "outcome_scope":"Onboard software records. A motor write alone cannot establish physical displacement or stopping."
    }
    teaching_index = next((i for i,m in enumerate(diags) if m[6]=="teaching"), None)
    if teaching_index is not None and len(diags)>teaching_index+1:
        summary["independent_replay"] = check(lines,target,control)
    else:
        summary["independent_replay"] = {"status":"no_post_teaching_decision"}
    prefix.parent.mkdir(parents=True,exist_ok=True)
    for path, data in [
        (prefix.parent/(prefix.name+"-events.jsonl"), "".join(json.dumps(r,separators=(",",":"))+"\n" for r in kept)),
        (prefix.parent/(prefix.name+"-summary.json"), json.dumps(summary,indent=2)+"\n")]:
        with path.open("x") as f: f.write(data)
    return summary


if __name__ == "__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("capture",type=Path)
    p.add_argument("output_prefix",type=Path)
    p.add_argument("--target",required=True)
    p.add_argument("--control",required=True)
    a=p.parse_args()
    print(json.dumps(audit(a.capture,a.output_prefix,a.target,a.control),indent=2))
