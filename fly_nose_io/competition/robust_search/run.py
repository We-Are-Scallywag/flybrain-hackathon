"""Freeze development selection separately before opening fresh captured-room trials."""
import argparse
import gzip
import io
import json
from pathlib import Path

from fly_nose_io.competition.navigation.experiment import paired, stats, trial
from fly_nose_io.competition.navigation.field import Arena, Field
from fly_nose_io.competition.navigation.policies import ActiveProbe, Probe
from fly_nose_io.competition.navigation.transfer import Gradient, Stress
from .search import Search

HERE = Path(__file__).parent


def candidates(split, selected):
    grad = ActiveProbe(1)
    grad.fit = Gradient()
    result = {"fit":ActiveProbe(1), "gradient":grad, "probe":Probe(0)}
    for mode in ("correlated","scout"):
        lengths = (1,2) if split == "dev" else (selected[mode],)
        for length in lengths:
            result[f"{mode}_{length}"] = Search(length,mode=="scout")
    return result


def run(split,out):
    arena = Arena()
    seeds = range(5100,5112) if split=="dev" else range(6100,6148)
    selected = {} if split=="dev" else json.loads((HERE/"selected.json").read_text())
    cases = []
    out.mkdir(exist_ok=True,parents=True)
    with gzip.GzipFile(filename=str(out/f"{split}-traces.jsonl.gz"),mode="wb",mtime=0) as gz, io.TextIOWrapper(gz) as f:
        for seed in seeds:
            case = {"seed":seed, "conditions":{}}
            for mode,field in (("mild",Field),("stress",Stress)):
                scene = field(arena,seed)
                policies = candidates(split,selected)
                summaries = {}
                for name,policy in policies.items():
                    summary, trace = trial(arena,scene,policy)
                    summaries[name]=summary
                    f.write(json.dumps({"seed":seed,"field":mode,"policy":name,**trace},separators=(",",":"))+"\n")
                case["conditions"][mode] = summaries
                case.update(start=scene.start, target=scene.target, heading=scene.heading, decoy=scene.decoy)
            cases.append(case)
    result = {"cases":cases,"metrics":{},"contrasts":{}}
    for condition in ("mild","stress"):
        scores = [c["conditions"][condition] for c in cases]
        result["metrics"][condition] = {k:stats([s[k] for s in scores]) for k in policies}
        if split == "heldout":
            result["contrasts"][condition] = [
                paired(scores, f"{mode}_{selected[mode]}", base)
                for mode in ("correlated","scout") for base in ("fit","gradient","probe")]
    if split == "dev":
        for mode in ("correlated","scout"):
            def key(length):
                stats_pair = [metrics[f"{mode}_{length}"] for metrics in result["metrics"].values()]
                return sum(m["arrivals"] for m in stats_pair), -sum(m["mean_closest_m"] for m in stats_pair), -length
            selected[mode] = max((1,2),key=key)
    result["selected"] = selected
    (out/f"{split}.json").write_text(json.dumps(result,indent=1)+"\n")
    print(split,selected,{c:{m:x['arrivals'] for m,x in v.items()} for c,v in result['metrics'].items()})


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("split",choices=["dev","heldout"])
    ap.add_argument("--out",type=Path,default=HERE/"results")
    args=ap.parse_args()
    run(args.split,args.out)
