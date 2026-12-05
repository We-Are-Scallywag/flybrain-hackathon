"""CONFIRM run for the lane 3 candidate. Refuses to run without --go (orchestrator's call, after
its PREREG is committed). Needs the lane 3 model code (branch hill-climb-lane3).

Fixed: lane3 = {split_apl: True, encoding: "orn_noise", rssi_sd_db: 6.0, p_detect: 0.7,
noise_seed: trial_base + 99}. Variants connectome / rewired / random / glom_shuffle (the role
shuffle except ORN->PN, which keeps which glomerulus feeds which PN; model._glom_shuffle; reported
with its own paired diffs connectome-glom_shuffle and glom_shuffle-rewired). CONFIRM control seeds
63030-63069 (40; tdr used 63000-63029, and 63070+ is partly used by the sim-competition lane's
own confirm runs: network seeds 63070-63076, 63080-63089, 63093-63098 and episode seeds in
638000-639599). trial_base = 630000 + (seed - 63000) * 100, so trial seeds 633000-636999;
calibration seeds 10000 + seed = 73030-73069. Per seed, the same protocol as lane3/run_lane3.py: the selftest block (5 targets
x 20 decoys from default_rng(trial_base)), then rec_hi = 40 trials at offsets 0-39 with P_DROP 0.3
/ P_CHANGE 0.2, then rec_lo = 40 trials at offsets 50-89 with 0.1 / 0.05. Same order of calls
for every variant, so the ORN-noise draws are common random numbers (checked: rng_state column).
Also run on the same seeds and trials: two dose points for the PREREG's trend test ("detect1.0"
and "detect0.4" = the fixed config with p_detect 1.0 / 0.4, sd 6 dB, all variants, same
noise_seed; trend = per seed, the connectome-rewired gap at detect0.4 minus the gap at
detect1.0); reported only: the
unfixed model (lane3 = None) for all variants, the match / jaccard scorers (they read the advert
fields, so see no sensor noise), and glom_cos at each of the three noise levels: no circuit, the
same noisy per-ORN drive averaged per glomerulus, nearest by cosine (lane3/run_glommatch.py's
glom_vec / cos / call order, copied here because that script is tied to the DEV trial base).

Run: cd flybrain && OPENBLAS_NUM_THREADS=1 uv run python demos/fly-nose/results/hill-climb/confirm_lane3.py --go [--workers N]
Runs from any copy of flybrain/ (it imports only the fly_nose package and reads the circuit pack
through it). --workers (default 3) cannot change results: every task builds its own model and
seeds its own RNGs from the control seed, and rows are sorted before writing.
Writes confirm_lane3_trials.csv (one row per seed x variant x config x regime x trial) and
confirm_lane3_selftest.csv next to this file, and prints descriptive paired CIs per regime and
pooled (per seed, top-1 over all 80 trials) and the dose trend (the pass rule lives in the PREREG,
not here).
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import multiprocessing as mp
import sys
from pathlib import Path

import numpy as np

from fly_nose import recognition as R
from fly_nose.encoder import Advert, orn_drive_lane3
from fly_nose.model import FlyNose, load_variant
from fly_nose.selftest import _device

SEEDS = tuple(range(63030, 63070))
VARIANTS = ("connectome", "rewired", "random", "glom_shuffle")
PAIRS = (("connectome", "rewired"), ("connectome", "random"), ("connectome", "glom_shuffle"),
         ("glom_shuffle", "rewired"))
FIXED = {"split_apl": True, "encoding": "orn_noise", "rssi_sd_db": 6.0, "p_detect": 0.7}
DOSE = {"detect1.0": dict(FIXED, p_detect=1.0), "detect0.4": dict(FIXED, p_detect=0.4)}
CONFIGS = {"split+orn_noise": FIXED, **DOSE, "unfixed": None}
NOISY = ("split+orn_noise", *DOSE)
REGIMES = (("rec_hi", 0.3, 0.2, 0), ("rec_lo", 0.1, 0.05, 50))
N_TGT, N_DEC, N_REC = 5, 20, 40
OUT = Path(__file__).resolve().parent


SMOKE_SEEDS = (61090, 61091)  # DEV; --dev-smoke only


def trial_base(seed: int) -> int:
    if seed in SMOKE_SEEDS:
        return 610000 + (seed - 61000) * 100
    assert 63030 <= seed <= 63069
    return 630000 + (seed - 63000) * 100


def selftest(nose: FlyNose, seed: int) -> dict:
    """Same block as lane3/run_lane3.py selftest(), on the CONFIRM trial base."""
    rng = np.random.default_rng(trial_base(seed))
    decoys = [_device(rng) for _ in range(N_DEC)]
    tdr, tdr_hi, dec = [], [], []
    for _ in range(N_TGT):
        t = _device(rng, "mfr:004c")
        nose.learn([Advert(t, -60.0)])
        ts = nose.sniff([Advert(t, -60.0)]).approach
        tl = nose.sniff([Advert(t, -70.0)]).approach
        d = np.mean([s.approach for s in nose.sniff_many([[Advert(x, -60.0)] for x in decoys])])
        dh = np.mean([s.approach for s in nose.sniff_many([[Advert(x, -50.0)] for x in decoys])])
        tdr.append(ts / d if d > 0 else 10.0)
        tdr_hi.append(tl / dh if dh > 0 else 10.0)
        dec.append(d)
    return dict(tdr=float(np.mean(tdr)), tdr_hi=float(np.mean(tdr_hi)), dec=float(np.mean(dec)))


def glom_vec(nose: FlyNose, adv: Advert, rng, sd: float, p: float) -> np.ndarray:
    n_g = len(nose.glomeruli)
    d = orn_drive_lane3([adv], nose.orn_glom, n_g, "orn_noise", rng, rssi_sd_db=sd, p_detect=p)
    ok = nose.orn_glom >= 0
    tot = np.bincount(nose.orn_glom[ok], weights=d[ok], minlength=n_g)
    return tot / np.maximum(np.bincount(nose.orn_glom[ok], minlength=n_g), 1)


def cos(a: np.ndarray, b: np.ndarray) -> float:
    n = np.linalg.norm(a) * np.linalg.norm(b)
    return float(a @ b / n) if n > 0 else 0.0


def run_glom_cos(cfg: str, seed: int) -> list[dict]:
    """Same order of draws as run_glommatch.py: one rng per seed, rec_hi then rec_lo, per trial the
    learned advert first, then the candidates in order."""
    nose = FlyNose(load_variant("connectome", seed), seed)  # only for the ORN -> glomerulus labels
    rng = np.random.default_rng(trial_base(seed) + 99)
    sd, p = CONFIGS[cfg]["rssi_sd_db"], CONFIGS[cfg]["p_detect"]
    rows = []
    for reg, pd, pc, off in REGIMES:
        R.P_DROP, R.P_CHANGE = pd, pc
        for i in range(N_REC):
            ts = trial_base(seed) + off + i
            tr = R.make_trial(ts)
            t_idx = next(k for k, c in enumerate(tr["cands"]) if c[2] == "target")
            learn = glom_vec(nose, Advert(R.tokens(tr["learn"]), R.LEARN_RSSI), rng, sd, p)
            scores = np.array(
                [cos(learn, glom_vec(nose, Advert(R.tokens(a), r), rng, sd, p)) for a, r, _ in tr["cands"]]
            )
            rows.append(dict(seed=seed, variant="glom_cos", config=cfg, regime=reg, trial_seed=ts,
                             correct=int(R.pick(scores, tr["tie_rng_seed"]) == t_idx), rng_state=""))
    return rows


def run(task):
    cfg, seed, v = task
    rows, st = [], {}
    if v == "glom_cos":
        return run_glom_cos(cfg, seed), st
    if v in ("match", "jaccard"):
        nose, method, state = None, v, ""
    else:
        lane3 = None if CONFIGS[cfg] is None else dict(CONFIGS[cfg], noise_seed=trial_base(seed) + 99)
        nose, method = FlyNose(load_variant(v, seed), seed, lane3=lane3), "connectome"
        st = dict(config=cfg, seed=seed, variant=v, **selftest(nose, seed))
    for reg, pd, pc, off in REGIMES:
        R.P_DROP, R.P_CHANGE = pd, pc
        for i in range(N_REC):
            ts = trial_base(seed) + off + i
            rows.append(dict(seed=seed, variant=v, config=cfg, regime=reg, trial_seed=ts,
                             correct=R.evaluate(R.make_trial(ts), method, nose)["correct"]))
    if nose is not None:
        state = hashlib.md5(str(nose._noise_rng.bit_generator.state).encode()).hexdigest()[:12]
    for r in rows:
        r["rng_state"] = state
    return rows, st


def paired(diff: np.ndarray) -> str:
    rng = np.random.default_rng(0)
    b = [diff[rng.integers(0, len(diff), len(diff))].mean() for _ in range(5000)]
    lo, hi = np.percentile(b, [2.5, 97.5])
    return f"{100 * diff.mean():+.1f} pp ({100 * lo:+.1f}, {100 * hi:+.1f})"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--go", action="store_true", help="the orchestrator approved the one CONFIRM run")
    ap.add_argument("--workers", type=int, default=3)
    ap.add_argument("--dev-smoke", metavar="DIR", help=argparse.SUPPRESS)
    args = ap.parse_args(argv)
    if args.dev_smoke:
        seeds, out = SMOKE_SEEDS, Path(args.dev_smoke)
        assert out.resolve() != OUT, "smoke output must not sit next to the script"
        out.mkdir(parents=True, exist_ok=True)
        print(f"DEV SMOKE on seeds {seeds}: not a result")
    elif args.go:
        seeds, out = SEEDS, OUT
    else:
        print("refusing: CONFIRM runs once, only with --go after the PREREG is committed and approved")
        return 2
    tasks = [(c, s, v) for c in CONFIGS for s in seeds for v in VARIANTS]
    tasks += [("scorer", s, m) for s in seeds for m in ("match", "jaccard")]
    tasks += [(c, s, "glom_cos") for c in NOISY for s in seeds]
    rows, st = [], []
    with mp.Pool(args.workers) as pool:
        for r, s in pool.imap_unordered(run, tasks):
            rows += r
            if s:
                st.append(s)
    with open(out / "confirm_lane3_trials.csv", "w", newline="") as f:
        w = csv.DictWriter(f, list(rows[0]))
        w.writeheader()
        w.writerows(sorted(rows, key=lambda r: (r["config"], r["seed"], r["variant"], r["trial_seed"])))
    with open(out / "confirm_lane3_selftest.csv", "w", newline="") as f:
        w = csv.DictWriter(f, list(st[0]))
        w.writeheader()
        w.writerows(sorted(st, key=lambda r: (r["config"], r["seed"], r["variant"])))

    import pandas as pd

    d = pd.DataFrame(rows)
    nz = d[d.variant.isin(VARIANTS)].groupby(["config", "seed"]).rng_state.nunique()
    print("noise RNG end state identical across variants for every (config, seed):", bool((nz == 1).all()))
    scopes = (*(r[0] for r in REGIMES), "pooled")  # pooled = per seed top-1 over all 80 trials

    def acc_of(cfg: str, scope: str):
        x = d[d.config == cfg]
        x = x if scope == "pooled" else x[x.regime == scope]
        return x.groupby(["variant", "seed"]).correct.mean().unstack(0)

    for cfg in CONFIGS:
        for scope in scopes:
            acc = acc_of(cfg, scope)
            line = f"{cfg:<16}{scope:<7}: " + " ".join(f"{v} {acc[v].mean():.3f}" for v in VARIANTS)
            for a, o in PAIRS:
                line += f" | {a}-{o} {paired((acc[a] - acc[o]).values)}"
            if cfg in NOISY:
                line += f" | glom_cos {acc['glom_cos'].mean():.3f}"
                line += f" | connectome-glom_cos {paired((acc['connectome'] - acc['glom_cos']).values)}"
            print(line)
    for scope in scopes:  # dose trend, per seed: the real-minus-shuffled gap at detect 0.4 minus at 1.0
        lo, hi = acc_of("detect1.0", scope), acc_of("detect0.4", scope)
        for a, o in (("connectome", "rewired"), ("connectome", "glom_shuffle")):
            t = (hi[a] - hi[o]) - (lo[a] - lo[o])
            print(f"trend {scope:<7}: ({a}-{o} at detect0.4) - (same at detect1.0) {paired(t.values)}")
    for scope in scopes:
        x = d[d.config == "scorer"]
        x = x if scope == "pooled" else x[x.regime == scope]
        print(f"scorers {scope}: match {x[x.variant == 'match'].correct.mean():.3f} "
              f"jaccard {x[x.variant == 'jaccard'].correct.mean():.3f}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
