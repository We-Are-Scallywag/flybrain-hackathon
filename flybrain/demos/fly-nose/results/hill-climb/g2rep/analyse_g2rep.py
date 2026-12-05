"""Tables for the g2 replication (DEV only) from rows.jsonl (run_g2rep.py) and fair_a.jsonl.

Paired per-seed differences real - shuffled and real - random, percentile bootstrap 95% CI over
seeds (5000 resamples, default_rng(0) for every interval).
Usage: python analyse_g2rep.py rows.jsonl [fair_a.jsonl [diag_sim.jsonl]] > tables.md
"""

from __future__ import annotations

import json
import sys
from collections import defaultdict

import numpy as np

VARIANTS = ("connectome", "rewired", "random")
NAMES = {"connectome": "real", "rewired": "shuffled", "random": "random"}
METRICS = ("rec_hi", "rec_lo", "tdr", "tdr_hi", "dec", "inv")
PCT = {"rec_hi", "rec_lo"}
ORDER = [
    "none", "a", "b", "c", "d", "bcd", "abcd",
    "a_role", "a_orig", "a_nts", "abcd_role", "abcd_orig", "abcd_nts",
    "none+ln", "abcd+ln", "none+orn", "none+known", "none+amine", "none+amine+orn",
    "none+all+orn", "abcd+orn", "abcd+amine+orn", "abcd+all+orn",
]  # fmt: skip


def ci(d: np.ndarray) -> tuple[float, float]:
    rng = np.random.default_rng(0)
    boots = d[rng.integers(0, len(d), (5000, len(d)))].mean(1)
    lo, hi = np.percentile(boots, [2.5, 97.5])
    return float(lo), float(hi)


def fmt(x: float, m: str) -> str:
    return f"{100 * x:.1f}%" if m in PCT else f"{x:.2f}"


def fmt_d(d: np.ndarray, m: str) -> str:
    lo, hi = ci(d)
    k = 100 if m in PCT else 1
    unit = " pp" if m in PCT else ""
    verdict = "win" if lo > 0 else "loss" if hi < 0 else "tie"
    if m == "dec":  # lower decoy approach is better, so no win/loss word
        verdict = "higher" if lo > 0 else "lower" if hi < 0 else "same"
    return f"{k * d.mean():+.{1 if m in PCT else 2}f}{unit} ({k * lo:+.{1 if m in PCT else 2}f} to {k * hi:+.{1 if m in PCT else 2}f}) {verdict}"


def main() -> None:
    rows = [json.loads(line) for line in open(sys.argv[1]) if line.strip()]
    by: dict = defaultdict(dict)  # (config, variant) -> seed -> row
    for r in rows:
        by[(r["config"], r["variant"])][r["seed"]] = r
    seeds = sorted(by[("none", "connectome")])
    configs = [c for c in ORDER if (c, "connectome") in by]

    def vec(c: str, v: str, m: str) -> np.ndarray:
        missing = [s for s in seeds if s not in by[(c, v)]]
        if missing:
            raise SystemExit(f"{c} {v}: missing seeds {missing}")
        return np.array([by[(c, v)][s][m] for s in seeds])

    out = [f"Seeds: {seeds[0]}-{seeds[-1]} ({len(seeds)} networks), 40 trials per regime per seed."]
    out += ["", "## Token matchers on the same trials (reference)", "",
            "| method | rec_hi | rec_lo |", "|---|---|---|"]  # fmt: skip
    for m in ("match", "jaccard"):
        if ("ref", m) in by:
            out.append(f"| {m} | {fmt(vec('ref', m, 'rec_hi').mean(), 'rec_hi')} "
                       f"| {fmt(vec('ref', m, 'rec_lo').mean(), 'rec_lo')} |")  # fmt: skip

    out += ["", "## Recognition top-1, every config", "",
            "win / loss / tie = the paired 95% CI is above / below / spans zero.", "",
            "| config | regime | real | shuffled | random | real - shuffled (95% CI) | real - random (95% CI) |",
            "|---|---|---|---|---|---|---|"]  # fmt: skip
    for c in configs:
        for m in ("rec_hi", "rec_lo"):
            x = {v: vec(c, v, m) for v in VARIANTS}
            out.append(
                f"| {c} | {m} | " + " | ".join(fmt(x[v].mean(), m) for v in VARIANTS)
                + f" | {fmt_d(x['connectome'] - x['rewired'], m)}"
                + f" | {fmt_d(x['connectome'] - x['random'], m)} |"
            )  # fmt: skip

    out += ["", "## Change against the original model, within each wiring (paired by seed)", "",
            "Shows whether a gap opens because real improves or because a control gets worse.", "",
            "| config | regime | real | shuffled | random |", "|---|---|---|---|---|"]  # fmt: skip
    for c in configs:
        if c == "none":
            continue
        for m in ("rec_hi", "rec_lo"):
            out.append(f"| {c} | {m} | " + " | ".join(
                fmt_d(vec(c, v, m) - vec("none", v, m), m) for v in VARIANTS) + " |")  # fmt: skip

    out += ["", "## Post hoc: real under its best configs against shuffled under ITS best configs", "",
            "Same seeds and trials, so the differences are paired. This drops the same-calibration "
            "rule on purpose: it asks whether the controls only lose because the change hurts them.", "",
            "| real config | shuffled config | regime | real | shuffled | real - shuffled (95% CI) |",
            "|---|---|---|---|---|---|"]  # fmt: skip
    for cr in ("abcd", "a_role", "none+amine+orn"):
        for cs in ("none", "b"):
            for m in ("rec_hi", "rec_lo"):
                x, y = vec(cr, "connectome", m), vec(cs, "rewired", m)
                out.append(f"| {cr} | {cs} | {m} | {fmt(x.mean(), m)} | {fmt(y.mean(), m)} "
                           f"| {fmt_d(x - y, m)} |")  # fmt: skip

    out += ["", "## Self-test metrics, every config", "",
            "tdr: target / mean decoy approach at equal loudness. tdr_hi: target at -70 dBm against "
            "decoys at -50 dBm. dec: mean decoy approach. inv: min/max of the target's approach over "
            "-90..-50 dBm (1 = loudness-invariant). For dec the last word says whether real's decoy "
            "approach is lower (better) or higher than the control's.", "",
            "| config | metric | real | shuffled | random | real - shuffled (95% CI) | real - random (95% CI) |",
            "|---|---|---|---|---|---|---|"]  # fmt: skip
    for c in configs:
        for m in ("tdr", "tdr_hi", "dec", "inv"):
            x = {v: vec(c, v, m) for v in VARIANTS}
            out.append(
                f"| {c} | {m} | " + " | ".join(fmt(x[v].mean(), m) for v in VARIANTS)
                + f" | {fmt_d(x['connectome'] - x['rewired'], m)}"
                + f" | {fmt_d(x['connectome'] - x['random'], m)} |"
            )  # fmt: skip

    out += ["", "## KC sparsity reached by the calibration (target 10%)", "",
            "cal: fraction of KCs active on the 40 calibration odors by the config's own criterion "
            "(r > 0, or pre > theta when the readout flag is on). r>0 and pre>theta: both criteria "
            "on 20 self-test decoys at -60 dBm. Mean over seeds [min, max].", "",
            "| config | wiring | cal | r>0 on decoys | pre>theta on decoys |", "|---|---|---|---|---|"]  # fmt: skip

    def rng3(x: np.ndarray) -> str:
        return f"{100 * x.mean():.2f}% [{100 * x.min():.2f}, {100 * x.max():.2f}]"

    for c in configs:
        for v in VARIANTS:
            cal = np.array([by[(c, v)][s]["cal"]["kc_active_fraction"] for s in seeds])
            out.append(f"| {c} | {NAMES[v]} | {rng3(cal)} | {rng3(vec(c, v, 'stim_frac_r'))} "
                       f"| {rng3(vec(c, v, 'stim_frac_pre'))} |")  # fmt: skip

    out += ["", "## Calibrated gains (median over seeds)", "",
            "| config | wiring | PN | LN | KC | APL | MBON | KC threshold | pn_ref | ORN gain | ORN feedback / drive |",
            "|---|---|---|---|---|---|---|---|---|---|---|"]  # fmt: skip
    for c in configs:
        for v in VARIANTS:
            cals = [by[(c, v)][s]["cal"] for s in seeds]
            g = [f"{np.median([k['gain'][r] for k in cals]):.3g}" for r in ("PN", "LN", "KC", "APL", "MBON")]
            extra = [f"{np.median([k[key] for k in cals]):.3g}" if key in cals[0] else "-"
                     for key in ("theta_kc", "pn_ref", "orn_gain", "orn_fb_signed")]  # fmt: skip
            out.append(f"| {c} | {NAMES[v]} | " + " | ".join(g + extra) + " |")

    if len(sys.argv) > 2:
        frows = [json.loads(line) for line in open(sys.argv[2]) if line.strip()]
        out += fairness(frows)
        out += effective_gain(frows, by, seeds, configs)
    if len(sys.argv) > 3:
        out += similarity([json.loads(line) for line in open(sys.argv[3]) if line.strip()])
    print("\n".join(out))


def fairness(rows: list[dict]) -> list[str]:
    by = defaultdict(list)
    for r in rows:
        by[r["variant"]].append(r)

    def med(v: str, f) -> float:
        return float(np.median([f(r) for r in by[v]]))

    out = ["", "## What change (a) does to each matrix (median over control seeds)", "",
           "Row sum = a neuron's total input synapses, which (a) divides by. CV = sd / mean over "
           "the neurons of that role that have any input.", "",
           "| post role | quantity | real | shuffled | random |", "|---|---|---|---|---|"]  # fmt: skip
    for role in ("PN", "LN", "KC", "MBON", "ORN"):
        for q in ("zero", "median", "cv", "min", "max"):
            out.append(f"| {role} | row sum {q} | " + " | ".join(
                f"{med(v, lambda r: r['row_sum'][role].get(q, 0)):.3g}" for v in VARIANTS) + " |")  # fmt: skip
    out += ["", "| quantity | real | shuffled | random |", "|---|---|---|---|"]
    simple = [
        ("PNs with any ORN input", lambda r: r["pn_with_orn_input"]),
        ("PN: share of its ORN input from its top glomerulus", lambda r: r["pn_purity_mean"]),
        ("PN: effective number of glomeruli feeding it", lambda r: r["pn_n_glom_eff"]),
        ("PN: ORN synapses in, CV over PNs", lambda r: r["pn_orn_in"]["cv"]),
        ("PN: ORN share of all input after (a)", lambda r: r["pn_orn_share_norm"]),
        ("glomerulus -> all PNs gain, raw: max/min", lambda r: r["glom_gain_raw"]["max"] / r["glom_gain_raw"]["min"]),
        ("glomerulus -> all PNs gain, raw: CV", lambda r: r["glom_gain_raw"]["cv"]),
        ("glomerulus -> all PNs gain, after (a): max/min", lambda r: r["glom_gain_norm"]["max"] / r["glom_gain_norm"]["min"]),
        ("glomerulus -> all PNs gain, after (a): CV", lambda r: r["glom_gain_norm"]["cv"]),
        ("KC: PN share of input (raw)", lambda r: r["kc_pn_share"]),
        ("KC: PN synapses in, CV over KCs", lambda r: r["kc_pn_in"]["cv"]),
        ("KC: APL synapses in, CV over KCs", lambda r: r["kc_apl_in"]["cv"]),
        ("ORN->KC pairs (direct shortcut)", lambda r: r["kc_orn_in_pairs"]),
    ]  # fmt: skip
    for name, f in simple:
        out.append(f"| {name} | " + " | ".join(f"{med(v, f):.3g}" for v in VARIANTS) + " |")
    out += ["", "Block totals: raw synapses, and after (a) the mean share of a post neuron's input "
            "that comes from the block.", "",
            "| block | raw real | raw shuffled | raw random | share real | share shuffled | share random |",
            "|---|---|---|---|---|---|---|"]  # fmt: skip
    blocks = list(by["connectome"][0]["blocks"])
    for b in blocks:
        cells = [f"{med(v, lambda r: r['blocks'].get(b, {}).get(k, 0)):.3g}"
                 for k in ("raw", "share") for v in VARIANTS]  # fmt: skip
        out.append(f"| {b} | " + " | ".join(cells) + " |")
    return out


def similarity(rows: list[dict]) -> list[str]:
    by = defaultdict(list)
    for r in rows:
        by[(r["config"], r["variant"])].append(r)
    out = ["", "## How alike do 20 unrelated devices look? (mean pairwise cosine, mean over seeds)", "",
           "glomeruli: the input drive itself. PN: PN rates. KC: the KC signal the config's readout "
           "uses. PN active: share of PNs with rate > 0.001.", "",
           "| config | wiring | glomeruli | PN | KC | PN active | n seeds |", "|---|---|---|---|---|---|---|"]  # fmt: skip
    for c in dict.fromkeys(r["config"] for r in rows):
        for v in VARIANTS:
            rs = by[(c, v)]
            cells = [f"{np.mean([r[k] for r in rs]):.2f}" for k in ("glom_cos", "pn_cos", "kc_cos", "pn_active")]
            out.append(f"| {c} | {NAMES[v]} | " + " | ".join(cells) + f" | {len(rs)} |")
    return out


def effective_gain(frows: list[dict], by: dict, seeds: list[int], configs: list[str]) -> list[str]:
    """Calibrated gain of the post role x mean block input of a post neuron (the role's neurons
    that have any input). With per-neuron scaling the block input is the mean input share."""
    f = {(r["seed"], r["variant"]): r for r in frows}
    blocks = ("ORN->PN", "LN->PN", "PN->PN", "ORN->LN", "PN->LN", "LN->LN", "PN->KC", "APL->KC",
              "KC->APL", "KC->MBON")  # fmt: skip
    out = ["", "## Effective gain per role block (median over seeds)", "",
           "Calibrated gain of the post role x mean block input per post neuron (raw synapses for "
           "`none` and `bcd`; input share for `a` and `abcd`). The divisive normalisation of KC "
           "input is not included.", "",
           "| config | wiring | " + " | ".join(blocks) + " |", "|---|---|" + "---|" * len(blocks)]  # fmt: skip
    for c in ("none", "a", "bcd", "abcd"):
        if c not in configs:
            continue
        for v in VARIANTS:
            cells = []
            for b in blocks:
                post = b.split("->")[1]
                vals = []
                for s in seeds:
                    fr = f.get((s, v))
                    if fr is None or b not in fr["blocks"]:
                        continue
                    rs = fr["row_sum"][post]
                    x = fr["blocks"][b]["share"] if c in ("a", "abcd") else fr["blocks"][b]["raw"] / (rs["n"] - rs["zero"])
                    vals.append(by[(c, v)][s]["cal"]["gain"][post] * x)
                cells.append(f"{np.median(vals):.3g}" if vals else "-")
            out.append(f"| {c} | {NAMES[v]} | " + " | ".join(cells) + " |")
    return out


if __name__ == "__main__":
    main()
