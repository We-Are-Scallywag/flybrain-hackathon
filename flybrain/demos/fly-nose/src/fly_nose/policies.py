"""Search policies. All share one tick, one Observation dict in / Action dict out (Interface v1), the same obstacle
override and the SAME verified surge/cast controller (``controller.next``, unchanged). They
differ only in the scalar "how good is it here" signal they hand to the controller, so the
comparison isolates the signal. Every policy has the same 6-setting grid (hold x gain) tuned
on train fields with the same budget.

Signals (all are ~0..1.5 so the controller's fixed DELTA = 0.02 means the same thing):
* rssi_filtered: median RSSI of the TARGET session's packets (None = missing, not weak), mapped
  like encoder.concentration; averaged over the windows of a decision.
* rssi_naive: strongest raw RSSI of ANY device in the window, no target id.
* nose (connectome / rewired / random) and nose_nolearn: PRIMARY mode, Interface v1 only (same
  observation as the baselines, target identity given by the session id, as in Brett's circuit
  adapter). The target's median RSSI is smelled as a one-device odor and
      signal = approach * min(intensity / intensity_at_learning, 1.5)
  where ``approach`` is the model's MBON-weighted KC cosine with the one-shot learned pattern
  (learned from one window of the target at 1 m) and intensity is total PN activity. Approach
  alone is concentration-invariant by design (the target scores the same near or far), so it gives
  the controller no gradient; multiplying by intensity relative to the learning window restores
  "louder = closer". With identity given, this signal is a learned nonlinear transform of the
  filtered RSSI: any win over rssi_filtered can only come from steering-signal quality under
  noise and missing windows, not from picking the right device.
* nose_*_blind (secondary, identity-free): the nose is handed every device heard (the simulator's
  ``reports`` extension), smells each device on its own (a BLE advert is one discrete odor, not a
  blend; sniffing the blend made the match unreadable in testing: Spearman vs distance +0.24 for
  the connectome in the open room, vs -0.75 per device) and the best signal wins. Here the
  nose must also tell target from the same-manufacturer decoy: compare with rssi_naive.
  ``nose_nolearn`` stores the pattern of a random odor instead of the target. Caveat: its signal
  is then nearly flat, so the controller mostly stays in surge and hits walls (39-54 a trial);
  it is a no-signal control, not a fair test of what one-shot learning is worth.
* code="pop" (``fly-nose-trials --code pop``, second attempt): with identity given, the
  intensity signal above is a near-monotone copy of the RSSI, so it was not expected to steer
  differently from rssi_filtered (only 11/225 held-out runs share its exact path, though). Here the target's median RSSI is
  a population code instead: level tokens ``lvl:-100 .. lvl:-40`` every 4 dB, each at Gaussian
  strength (sigma 8 dB, fixed before any trial from the approach-vs-RSSI curve) around the
  reading, capped at the learned 1 m level. The signal is the KC match with the pattern learned
  at 1 m (``approach``) alone, no intensity term, so how the match falls off with distance is
  set by the wiring (rewired/random get the identical code). Blind variants are not run.
The signal is averaged over each decision's windows for every policy.
Missing data (no packets for that policy's signal) leaves the filter unchanged and counts toward
the controller's no-signal timeout (20 ticks); it is never read as a weak signal.
"""

from __future__ import annotations

import statistics
from collections import defaultdict
from collections.abc import Sequence

import numpy as np

from . import controller as ctl
from .encoder import RSSI_FLOOR_DBM, RSSI_SPAN_DB, Advert
from .interface import FORWARD, LEFT, RIGHT, STOP, action, device_tokens, uuid_token
from .model import FlyNose, load_variant

TICK_MS = 500
OBSTACLE_TURN_TICKS = 2
INTENSITY_CAP = 1.5

HOLDS = (4, 8)  # windows per forward decision (2 s, 4 s of walking = 30, 60 cm); picked from a wider scan of rssi_filtered on train
GAINS = (0.5, 1.0, 2.0)  # signal gain; the controller's fixed DELTA 0.02 is then 2, 1, 0.5 dB
GRID = tuple((h, g) for h in HOLDS for g in GAINS)  # 6 settings, the same for every policy
_ACTION = {ctl.SURGE: FORWARD, ctl.CAST_LEFT: LEFT, ctl.CAST_RIGHT: RIGHT, ctl.STOP: STOP}

_NOSES: dict[tuple[str, int], FlyNose] = {}


def get_nose(variant: str, seed: int) -> FlyNose:
    key = (variant, seed)
    if key not in _NOSES:
        _NOSES[key] = FlyNose(load_variant(variant, seed), seed)
    return _NOSES[key]


def per_device(adverts: Sequence[Advert]) -> list[Advert]:
    """One Advert per device (same tokens): median RSSI of its packets in the window."""
    by: dict[tuple[str, ...], list[float]] = defaultdict(list)
    for a in adverts:
        by[a.tokens].append(a.rssi_dbm)
    return [Advert(t, float(statistics.median(v))) for t, v in by.items()]


POP_BINS = np.arange(-100.0, -39.0, 4.0)
POP_SIGMA_DB = 8.0


def pop_odor(rssi_dbm: float) -> list[Advert]:
    """RSSI as a population code: one odor per level bin, strength = Gaussian of the distance
    in dB (written as the rssi that encoder.concentration maps to that strength)."""
    w = np.exp(-0.5 * ((POP_BINS - rssi_dbm) / POP_SIGMA_DB) ** 2)
    return [Advert((f"lvl:{b:.0f}",), RSSI_FLOOR_DBM + RSSI_SPAN_DB * float(x))
            for b, x in zip(POP_BINS, w) if x > 0.05]


def conc(rssi_dbm: float) -> float:
    return max(0.0, (rssi_dbm + 100.0) / 50.0)


class Policy:
    """Decision loop. One controller step = one *decision*: a forward decision walks ``hold``
    windows and its signal is the mean of the windows heard meanwhile; a cast decision is one
    in-place turn of 45 deg (one window). A single 0.5 s window moves the dog 7.5 cm, far less
    than the 5-10 dB noise, so comparing consecutive windows (what the controller does) would
    only compare noise; averaging over a decision is the smoothing every policy gets alike.
    Windows with no signal for the policy are dropped from the mean (missing, not weak); a
    decision with none counts toward the controller's no-signal timeout (20 decisions)."""

    name = "base"
    variant = ""
    grid: tuple[tuple[float, float], ...] = GRID

    def __init__(self, hold: float, gain: float, seed: int = 0):
        self.hold, self.gain, self.seed = int(hold), gain, seed
        self.reset(())

    def reset(self, learn_adverts: Sequence[Advert]) -> None:
        self.state, self.cast_ticks = ctl.SURGE, 0
        self.prev = 0.0
        self.sig = 0.0
        self.since = 0
        self.seq = 0
        self.avoid = 0
        self.avoid_dir = LEFT
        self.pending = 0  # windows left in the current decision
        self.acc: list[float] = []
        self.kind = FORWARD
        self.first = True

    # subclasses: raw signal from an observation, None = missing
    def measure(self, obs: dict) -> float | None:
        raise NotImplementedError

    def _decide(self) -> None:
        if self.acc:
            self.since = 0
            self.sig = self.gain * float(np.mean(self.acc))
        else:
            self.since += 1
        self.acc = []
        self.state, self.cast_ticks, _ = ctl.next(
            self.state, self.cast_ticks, self.sig, self.prev, self.since
        )
        self.prev = self.sig
        self.kind = _ACTION[self.state]
        self.pending = self.hold if self.kind == FORWARD else 1

    def __call__(self, obs: dict) -> dict:
        return self.act(obs)

    def act(self, obs: dict) -> dict:
        # shared obstacle override: after a collision turn away for OBSTACLE_TURN_TICKS windows,
        # alternating the side. Identical for every policy (equal obstacle information).
        if obs.get("obstacle") and self.avoid == 0:
            self.avoid = OBSTACLE_TURN_TICKS
            self.avoid_dir = RIGHT if self.avoid_dir == LEFT else LEFT
            self.pending, self.acc = 0, []
        if self.avoid > 0:
            self.avoid -= 1
            kind = self.avoid_dir
        else:
            m = self.measure(obs)
            if m is not None:
                self.acc.append(m)
            if self.pending == 0:
                self._decide()
            self.pending -= 1
            kind = self.kind
        a = action(kind, 0 if kind == STOP else TICK_MS, self.seq)
        self.seq += 1
        return a


class RssiFiltered(Policy):
    name = "rssi_filtered"

    def measure(self, obs):
        r = obs["median_rssi_dbm"]
        return None if r is None else conc(r)


class RssiNaive(Policy):
    name = "rssi_naive"

    def measure(self, obs):
        reports = obs.get("reports") or []
        return conc(max(r["rssi_dbm"] for r in reports)) if reports else None


class Nose(Policy):
    """Interface v1 only (identity given by the target id): the nose smells the target session's
    median RSSI as a one-device odor. ``blind=True``: no identity, the nose smells every device in
    ``reports`` (one sniff per device, tokens mfr + session uuid) and the best match wins."""

    name = "nose"

    def __init__(self, hold, gain, variant="connectome", seed=0, learn=True, blind=False, code="intensity"):
        self.variant, self.learns, self.blind, self.code = variant, learn, blind, code
        if code == "pop" and blind:
            raise ValueError("pop code is only defined for the identity-given nose")
        self.nose = get_nose(variant, seed)
        super().__init__(hold, gain, seed)

    def _odor(self, session: str, rssi: float) -> Advert:
        toks = device_tokens(session) if self.blind else (uuid_token(session),)
        return Advert(toks, rssi)

    def reset(self, learn_adverts):
        super().reset(learn_adverts)
        if not learn_adverts:
            self.i_ref = 1.0
            return
        if self.code == "pop":
            self.r_learn = float(statistics.median(a.rssi_dbm for a in learn_adverts))
            if self.learns:
                self.nose.learn(pop_odor(self.r_learn))
            else:  # ablation: a random odor (same rule as the intensity code)
                rng = np.random.default_rng([self.seed, int(1e3 * learn_adverts[0].rssi_dbm) & 0xFFFF])
                self.nose.learn([Advert((f"uuid:rand-{rng.integers(1 << 40):x}",), -59.0)])
            return
        if self.learns:
            odor = [Advert(learn_adverts[0].tokens if self.blind else (learn_adverts[0].tokens[-1],),
                           float(statistics.median(a.rssi_dbm for a in learn_adverts)))]
        else:  # ablation: a random odor (fixed by the seed and the window), not the target
            rng = np.random.default_rng([self.seed, int(1e3 * learn_adverts[0].rssi_dbm) & 0xFFFF])
            toks = ("mfr:004c", f"uuid:rand-{rng.integers(1 << 40):x}")
            odor = [Advert(toks if self.blind else toks[1:], -59.0)]
        self.nose.learn(odor)
        self.i_ref = max(self.nose.sniff(odor).intensity, 1e-6)

    def measure(self, obs):
        if self.code == "pop":
            r = obs["median_rssi_dbm"]
            if r is None:
                return None
            return self.nose.sniff(pop_odor(min(r, self.r_learn))).approach
        if self.blind:
            by: dict[str, list[float]] = defaultdict(list)
            for r in obs.get("reports") or []:
                by[r["id"]].append(r["rssi_dbm"])
            odors = [[self._odor(i, float(statistics.median(v)))] for i, v in by.items()]
        else:
            r = obs["median_rssi_dbm"]
            odors = [] if r is None else [[self._odor(obs["target_id"], r)]]
        if not odors:
            return None
        smells = self.nose.sniff_many(odors)  # one sniff per device
        return max(s.approach * min(s.intensity / self.i_ref, INTENSITY_CAP) for s in smells)


def make_policy(name: str, hold: float, gain: float, seed: int = 0, code: str = "intensity") -> Policy:
    """rssi_filtered | rssi_naive | nose_{connectome,rewired,random} | nose_nolearn, and
    nose_{connectome,rewired,random}_blind (no target id; reads the ``reports`` extension).
    ``code`` picks the nose's signal (see the module docstring); the baselines ignore it."""
    if name == "rssi_filtered":
        return RssiFiltered(hold, gain, seed)
    if name == "rssi_naive":
        return RssiNaive(hold, gain, seed)
    if name == "nose_nolearn":
        return Nose(hold, gain, "connectome", seed, learn=False, code=code)
    if name.startswith("nose_"):
        blind = name.endswith("_blind")
        return Nose(hold, gain, name[5:].removesuffix("_blind"), seed, blind=blind, code=code)
    raise ValueError(name)


POLICIES = (
    "nose_connectome", "nose_rewired", "nose_random", "nose_nolearn", "rssi_filtered",
    "rssi_naive", "nose_connectome_blind", "nose_rewired_blind",
)
