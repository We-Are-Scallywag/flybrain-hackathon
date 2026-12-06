"""Host replay of the embedded Kenyon-cell matcher, using synthetic BLE windows.

Run from the repo root: python -m fly_nose_io.competition.odor_perturbation.beacon_overlap
The 64 targets, one foil per possible overlap, and all valid one-bit UUID
neighbors are generated independently of circuit outputs. Pair counts are
balanced by design and do not estimate population frequencies.
"""
import argparse
from collections import Counter
import csv
from pathlib import Path
import random
import statistics
import subprocess
import tempfile
import uuid

from ..edge import model_export

HERE = Path(__file__).resolve().parent
TARGETS = 64
TEACH_DBM = -60
QUERY_DBM = (-60, -70)

# Compile the same headers as the ESP32. OpenSSL supplies the host SHA-256
# primitive to the Fly Nose BiBoard enrollment code in place of mbedTLS.
RUNNER = r"""
#include "window.h"
#include "pair.h"
#include <openssl/sha.h>
#include <cassert>
#include <iomanip>
#include <iostream>
#include <string>
int main() {
    fly::Responder check;
    assert(check.selfTest());
    std::string a,b;
    int taught,query;
    while(std::cin >> a >> b >> taught >> query) {
        Selector ids[2]{};
        uint8_t raw[32];
        assert(parse_selector(a.c_str(),ids[0]) && parse_selector(b.c_str(),ids[1]));
        for(int i=0;i<2;++i)
            for(int j=0;j<16;++j) raw[16*i+j]=ids[i].little_endian[15-j];
        scentpair::Pair pair;
        assert(scentpair::makePair(raw,pair,[](const uint8_t *in,size_t n,uint8_t *out){
            return SHA256(in,n,out)!=nullptr;
        }));
        unsigned shared=0;
        for(auto x:pair.channels[0]) for(auto y:pair.channels[1]) shared+=(x==y);
        auto present=[&](bool teaching){
            fly::Window w{};
            for(unsigned i=0;i<(teaching?1u:2u);++i) {
                uint8_t adv[18]={17,7};
                std::memcpy(adv+2,ids[i].little_endian,16);
                int rssi=teaching?taught:query;
                int role=fly::selectAdvertisement(adv,18,rssi,ids);
                assert(role==int(i));
                for(unsigned k=0;k<3;++k)
                    w.raw[w.size++]={10+k*100+i, uint8_t(role), int8_t(rssi)};
            }
            w.end=fly::windowMs;
            return w;
        };
        fly::Responder model;
        auto teach=model.evaluate(present(true),pair.channels[0],pair.channels[1]);
        auto d=model.evaluate(present(false),pair.channels[0],pair.channels[1]);
        std::cout<<shared<<' '<<int(teach.selected)<<' '<<int(d.selected)<<' '
                 <<std::setprecision(17)<<d.scores[0]<<' '<<d.scores[1]<<'\n';
    }
}
"""


def make_pairs(first_stream=False):
    rng = random.Random(654222)
    def draw():
        return str(uuid.UUID(int=rng.getrandbits(128), version=4))
    targets = [draw() for _ in range(TARGETS)]
    assert len(set(targets)) == TARGETS
    sets = [frozenset(model_export.channels(key)) for key in targets]
    assert len(set(sets)) == TARGETS
    if first_stream:
        # Preserve the original common-stream experiment for reproducibility.
        foils = [{} for _ in targets]
        active = set(range(TARGETS))
        while active:
            key = draw()
            if key in targets:
                continue
            pattern = frozenset(model_export.channels(key))
            for i in list(active):
                shared = len(sets[i] & pattern)
                foils[i].setdefault(shared, key)
                if len(foils[i]) == 4:
                    active.remove(i)
    else:
        # Draw separate foils for each target. An exact channel collision is
        # rare; one shared stream can fill those bins because all target sets are
        # unique and a complete collision has the same input as its target.
        foils = []
        target_ids = set(targets)
        for pattern in sets:
            choices = {}
            while not all(k in choices for k in (0, 1, 2)):
                key = draw()
                if key not in target_ids:
                    k = len(pattern.intersection(model_export.channels(key)))
                    choices.setdefault(k, key)
            foils.append(choices)
        remaining = {pattern: i for i, pattern in enumerate(sets) if 3 not in foils[i]}
        while remaining:
            key = draw()
            if key not in target_ids:
                i = remaining.pop(frozenset(model_export.channels(key)), None)
                if i is not None:
                    foils[i][3] = key
    bits = Counter()
    for target, pattern in zip(targets, sets):
        raw = uuid.UUID(target).int
        for bit in range(128):
            neighbor = uuid.UUID(int=raw ^ (1 << bit))
            if neighbor.version == 4:
                bits[len(pattern.intersection(model_export.channels(str(neighbor))))] += 1
    assert sum(bits.values()) == TARGETS * 122
    return [(a, cases[k], k) for a, cases in zip(targets, foils) for k in range(4)], bits


def run(path, first_stream=False):
    pairs, flips = make_pairs(first_stream)
    trials = [(a, b, k, q) for a, b, k in pairs for q in QUERY_DBM]
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        model_export.generate(tmp, model_export.FIXTURE_PAIR)
        cpp = tmp / "run.cpp"
        cpp.write_text(RUNNER)
        exe = tmp / "run"
        subprocess.run(["c++", "-std=c++11", "-O2", "-ffp-contract=off", "-I", tmp,
                        "-I", model_export.HERE / "src",
                        "-I", HERE.parent / "biboard/ble_enrollment",
                        cpp, "-lcrypto", "-o", exe], check=True)
        stdin = "".join(f"{a} {b} {TEACH_DBM} {q}\n" for a,b,k,q in trials)
        out = subprocess.run([exe], input=stdin, capture_output=True, text=True, check=True)
    cases = {}
    for (_, _, shared, q), line in zip(trials, out.stdout.splitlines(), strict=True):
        matched, teaching, choice, s0, s1 = line.split()
        assert int(matched) == shared
        cases.setdefault((q,shared), []).append((int(teaching), int(choice), float(s0), float(s1)))
    rows=[]
    for (q,shared), case in sorted(cases.items(), reverse=True):
        taught = [row for row in case if row[0] == 1]
        votes = Counter(r[1] for r in taught)
        assert not votes[1] and len(case) == TARGETS
        rows.append(dict(assay="paired_beacons", teach_dbm=TEACH_DBM, query_dbm=q,
                         shared_channels=shared, cases=len(case),
                         distinct_foil_uuids=len({b for a,b,k in pairs if k==shared}),
                         unable_to_teach=len(case)-len(taught),
                         target=votes[2], decoy=votes[3], tie=votes[4], neither=votes[0],
                         mean_target_score=statistics.mean(r[2] for r in taught),
                         mean_decoy_score=statistics.mean(r[3] for r in taught),
                         decoy_score_at_least_half=sum(r[3]>=.5 for r in taught)))
    headers=list(rows[0])
    rows += [dict(assay="single_uuid_bit_flip",shared_channels=k,cases=flips[k]) for k in range(4)]
    with path.open("w",newline="") as f:
        w=csv.DictWriter(f,fieldnames=headers,lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


if __name__ == "__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out", type=Path)
    p.add_argument("--first-stream", action="store_true", help="replay the original shared foil stream")
    args=p.parse_args()
    name="beacon_summary_first_stream.csv" if args.first_stream else "beacon_summary.csv"
    run(args.out or HERE/name, args.first_stream)
