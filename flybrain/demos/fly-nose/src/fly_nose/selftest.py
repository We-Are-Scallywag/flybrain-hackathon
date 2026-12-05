"""Does the circuit smell? Sparseness, target-vs-decoy discrimination, concentration invariance,
for the real wiring and the two controls."""

from __future__ import annotations

import argparse
import sys
import time

import numpy as np

from .encoder import Advert
from .model import FlyNose, load_variant

VARIANTS = ("connectome", "rewired", "random")
LEARN_RSSI = -60.0
N_TARGETS = 10
N_DECOYS = 40
RSSI_SWEEP = (-90.0, -80.0, -70.0, -60.0, -50.0)


def _device(rng: np.random.Generator, mfr: str | None = None) -> tuple[str, ...]:
    return (
        mfr or f"mfr:{rng.integers(1 << 16):04x}",
        f"uuid:{rng.integers(1 << 62):x}",
        f"name:{rng.integers(1 << 40):x}",
    )


def evaluate(variant: str, seed: int) -> dict:
    nose = FlyNose(load_variant(variant, seed), seed)
    rng = np.random.default_rng(seed)
    rows = {k: [] for k in ("sparse", "tdr", "tdr_hi", "conf_hi", "tdr_mfr", "inv", "tgt", "dec")}
    decoys = [_device(rng) for _ in range(N_DECOYS)]
    for _ in range(N_TARGETS):
        target = _device(rng, "mfr:004c")
        nose.learn([Advert(target, LEARN_RSSI)])
        t_same = nose.sniff([Advert(target, LEARN_RSSI)])
        sweep = nose.sniff_many([[Advert(target, r)] for r in RSSI_SWEEP])
        dec = nose.sniff_many([[Advert(d, LEARN_RSSI)] for d in decoys])
        dec_hi = nose.sniff_many([[Advert(d, -50.0)] for d in decoys])
        tgt_lo = nose.sniff([Advert(target, -70.0)])
        mfr_dec = nose.sniff_many(
            [[Advert(_device(rng, "mfr:004c"), LEARN_RSSI)] for _ in range(20)]
        )
        mean = lambda xs: float(np.mean([x.approach for x in xs]))
        ratio = lambda a, b: a / b if b > 0 else float("inf")
        rows["sparse"] += [s.kc_active.mean() for s in [t_same, *sweep, *dec]]
        rows["tgt"].append(t_same.approach)
        rows["dec"].append(mean(dec))
        rows["tdr"].append(ratio(t_same.approach, mean(dec)))
        rows["tdr_hi"].append(ratio(tgt_lo.approach, mean(dec_hi)))
        rows["conf_hi"].append(np.mean([d.approach >= tgt_lo.approach for d in dec_hi]))
        rows["tdr_mfr"].append(ratio(t_same.approach, mean(mfr_dec)))
        a = [s.approach for s in sweep]
        rows["inv"].append(min(a) / max(a) if max(a) > 0 else 0.0)
    out = {k: float(np.mean(v)) for k, v in rows.items()}
    out["cal_sparse"] = nose.calibration["kc_active_fraction"]
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="fly-nose-selftest", description=__doc__)
    ap.add_argument("--seeds", type=int, nargs="+", default=[0, 1, 2])
    a = ap.parse_args(argv)
    t0 = time.time()
    head = (
        f"{'variant':<11}{'seed':>4}{'KCactive':>9}{'T/D':>7}{'T/D decoy':>10}{'decoy>=T':>9}"
        f"{'T/D same':>9}{'invar':>7}{'appr T':>8}{'appr D':>8}"
    )
    print(head)
    print(f"{'':<15}{'%':>5}{'':>6}{'louder':>11}{'(louder)':>9}{'mfr':>9}{'min/max':>7}")
    summary = {v: [] for v in VARIANTS}
    for v in VARIANTS:
        for seed in a.seeds:
            r = evaluate(v, seed)
            summary[v].append(r)
            print(
                f"{v:<11}{seed:>4}{100 * r['sparse']:>8.1f}%{r['tdr']:>7.2f}{r['tdr_hi']:>10.2f}"
                f"{100 * r['conf_hi']:>8.1f}%{r['tdr_mfr']:>9.2f}{r['inv']:>7.2f}"
                f"{r['tgt']:>8.2f}{r['dec']:>8.2f}",
                flush=True,
            )
    print("\nmean over seeds")
    for v in VARIANTS:
        m = {k: float(np.mean([r[k] for r in summary[v]])) for k in summary[v][0]}
        print(
            f"{v:<11}{'':>4}{100 * m['sparse']:>8.1f}%{m['tdr']:>7.2f}{m['tdr_hi']:>10.2f}"
            f"{100 * m['conf_hi']:>8.1f}%{m['tdr_mfr']:>9.2f}{m['inv']:>7.2f}"
            f"{m['tgt']:>8.2f}{m['dec']:>8.2f}"
        )
    print(
        "\nT/D: approach to the learned target / mean approach to 40 random decoys (same loudness)."
        "\nT/D decoy louder: target at -70 dBm vs decoys at -50 dBm. decoy>=T: share of those decoys"
        "\nscoring at least the target. T/D mfr: decoys sharing the target's manufacturer token."
        "\ninvar: min/max of the target's approach at -90..-50 dBm (1 = fully concentration-invariant)."
        f"\n{N_TARGETS} targets x {N_DECOYS} decoys per row; {time.time() - t0:.0f}s"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
