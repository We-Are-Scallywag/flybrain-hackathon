"""Replay measured radio and circuit decisions through the actual C++ follow controller."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import shutil
from statistics import median
import subprocess
import tempfile

from fly_nose_io.competition.biboard.module.tests.check_trace import PACKET, WINDOW
from fly_nose_io.competition.edge.model_export import generate

MODULE = Path(__file__).resolve().parents[1] / "module"
EDGE = MODULE.parents[1] / "edge"


def replay(trace):
    events, samples, ids = [], [[],[]], None
    interval = None
    # Input is the independently score-checked one-second USB observer JSONL.
    for line in trace.read_text().splitlines():
        row = json.loads(line).get("rx","")
        if row.startswith("FN interval_ms="):
            interval = int(row.split("=")[1])
            if interval not in (1000,1500): raise ValueError("unsupported continuous interval")
        elif row.startswith("FN ready "):
            if ids is not None: raise ValueError("duplicate boot")
            ids = tuple(x.split("=")[1] for x in row.split()[2:])
        elif m := PACKET.fullmatch(row):
            ms,role,rssi=map(int,m.groups())
            samples[role].append(rssi)
            events.append((ms, f"P {ms} {role} {rssi}"))
        elif m := WINDOW.fullmatch(row):
            end,nt,nd,s0,s1,sel,us=m.groups()
            if list(map(len,samples)) != [int(nt),int(nd)]:
                raise ValueError("packet count mismatch")
            t,d = (median(g) if g else 0 for g in samples)
            pub = int(end) + math.ceil(int(us)/1000)
            kind = ["none","teaching","target","decoy","tie"].index(sel)
            events.append((pub, f"W {pub} {end} {kind} {nt} {nd} {t} {d} {s0} {s1}"))
            samples=[[],[]]
    if interval is None or ids is None or not events or any(samples): raise ValueError("incomplete trace")
    with tempfile.TemporaryDirectory() as tmp:
        dest=Path(tmp)
        generate(dest, ids)
        stage=dest/'competition/edge/src'
        shutil.copytree(EDGE/'src',stage)
        shutil.copytree(EDGE.parents[1]/'scanner/src',dest/'scanner/src')
        h=stage/'window.h'; s=h.read_text()
        needle="constexpr unsigned windowMs = 500, capacity = 128;"
        if s.count(needle)!=1: raise ValueError("unexpected graph clock")
        h.write_text(s.replace(needle,needle.replace("500",str(interval))))
        exe=dest/'follow'
        subprocess.run(["c++","-std=c++11","-Wall","-Werror","-O2",f"-DFLYNOSE_DOG_WINDOW_MS={interval}",
                        "-I",str(MODULE),"-I",str(stage),"-I",str(dest),str(MODULE/'tests/follow_driver.cpp'),"-o",str(exe)],check=True)
        stream="".join(e+"\n" for _,e in sorted(events))
        run=subprocess.run([exe],input=stream,text=True,capture_output=True,check=True)
    return {"source_sha256":hashlib.sha256(trace.read_bytes()).hexdigest(),
            "transitions":[{"device_relative_ms":int(line.split()[0]),"state":line.split()[1]}
                           for line in run.stdout.splitlines()],
            "scope":"Retrospective motion-free replay. The receiver stayed where the operator placed it. Publication time approximated by window end plus measured inference, rounded up to ms. Raw events at equal timestamps precede a decision."}

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("trace",type=Path)
    print(json.dumps(replay(p.parse_args().trace),indent=2))
