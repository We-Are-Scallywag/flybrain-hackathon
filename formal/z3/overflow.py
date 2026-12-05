"""Z3 proof: the XIAO fixed-point nose step cannot overflow its int32 accumulator.

Device format: W[post, pre] quantized per post neuron to int8 (q = round(127 * w / max|w_row|),
the row scale applied after the sum), firing rates uint8 in [0, 255], products summed in int32
in pre-index order. Z3 proves no partial sum can leave int32 for any neuron up to the pack's
largest fan-in, then checks the C step (int32 bit-vector mul/add) by induction.

Run: cd flybrain && uv run --with z3-solver python ../formal/z3/overflow.py
"""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import z3

from flybrain_data.pack import CircuitPack

PACK = Path(__file__).resolve().parents[2] / "flybrain/demos/fly-nose/src/fly_nose/packs/olfactory.npz"
RATE_MAX = 255
INT32_MIN, INT32_MAX = -(2**31), 2**31 - 1


def quantize(W: np.ndarray) -> np.ndarray:
    peak = np.abs(W).max(axis=1, keepdims=True)
    peak[peak == 0] = 1
    return np.rint(127 * W / peak).astype(np.int64)


def interval_bounds(q: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Largest and smallest reachable partial sum per neuron (all prefixes)."""
    pos = np.cumsum(np.clip(q, 0, None) * RATE_MAX, axis=1).max(axis=1)
    neg = np.cumsum(np.clip(q, None, 0) * RATE_MAX, axis=1).min(axis=1)
    return pos, neg


def prove_general(max_fan_in: int) -> z3.CheckSatResult:
    """Any neuron with fan-in <= max_fan_in, any int8 weights, any uint8 rates: can some partial
    sum leave int32? Each term lies in [-128*255, 127*255]; a prefix of k terms in k times that."""
    k, lo, hi = z3.Ints("k lo hi")
    s = z3.Solver()
    s.add(k >= 0, k <= max_fan_in)
    s.add(lo == -128 * RATE_MAX * k, hi == 127 * RATE_MAX * k)
    s.add(z3.Or(hi > INT32_MAX, lo < INT32_MIN))
    return s.check()


def prove_step_bv(max_fan_in: int) -> z3.CheckSatResult:
    """C semantics, by induction over the sum: after k < max_fan_in terms the int32 accumulator
    lies in [-128*255*k, 127*255*k]; one more int8 * uint8 term (each widened to int32, then
    bvmul and bvadd) cannot overflow and leaves it in the range for k + 1. Covers every neuron
    whose fan-in is at most max_fan_in, whatever its weights or the rates."""
    k, acc = z3.BitVecs("k acc", 32)
    w, r = z3.BitVec("w", 8), z3.BitVec("r", 8)
    term = z3.SignExt(24, w) * z3.ZeroExt(24, r)
    nxt = acc + term
    lo = z3.BitVecVal(-128 * RATE_MAX, 32)
    hi = z3.BitVecVal(127 * RATE_MAX, 32)
    s = z3.Solver()
    s.add(z3.ULT(k, max_fan_in), lo * k <= acc, acc <= hi * k)  # invariant before the step
    bad = z3.Or(
        z3.Not(z3.BVMulNoOverflow(z3.SignExt(24, w), z3.ZeroExt(24, r), True)),
        z3.Not(z3.BVAddNoOverflow(acc, term, True)),
        z3.Not(z3.BVAddNoUnderflow(acc, term)),
        z3.Not(z3.And(lo * (k + 1) <= nxt, nxt <= hi * (k + 1))),  # invariant after the step
    )
    s.add(bad)
    return s.check()


def main() -> int:
    pack = CircuitPack.from_npz(PACK)
    q = quantize(pack.W.astype(np.float64))
    pos, neg = interval_bounds(q)
    fan_in = (q != 0).sum(axis=1)
    print(f"pack {PACK.name}: {pack.n_neurons} neurons, max fan-in {fan_in.max()}, "
          f"largest partial sum {pos.max():,}, smallest {neg.min():,}")

    general = prove_general(int(fan_in.max()))
    print(f"general lemma (any weights, fan-in <= {fan_in.max()}): "
          f"{'no partial sum leaves int32 (unsat)' if general == z3.unsat else general}")
    failures = int(general != z3.unsat)

    step = prove_step_bv(int(fan_in.max()))
    print(f"bit-vector step (int32 C semantics, induction over fan-in <= {fan_in.max()}): "
          f"{'no overflow, invariant kept (unsat)' if step == z3.unsat else step}")
    failures += step != z3.unsat

    exact_ok = pos.max() <= INT32_MAX and neg.min() >= INT32_MIN
    print(f"exact prefix sums of the quantized pack within int32: {exact_ok}")
    failures += not exact_ok
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
