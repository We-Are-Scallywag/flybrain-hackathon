"""Hybrid wiring: shuffle ONE role block, keep the rest real (hill-climb lane 2, DEV only).

A hybrid takes the real pack and the full ``rewired`` control built by ``load_variant("rewired",
seed)`` (same make_control call, same seed), and copies the rewired counts into the real matrix
for the chosen (pre role -> post role) blocks only. So each shuffled block is exactly the block
the full rewired control would have, and every other block is the connectome's.

Nothing here changes ``load_variant`` or the connectome/rewired/random variants.
"""

from __future__ import annotations

import functools

import numpy as np
from flybrain_data.pack import CircuitPack

from .build import ROLES
from .model import load_variant

# variant name -> list of (pre role, post role) blocks taken from the rewired control
_ALL = [(a, b) for a in ROLES for b in ROLES]
HYBRID_BLOCKS: dict[str, list[tuple[str, str]]] = {
    "shuf_orn_pn": [("ORN", "PN")],
    "shuf_pn_kc": [("PN", "KC")],
    "shuf_ln": [(a, b) for a, b in _ALL if "LN" in (a, b)],  # every block with an LN end
    "shuf_kc_mbon": [("KC", "MBON")],
    "shuf_apl": [(a, b) for a, b in _ALL if "APL" in (a, b)],  # every block with the APL end
}
APL_OFF = "apl_off"  # real wiring, all APL synapses (in and out) removed
HYBRIDS = (*HYBRID_BLOCKS, APL_OFF)


@functools.lru_cache(maxsize=2)
def _rewired(seed: int) -> CircuitPack:
    return load_variant("rewired", seed)  # deterministic; cached only to save time


def load_hybrid(variant: str, seed: int = 0) -> CircuitPack:
    real = load_variant("connectome")
    role = np.array(real.metadata["role"])
    idx = {r: np.flatnonzero(role == r) for r in ROLES}
    counts = real.counts.copy()
    if variant == APL_OFF:
        counts[idx["APL"], :] = 0
        counts[:, idx["APL"]] = 0
        return real.replace_counts(counts, variant=variant, by_neuropil=None)
    if variant not in HYBRID_BLOCKS:
        raise ValueError(f"unknown hybrid {variant!r}; expected one of {HYBRIDS}")
    shuf = _rewired(seed)
    for pre, post in HYBRID_BLOCKS[variant]:
        sl = np.ix_(idx[post], idx[pre])  # counts are [post, pre]
        counts[sl] = shuf.counts[sl]
    return real.replace_counts(counts, variant=variant, by_neuropil=None, control_seed=seed)


def load_any(variant: str, seed: int = 0) -> CircuitPack:
    if variant == "rewired":
        return _rewired(seed)
    return load_hybrid(variant, seed) if variant in HYBRIDS else load_variant(variant, seed)
