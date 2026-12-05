"""Rate model of the olfactory circuit: ORN -> antennal lobe -> Kenyon cells -> MBON.

The same code runs the real wiring and the controls. Free parameters (one gain per post-synaptic
role, one KC threshold) are set by one calibration routine on random odors, so a control is
never tuned differently from the connectome.
"""

from __future__ import annotations

import dataclasses
from dataclasses import dataclass

import numpy as np
import scipy.sparse as sp
from flybrain_data.controls import make_control
from flybrain_data.pack import CircuitPack

from .build import ROLES, pack_file
from .encoder import Advert, orn_drive, orn_drive_lane3

STEPS = 16  # ORN -> PN -> KC -> MBON takes 3 steps; the rest lets LN/APL feedback settle
LEAK = 0.5  # rate update r <- (1-LEAK) r + LEAK f(pre); damps the delayed APL/LN feedback
KC_ACTIVE_TARGET = 0.10  # fraction of KCs active on a typical odor, set through the threshold
APL_FEEDBACK = 0.2  # mean APL inhibition of a KC, as a fraction of the KC threshold
N_CAL_ODORS = 40
RATE_MAX = 5.0  # saturation, keeps the recurrent antennal-lobe loops from running away
NORM_MAX = 20.0
MBON_FLOOR = 0.1  # KCs without MBON output keep this fraction of the mean KC->MBON weight


def load_variant(variant: str = "connectome", seed: int = 0) -> CircuitPack:
    """Real pack, or a control. Controls rewire within role blocks (ORN->PN, PN->KC, ...), so
    glomerular and Kenyon-cell-subtype identity is scrambled too, not only individual neurons."""
    pack = CircuitPack.from_npz(pack_file())
    if variant == "connectome":
        return pack
    role = np.array(pack.metadata["role"])
    coarse = dataclasses.replace(pack, cell_type=role)
    if variant == "glom_shuffle":
        out = _glom_shuffle(pack, make_control(coarse, "rewired", seed=seed), seed)
    else:
        out = make_control(coarse, variant, seed=seed)
    return dataclasses.replace(out, cell_type=pack.cell_type)


def _glom_shuffle(real: CircuitPack, rewired: CircuitPack, seed: int) -> CircuitPack:
    """The role shuffle ("rewired", same seed) everywhere except ORN->PN. That block is the real
    one after degree-preserving double-edge swaps restricted to edges with the same (ORN
    glomerulus, PN glomerulus) labels; an empty label is its own group. So every PN keeps its
    in-degree from every glomerulus: which glomerulus feeds which PN is real, which ORN of that
    glomerulus does it is scrambled. Counts travel with the presynaptic end, as in rewire()."""
    role = np.array(real.metadata["role"])
    glom = np.array(real.metadata["glomerulus"])
    orn, pn = np.flatnonzero(role == "ORN"), np.flatnonzero(role == "PN")
    block = real.counts[np.ix_(pn, orn)]
    r, c = np.nonzero(block)
    pre, post = orn[c], pn[r]
    groups: dict[tuple[str, str], list[int]] = {}
    for i, (a, b) in enumerate(zip(pre, post, strict=True)):
        groups.setdefault((glom[a], glom[b]), []).append(i)
    rng = np.random.default_rng([seed, 1])  # own stream: the role shuffle's draws are untouched
    new_post = post.copy()
    present = set(zip(post.tolist(), pre.tolist(), strict=True))
    accepted = 0
    for edges in groups.values():
        e = np.asarray(edges)
        if len(e) < 2:
            continue
        for i, j in rng.choice(e, (20 * len(e), 2)):
            a, b, c2, d = pre[i], new_post[i], pre[j], new_post[j]
            if a == c2 or b == d or (d, a) in present or (b, c2) in present:
                continue
            present -= {(b, a), (d, c2)}
            present |= {(d, a), (b, c2)}
            new_post[i], new_post[j] = d, b
            accepted += 1
    assert len(present) == len(pre)
    assert np.array_equal(np.bincount(post), np.bincount(new_post))  # PN in-degree
    assert np.array_equal(glom[new_post], glom[post])  # each edge still lands in its glomerulus
    counts = rewired.counts.copy()
    counts[np.ix_(pn, orn)] = 0
    counts[new_post, pre] = real.counts[post, pre]
    assert counts[np.ix_(pn, orn)].sum() == block.sum()
    return rewired.replace_counts(
        counts,
        variant="glom_shuffle",
        control="rewired (role shuffle) except ORN->PN: real block, glomerulus-preserving swaps",
        glom_swaps_accepted=accepted,
        glom_edges_moved=int((new_post != post).sum()),
        glom_edges=len(pre),
    )


@dataclass
class Smell:
    kc_active: np.ndarray  # (n_kc,) bool
    intensity: float  # total PN activity
    approach: float  # 0..1, similarity to the learned target (0 before learn())


class FlyNose:
    def __init__(self, pack: CircuitPack, seed: int = 0, lane3: dict | None = None):
        """lane3 (hill-climb lane 3; None = original model). Keys:
        split_apl: bool, PN divisive normalisation scales only PN->KC input, not APL->KC.
        encoding: "glom" (default) | "orn_norm" | "orn_noise"; rssi_sd_db, p_detect, noise_seed."""
        self.pack = pack
        self.seed = seed
        self.lane3 = dict(lane3 or {})
        self._noise_rng = np.random.default_rng(self.lane3.get("noise_seed", 0))
        role = np.array(pack.metadata["role"])
        glom = np.array(pack.metadata["glomerulus"])
        self.idx = {r: np.flatnonzero(role == r) for r in ROLES}
        self.glomeruli = sorted({g for g in glom[self.idx["ORN"]] if g})
        g_of = {g: i for i, g in enumerate(self.glomeruli)}
        self.orn_glom = np.array([g_of.get(g, -1) for g in glom[self.idx["ORN"]]])
        self.W = pack.W  # dense copy: used only for the weight slices below and the equality test
        n = pack.n_neurons
        self.Wsp = sp.csr_matrix(self.W)  # 46k edges: the stepping loop uses this
        self.W_kc_pn = sp.csr_matrix(self.W[np.ix_(self.idx["KC"], self.idx["PN"])])
        self.use_sparse = True
        self.role_of = np.zeros(n, dtype=np.int8)
        for i, r in enumerate(ROLES):
            self.role_of[self.idx[r]] = i
        self.gain = np.zeros(n, dtype=np.float32)  # per post neuron; ORNs are clamped
        self.theta = np.zeros(n, dtype=np.float32)  # only KCs
        self.pn_ref = 0.0  # total PN activity on a typical odor; 0 = normalisation off
        self.pattern: np.ndarray | None = None
        wk = np.abs(self.W[np.ix_(self.idx["MBON"], self.idx["KC"])]).sum(0)
        floor = MBON_FLOOR * (wk.mean() or 1.0)
        self.kc_weight = np.maximum(wk, floor)
        self.calibration: dict = {}
        self._calibrate()
        self.W = None  # free the dense matrix (75 MB); the dense path is only for tests

    # ---- dynamics -----------------------------------------------------------------------
    def _run(self, drive: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        """drive (n_orn, B) -> (rates, pre-activation), each (n, B), after STEPS steps."""
        n, b = self.pack.n_neurons, drive.shape[1]
        ext = np.zeros((n, b), dtype=np.float32)
        ext[self.idx["ORN"]] = drive
        r = ext.copy()
        pre = ext.copy()
        for _ in range(STEPS):
            inp = self.Wsp @ r if self.use_sparse else self.W @ r
            if self.pn_ref > 0:  # divisive normalisation of Kenyon-cell input by total PN activity
                total = r[self.idx["PN"]].sum(0)
                scale = np.minimum(self.pn_ref / np.maximum(total, 1e-6), NORM_MAX)
                if self.lane3.get("split_apl"):  # lane 3 fix (a): scale only the PN->KC part
                    inp[self.idx["KC"]] += (scale - 1.0) * (self.W_kc_pn @ r[self.idx["PN"]])
                else:
                    inp[self.idx["KC"]] *= scale
            pre = self.gain[:, None] * inp
            pre[self.idx["ORN"]] = drive
            r = (1 - LEAK) * r + LEAK * np.clip(pre - self.theta[:, None], 0.0, RATE_MAX)
        return r, pre

    def _drive(self, adverts_batch: list[list[Advert]]) -> np.ndarray:
        enc = self.lane3.get("encoding", "glom")
        if enc == "glom":
            cols = [orn_drive(a, self.orn_glom, len(self.glomeruli)) for a in adverts_batch]
        else:
            kw = {k: self.lane3[k] for k in ("rssi_sd_db", "p_detect") if k in self.lane3}
            cols = [
                orn_drive_lane3(a, self.orn_glom, len(self.glomeruli), enc, self._noise_rng, **kw)
                for a in adverts_batch
            ]
        return np.stack(cols, axis=1).astype(np.float32)

    # ---- calibration (identical for every variant) --------------------------------------
    def _calibrate(self) -> None:
        rng = np.random.default_rng(10_000 + self.seed)
        odors = [
            [
                Advert(
                    tuple(f"cal:{rng.integers(1 << 30)}" for _ in range(3)),
                    float(rng.uniform(-80, -50)),
                )
            ]
            for _ in range(N_CAL_ODORS)
        ]
        drive = self._drive(odors)
        kc, apl = self.idx["KC"], self.idx["APL"]

        def mean_positive(role: str, pre: np.ndarray) -> float:
            x = pre[self.idx[role]]
            x = x[x > 0]
            return float(x.mean()) if x.size else 0.0

        def set_gain(role: str, target: float) -> None:
            self.gain[self.idx[role]] = 1.0
            _, pre = self._run(drive)
            m = mean_positive(role, pre)
            self.gain[self.idx[role]] = target / m if m > 0 else 0.0

        for role in ("PN", "LN"):
            set_gain(role, 1.0)
            set_gain(role, 1.0)  # again: the first pass saw the recurrent loops saturated
        r, _ = self._run(drive)
        self.pn_ref = float(r[self.idx["PN"]].sum(0).mean())
        set_gain("KC", 1.0)
        self._set_theta(drive)
        # APL: scaled so its mean inhibition of a KC is APL_FEEDBACK of the feedback-free
        # threshold; the threshold is then set again with the feedback on.
        theta0 = float(self.theta[kc[0]])
        w_ak = np.abs(self.W[np.ix_(kc, apl)][:, 0])
        set_gain("APL", 1.0)
        for _ in range(3):
            r, _ = self._run(drive)
            mean_inh = float((self.gain[kc][:, None] * w_ak[:, None] * r[apl]).mean())
            if mean_inh > 0:
                self.gain[apl] *= APL_FEEDBACK * theta0 / mean_inh
        self._set_theta(drive)
        set_gain("MBON", 1.0)
        r, _ = self._run(drive)
        self.calibration.update(
            kc_active_fraction=float((r[kc] > 0).mean()),
            gain={
                k: float(self.gain[self.idx[k]].mean()) for k in ("PN", "LN", "KC", "APL", "MBON")
            },
            theta_kc=float(self.theta[kc[0]]),
        )

    def _set_theta(self, drive: np.ndarray) -> None:
        """KC threshold by bisection: the value at which, averaged over odors, KC_ACTIVE_TARGET of
        KCs fire. Bisection because APL feedback makes the active fraction depend on it."""
        kc = self.idx["KC"]

        def active(theta: float) -> float:
            self.theta[kc] = theta
            r, _ = self._run(drive)
            return float((r[kc] > 0).mean())

        lo, hi = 0.0, 1.0
        while active(hi) > KC_ACTIVE_TARGET and hi < 1e6:
            hi *= 2
        if active(lo) <= KC_ACTIVE_TARGET:
            return  # APL feedback already holds the fraction below target at threshold 0
        for _ in range(16):
            mid = 0.5 * (lo + hi)
            lo, hi = (mid, hi) if active(mid) > KC_ACTIVE_TARGET else (lo, mid)
        self.theta[kc] = hi

    # ---- use ----------------------------------------------------------------------------
    def _sniff_batch(self, batch: list[list[Advert]]) -> tuple[np.ndarray, np.ndarray]:
        r, _ = self._run(self._drive(batch))
        return r[self.idx["KC"]] > 0, r[self.idx["PN"]].sum(0)

    def _approach(self, kc_active: np.ndarray) -> np.ndarray:
        """Weighted cosine between the active KCs and the learned pattern, weights = how much
        each KC drives the MBONs in the connectome (|KC->MBON| summed over MBONs). 1.0 for the
        learned odor itself; high activity alone does not raise it."""
        if self.pattern is None:
            return np.zeros(kc_active.shape[1])
        w = self.kc_weight[:, None]
        overlap = (w * (kc_active & self.pattern[:, None])).sum(0)
        norm = np.sqrt((w * kc_active).sum(0) * (self.kc_weight * self.pattern).sum())
        return np.divide(overlap, norm, out=np.zeros_like(overlap), where=norm > 0)

    def learn(self, target_adverts: list[Advert]) -> None:
        """One shot: store which KCs the target makes fire."""
        kc, _ = self._sniff_batch([list(target_adverts)])
        self.pattern = kc[:, 0].copy()

    def sniff(self, adverts: list[Advert]) -> Smell:
        return self.sniff_many([list(adverts)])[0]

    def sniff_many(self, batch: list[list[Advert]]) -> list[Smell]:
        kc, intensity = self._sniff_batch(batch)
        app = self._approach(kc)
        return [Smell(kc[:, i], float(intensity[i]), float(app[i])) for i in range(len(batch))]
