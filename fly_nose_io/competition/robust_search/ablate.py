"""Toggle simulator perturbations and reproduce both endpoint conditions from the original audit."""
import gzip
import io
import itertools
import json
import math
from pathlib import Path

from fly_nose_io.competition.navigation.experiment import stats, trial
from fly_nose_io.competition.navigation.field import Arena,Field
from fly_nose_io.competition.navigation.policies import ActiveProbe

HERE=Path(__file__).parent
FACTORS=("spatial","temporal","outage")


class DiagnosticField(Field):
    def __init__(self,arena,seed,factors):
        super().__init__(arena,seed)
        self.factors=factors
        self.clock_phase=(seed*1667)%19_000

    def packets(self,now,pos):
        if "outage" in self.factors and (now+self.clock_phase)%19_000 < 2000:
            return
        for pkt in super().packets(now,pos):
            a,b=self.phase[pkt["session_id"]]
            x,y=pos
            db=0.
            if "spatial" in self.factors:
                db += 3*math.sin(11*x+6*y+a) + 2*math.sin(-3*x+14*y+b)
            if "temporal" in self.factors:
                db -= 3.5*(1+math.cos(now*math.tau/8300+a))
            yield {**pkt,"rssi_dbm":round(pkt["rssi_dbm"]+db)}


def main():
    original=json.loads((HERE.parent/"navigation/results/transfer.json").read_text())
    old={case["seed"]:case["conditions"] for case in original["cases"]}
    cases, by_condition=[],{}
    arena=Arena()
    with gzip.GzipFile(filename=str(HERE/"results/components-traces.jsonl.gz"),mode="wb",mtime=0) as gz, io.TextIOWrapper(gz) as stream:
        for flags in itertools.product((False,True), repeat=3):
            factors={name for name,enabled in zip(FACTORS,flags,strict=True) if enabled}
            condition="+".join(name for name in FACTORS if name in factors) or "mild"
            results=[]
            for seed in range(2000,2048):
                summary,trace=trial(arena,DiagnosticField(arena,seed,factors),ActiveProbe(1))
                if not factors or len(factors)==3:
                    predecessor="stress" if factors else "original"
                    if old[seed][predecessor]["fit"] != summary:
                        raise ValueError(f"does not reproduce original {seed}/{condition}")
                cases.append({"seed":seed,"components":condition,**summary})
                stream.write(json.dumps({"seed":seed,"components":condition,**trace},separators=(",",":"))+"\n")
                results.append(summary)
            by_condition[condition]=stats(results)
    (HERE/"results/components.json").write_text(json.dumps({"metrics":by_condition,"cases":cases},indent=1)+"\n")
    print({key:row["arrivals"] for key,row in by_condition.items()})


if __name__ == "__main__":
    main()
