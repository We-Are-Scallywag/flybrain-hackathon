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

# ---- flag-gated variants (hill-climb g2 replication, DEV only). Default: all off. ---------
# FlyNose(pack, seed, g2={...}); with g2=None the model is the original one, bit for bit.
#   frac_in     False | True/"neuron": W[i, :] /= sum|W[i, :]| (outside agent g2's change a)
#               fairness variants of the same idea:
#               "role": one divisor per post-synaptic role (that role's mean row sum)
#               "orig": every row divided by the REAL connectome's row sum of that neuron
#               "nts":  normalise the real matrix per neuron, then shuffle (weights travel
#                       with the edges through the same control wiring)
#   split_norm  divisive normalisation scales PN->KC only, cap NORM_MAX_SPLIT (change b)
#   calib_order PN and LN calibrated jointly 3x; MBON gain and pn_ref refreshed before the
#               final KC threshold (change c)
#   readout     KC signal max(pre - theta, 0) instead of r > 0, in the threshold search, the
#               stored pattern and the cosine (change d)
#   ln_orn      ORNs get drive + network input (LN->ORN presynaptic inhibition acts) instead
#               of being clamped to the drive
# The LN sign fix is in load_variant(ln_sign=...), so the controls are built from the fixed pack.
G2_KEYS = ("frac_in", "split_norm", "calib_order", "readout", "ln_orn")
FRAC_MODES = ("neuron", "role", "orig", "nts")
NORM_MAX_SPLIT = 1e4
ORN_FEEDBACK = 0.2  # mean |network input| to a driven ORN, as a fraction of its mean drive
# LNs whose FlyWire `known_nt` (immunostaining) is inhibitory while `top_nt` (predicted, what the
# pack's sign uses) is not: il3LN6 (known gaba, predicted ACh), v2LN36 (known glutamate,
# predicted serotonin). Right hemisphere, annotation file of the v783 release.
LN_KNOWN_INHIBITORY = (720575940623636701, 720575940619061662)
LN_SIGN_RULES = ("known", "amine", "all")


def ln_sign_fix(pack: CircuitPack, rule: str) -> np.ndarray:
    """Neuron signs with antennal-lobe local neurons made inhibitory by ``rule``:
    "known": only the LNs in LN_KNOWN_INHIBITORY; "amine": those plus every LN whose predicted
    transmitter is serotonin or dopamine; "all": every LN."""
    if rule not in LN_SIGN_RULES:
        raise ValueError(f"unknown ln_sign rule {rule!r}")
    role = np.array(pack.metadata["role"])
    ln = role == "LN"
    flip = ln & np.isin(pack.root_id, LN_KNOWN_INHIBITORY)
    if rule == "amine":
        flip |= ln & np.isin(pack.nt, ("serotonin", "dopamine"))
    elif rule == "all":
        flip = ln
    sign = pack.sign.copy()
    sign[flip] = -1
    return sign


def load_variant(
    variant: str = "connectome", seed: int = 0, ln_sign: str | None = None
) -> CircuitPack:
    """Real pack, or a control. Controls rewire within role blocks (ORN->PN, PN->KC, ...), so
    glomerular and Kenyon-cell-subtype identity is scrambled too, not only individual neurons.
    ``ln_sign`` (default off) applies ln_sign_fix before the control is built."""
    pack = CircuitPack.from_npz(pack_file())
    if ln_sign:
        pack = dataclasses.replace(pack, sign=ln_sign_fix(pack, ln_sign))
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


def frac_in_weights(pack: CircuitPack, seed: int, mode: str) -> np.ndarray:
    """Weight matrix with fractional-input scaling. "neuron" is g2's change, verbatim."""
    W = pack.W.copy()
    if mode == "neuron":
        in_tot = np.abs(W).sum(axis=1, keepdims=True)
        return np.divide(W, in_tot, out=np.zeros_like(W), where=in_tot > 0)
    role = np.array(pack.metadata["role"])
    if mode == "role":
        in_tot = np.abs(W).sum(axis=1)
        for r in ROLES:
            m = role == r
            mean = float(in_tot[m].mean())
            if mean > 0:
                W[m] /= np.float32(mean)
        return W
    real = dataclasses.replace(CircuitPack.from_npz(pack_file()), sign=pack.sign)
    real_tot = np.abs(real.W).sum(axis=1, keepdims=True)
    if mode == "orig":
        # rows with no input in the real connectome (only the random control gives them any)
        # fall back to their own row sum
        own = np.abs(W).sum(axis=1, keepdims=True)
        in_tot = np.where(real_tot > 0, real_tot, own)
        return np.divide(W, in_tot, out=np.zeros_like(W), where=in_tot > 0)
    if mode != "nts":
        raise ValueError(f"unknown frac_in mode {mode!r}")
    w_real = np.divide(real.W, real_tot, out=np.zeros_like(real.W), where=real_tot > 0)
    if pack.variant == "connectome":
        return w_real
    # Same control wiring as load_variant (same rng stream: the controls only look at which
    # counts are non-zero), run on edge ids so each edge's normalised weight can follow it.
    post, pre = np.nonzero(real.counts)
    ids = np.zeros_like(real.counts)
    ids[post, pre] = np.arange(1, len(post) + 1)
    tracked = make_control(
        dataclasses.replace(real, counts=ids, cell_type=role), pack.variant, seed=seed
    )
    here = tracked.counts > 0
    if not np.array_equal(here, pack.counts > 0):
        raise RuntimeError("tracked control wiring differs from the pack's")
    W = np.zeros_like(w_real)
    src = tracked.counts[here] - 1
    W[here] = np.abs(w_real[post[src], pre[src]])
    return W * pack.sign[None, :].astype(np.float32)


@dataclass
class Smell:
    kc_active: np.ndarray  # (n_kc,) bool
    intensity: float  # total PN activity
    approach: float  # 0..1, similarity to the learned target (0 before learn())


class FlyNose:
    def __init__(
        self,
        pack: CircuitPack,
        seed: int = 0,
        lane3: dict | None = None,
        g2: dict | None = None,
    ):
        """lane3 (hill-climb lane 3; None = original model). Keys:
        split_apl: bool, PN divisive normalisation scales only PN->KC input, not APL->KC.
        encoding: "glom" (default) | "orn_norm" | "orn_noise"; rssi_sd_db, p_detect, noise_seed.
        g2 (hill-climb g2 replication; None = original model): see G2_KEYS above. g2's split_norm
        takes precedence over lane3's split_apl when both are set."""
        self.pack = pack
        self.seed = seed
        self.lane3 = dict(lane3 or {})
        self._noise_rng = np.random.default_rng(self.lane3.get("noise_seed", 0))
        unknown = set(g2 or {}) - set(G2_KEYS)
        if unknown:
            raise ValueError(f"unknown g2 flags {sorted(unknown)}")
        self.g2 = {k: (g2 or {}).get(k, False) for k in G2_KEYS}
        if self.g2["frac_in"] is True:
            self.g2["frac_in"] = "neuron"
        role = np.array(pack.metadata["role"])
        glom = np.array(pack.metadata["glomerulus"])
        self.idx = {r: np.flatnonzero(role == r) for r in ROLES}
        self.glomeruli = sorted({g for g in glom[self.idx["ORN"]] if g})
        g_of = {g: i for i, g in enumerate(self.glomeruli)}
        self.orn_glom = np.array([g_of.get(g, -1) for g in glom[self.idx["ORN"]]])
        # dense copy: used only for the weight slices below and the equality test
        if self.g2["frac_in"]:
            self.W = frac_in_weights(pack, seed, self.g2["frac_in"])
        else:
            self.W = pack.W
        n = pack.n_neurons
        self.Wsp = sp.csr_matrix(self.W)  # 46k edges: the stepping loop uses this
        self.W_kc_pn = sp.csr_matrix(self.W[np.ix_(self.idx["KC"], self.idx["PN"])])
        self.W_pn_kc = self.W_other_kc = None
        if self.g2["split_norm"]:
            kc, pn = self.idx["KC"], self.idx["PN"]
            W_pn_kc = np.zeros((len(kc), n), dtype=np.float32)
            W_pn_kc[:, pn] = self.W[np.ix_(kc, pn)]
            self.W_pn_kc = W_pn_kc
            self.W_pn_kc_sp = sp.csr_matrix(W_pn_kc)
            W_other_kc = self.W[kc].copy()
            W_other_kc[:, pn] = 0.0
            self.W_other_kc = W_other_kc
            self.W_other_kc_sp = sp.csr_matrix(W_other_kc)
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
        self.W_pn_kc = self.W_other_kc = None

    # ---- dynamics -----------------------------------------------------------------------
    def _run(self, drive: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        """drive (n_orn, B) -> (rates, pre-activation), each (n, B), after STEPS steps."""
        n, b = self.pack.n_neurons, drive.shape[1]
        ext = np.zeros((n, b), dtype=np.float32)
        ext[self.idx["ORN"]] = drive
        r = ext.copy()
        pre = ext.copy()
        kc, pn = self.idx["KC"], self.idx["PN"]
        split, ln_orn = self.g2["split_norm"], self.g2["ln_orn"]
        for _ in range(STEPS):
            inp = self.Wsp @ r if self.use_sparse else self.W @ r
            if self.pn_ref > 0 and split:  # normalise PN->KC input only (do not scale APL->KC)
                total = r[pn].sum(0)
                scale = np.where(
                    total > 1e-6,
                    np.minimum(self.pn_ref / np.maximum(total, 1e-6), NORM_MAX_SPLIT),
                    0.0,
                )
                if self.use_sparse:
                    inp[kc] = (self.W_pn_kc_sp @ r) * scale + (self.W_other_kc_sp @ r)
                else:
                    inp[kc] = (self.W_pn_kc @ r) * scale + (self.W_other_kc @ r)
            elif self.pn_ref > 0:  # divisive normalisation of KC input by total PN activity
                total = r[self.idx["PN"]].sum(0)
                scale = np.minimum(self.pn_ref / np.maximum(total, 1e-6), NORM_MAX)
                if self.lane3.get("split_apl"):  # lane 3 fix (a): scale only the PN->KC part
                    inp[self.idx["KC"]] += (scale - 1.0) * (self.W_kc_pn @ r[self.idx["PN"]])
                else:
                    inp[self.idx["KC"]] *= scale
            pre = self.gain[:, None] * inp
            if ln_orn:  # drive plus network input; the rate clip below keeps ORN rates >= 0
                pre[self.idx["ORN"]] += drive
            else:
                pre[self.idx["ORN"]] = drive
            r = (1 - LEAK) * r + LEAK * np.clip(pre - self.theta[:, None], 0.0, RATE_MAX)
        return r, pre

    def _kc_signal(self, pre: np.ndarray) -> np.ndarray:
        """Above-threshold KC drive at the last step (g2 readout)."""
        kc = self.idx["KC"]
        return np.maximum(pre[kc] - self.theta[kc, None], 0.0).astype(np.float32)

    def _kc_active(self, r: np.ndarray, pre: np.ndarray) -> np.ndarray:
        if self.g2["readout"]:
            return self._kc_signal(pre) > 0
        return r[self.idx["KC"]] > 0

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

        reorder = self.g2["calib_order"]
        if reorder:
            for _ in range(3):  # jointly calibrate PN and LN so PN gain sees LN feedback
                set_gain("PN", 1.0)
                set_gain("LN", 1.0)
        else:
            for role in ("PN", "LN"):
                set_gain(role, 1.0)
                set_gain(role, 1.0)  # again: the first pass saw the recurrent loops saturated
        if self.g2["ln_orn"]:
            self._set_orn_gain(drive)
            set_gain("PN", 1.0)  # the ORN output changed
            set_gain("LN", 1.0)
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
        if not reorder:
            self._set_theta(drive)
        set_gain("MBON", 1.0)
        r, pre = self._run(drive)
        if reorder:  # pn_ref and threshold refreshed with APL and MBON feedback on
            self.pn_ref = float(r[self.idx["PN"]].sum(0).mean())
            self._set_theta(drive)
            r, pre = self._run(drive)
        self.calibration.update(
            kc_active_fraction=float(self._kc_active(r, pre).mean()),
            kc_frac_r=float((r[kc] > 0).mean()),
            kc_frac_pre=float((pre[kc] > self.theta[kc, None]).mean()),
            pn_ref=self.pn_ref,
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
            r, pre = self._run(drive)
            return float(self._kc_active(r, pre).mean())

        lo, hi = 0.0, 1.0
        while active(hi) > KC_ACTIVE_TARGET and hi < 1e6:
            hi *= 2
        if active(lo) <= KC_ACTIVE_TARGET:
            return  # APL feedback already holds the fraction below target at threshold 0
        for _ in range(16):
            mid = 0.5 * (lo + hi)
            lo, hi = (mid, hi) if active(mid) > KC_ACTIVE_TARGET else (lo, mid)
        self.theta[kc] = hi

    def _set_orn_gain(self, drive: np.ndarray) -> None:
        """One gain for network input onto ORNs: its mean size on a driven ORN is ORN_FEEDBACK
        of the mean drive (same idea as APL_FEEDBACK; fixed in advance, not tuned)."""
        orn = self.idx["ORN"]
        self.gain[orn] = 1.0
        driven = drive > 0
        target = ORN_FEEDBACK * float(drive[driven].mean())
        for _ in range(3):
            _, pre = self._run(drive)
            fb = pre[orn] - drive
            m = float(np.abs(fb[driven]).mean())
            if m > 0:
                self.gain[orn] *= target / m
        _, pre = self._run(drive)
        fb = pre[orn] - drive
        self.calibration.update(
            orn_gain=float(self.gain[orn[0]]),
            orn_fb_signed=float(fb[driven].mean() / drive[driven].mean()),
        )

    # ---- use ----------------------------------------------------------------------------
    def _sniff_batch(self, batch: list[list[Advert]]) -> tuple[np.ndarray, np.ndarray]:
        r, pre = self._run(self._drive(batch))
        if self.g2["readout"]:
            return self._kc_signal(pre), r[self.idx["PN"]].sum(0)
        return r[self.idx["KC"]] > 0, r[self.idx["PN"]].sum(0)

    def _approach(self, kc_active: np.ndarray) -> np.ndarray:
        """Weighted cosine between the active KCs and the learned pattern, weights = how much
        each KC drives the MBONs in the connectome (|KC->MBON| summed over MBONs). 1.0 for the
        learned odor itself; high activity alone does not raise it."""
        if self.pattern is None:
            return np.zeros(kc_active.shape[1])
        w = self.kc_weight[:, None]
        if self.g2["readout"]:  # same cosine on the continuous KC signal
            p = self.pattern[:, None]
            overlap = (w * kc_active * p).sum(0)
            norm = np.sqrt((w * kc_active * kc_active).sum(0) * (w * p * p).sum(0))
            return np.divide(overlap, norm, out=np.zeros_like(overlap), where=norm > 0)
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
        if self.g2["readout"]:
            kc = kc > 0
        return [Smell(kc[:, i], float(intensity[i]), float(app[i])) for i in range(len(batch))]
