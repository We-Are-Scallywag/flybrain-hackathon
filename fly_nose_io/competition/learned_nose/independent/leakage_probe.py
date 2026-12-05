"""Leakage / inductive-bias probes for learned_nose/confirm. CPU only, no training, no FlyNose simulation.

Regenerates the deterministic CONFIRM test episodes (generator only) to check archived input hashes, then measures
(a) whether query and reference views share any ORN, (b) how much the connectome's ORN->PN wiring encodes the
generator's glomerulus grouping vs. the controls, (c) near-duplicate / stereoisomer chemistry across train and test.
PYTHONPATH=.:flybrain/demos/fly-nose/src:flybrain/packages/flybrain-data/src
"""
import json
from pathlib import Path
import numpy as np
from fly_nose.model import load_variant
from fly_nose_io.competition.learned_nose import run as R
from fly_nose_io.competition.olfactory_reliability import experiment as E

HERE = Path(__file__).resolve().parent
C = HERE.parent / "confirm"
out = {}
dch, dids, drates = E.source(E.DEV)
tr_idx, _ = R.split(dids)
pack = load_variant("connectome", 63070)
groups, norn = E.input_index(pack, dch)
ch, ids, rates = E.source(E.CONFIRM)
eps = R.episodes(range(639500, 639600), rates, groups, norn)
arch = [l.split()[0] for l in (C / "test_inputs.sha256").read_text().splitlines()]
out["test_input_hashes_regenerated_match"] = [e[5] for e in eps] == arch
out["n_glomerular_channels"] = len(groups)
out["orn_per_channel"] = sorted(len(g) for g in groups)
out["orns_total"], out["orns_in_channels"] = int(norn), int(sum(len(g) for g in groups))

# (a) view supports
K = E.K
shared = max(int(((e[1][:K] > 0)[:, None, :] & (e[1][K:] > 0)[None]).any(-1).sum()) for e in eps)
out["max_ref_query_pairs_sharing_any_active_orn"] = shared  # 0 => raw-ORN cosine is exactly 0 for every pair

# (b) how much of each architecture's ORN->PN drive respects the generator's glomerulus map
def glom_purity(variant, seed):
    p = load_variant(variant, seed)
    role = np.asarray(p.metadata["role"]); glom = np.asarray(p.metadata["glomerulus"])
    pn, orn = np.flatnonzero(role == "PN"), np.flatnonzero(role == "ORN")
    W = np.asarray(p.counts)[np.ix_(pn, orn)].astype(float)  # counts[post, pre]? check both orientations
    if W.sum() == 0:
        W = np.asarray(p.counts)[np.ix_(orn, pn)].T.astype(float)
    same = glom[pn][:, None] == glom[orn][None, :]
    return dict(orn_to_pn_synapses=float(W.sum()), frac_same_glomerulus=float((W * same).sum() / W.sum()))
out["orn_to_pn_glomerular_purity"] = {f"{v}/{s}": glom_purity(v, s) for v in ("connectome", "rewired", "random") for s in (63070, 63071)}
out["generator_groups_from_connectome_metadata"] = True  # E.input_index reads pack.metadata['glomerulus'] (same pack family as FlyNose)

# (c) chemistry: duplicates and stereo/skeleton neighbours
def unit(x): return x / np.linalg.norm(x, axis=1, keepdims=True)
T, Tr = unit(rates), unit(drates[tr_idx])
tr_ids = [dids[i] for i in tr_idx]
cs = T @ Tr.T
within = T @ T.T - 2 * np.eye(len(T))
out["max_cos_test_vs_train"] = float(cs.max())
out["test_chems_with_train_cos_ge_0.99"] = int((cs.max(1) >= 0.99).sum())
out["max_cos_within_reserved"] = float(within.max())
out["identical_rows_within_reserved"] = int(sum(np.array_equal(rates[i], rates[j]) for i in range(55) for j in range(i + 1, 55)))
sk = {}
for i, k in enumerate(ids):
    for j, t in enumerate(tr_ids):
        if k.split("-")[0] == t.split("-")[0]:
            sk[k] = dict(train_twin=t, cosine=float(cs[i, j]))
out["test_train_same_inchikey_skeleton"] = sk
pc = json.loads((HERE / "per_chemical.json").read_text())
out["skeleton_twin_test_chem_scores"] = {k: pc[k] for k in sk}
print(json.dumps(out, indent=1))
(HERE / "leakage_probe.json").write_text(json.dumps(out, indent=1) + "\n")
