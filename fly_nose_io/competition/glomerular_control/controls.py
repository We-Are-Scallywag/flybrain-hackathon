"""Within-glomerulus ORN->PN partner swaps on the full olfactory pack.

Only the ORN->PN block changes. Every swap exchanges the postsynaptic PNs of two existing
ORN->PN edges whose presynaptic ORNs carry the same glomerulus label:

    (a -> b, w_ab), (c -> d, w_cd)  becomes  (a -> d, w_ab), (c -> b, w_cd)

Consequences, all checked by ``invariants``:
* every ORN keeps its out-degree to PNs and its outgoing synapse-count multiset (weights travel
  with the presynaptic ORN), and therefore its sign;
* every PN keeps its exact number of incoming edges from each ORN glomerulus, so the
  glomerulus -> PN convergence table is identical to the native wiring;
* no duplicate edge or self-edge is created; all other blocks are byte-identical.

``exact_count=True`` additionally requires w_ab == w_cd, so each PN also keeps its incoming
synapse-count multiset from each glomerulus (and hence its total input weight). It changes
fewer edges; both are reported.
"""

from __future__ import annotations

import numpy as np
from flybrain_data.pack import CircuitPack

SWAPS_PER_EDGE = 50


def block(pack: CircuitPack):
    role = np.asarray(pack.metadata["role"])
    glom = np.asarray(pack.metadata["glomerulus"])
    orn = np.flatnonzero(role == "ORN")
    pn = np.flatnonzero(role == "PN")
    return role, glom, orn, pn


def pairing_swap(
    pack: CircuitPack, seed, exact_count: bool = False, swaps_per_edge: int = SWAPS_PER_EDGE
) -> CircuitPack:
    if pack.by_neuropil is not None:
        raise ValueError("per-neuropil split not supported")
    rng = np.random.default_rng(seed)
    _, glom, orn, pn = block(pack)
    counts = pack.counts
    sub = counts[np.ix_(pn, orn)]
    r, c = np.nonzero(sub)
    post_all, pre_all = pn[r], orn[c]
    w = counts[post_all, pre_all]
    new_post = post_all.copy()
    accepted = attempted = 0
    pre_glom = glom[pre_all]
    for g in sorted(set(pre_glom.tolist())):
        idx = np.flatnonzero(pre_glom == g)
        if len(idx) < 2:
            continue
        pre = pre_all[idx]
        post = new_post[idx].copy()
        wg = w[idx]
        present = set(zip(post.tolist(), pre.tolist(), strict=True))
        for _ in range(swaps_per_edge * len(idx)):
            attempted += 1
            i, j = rng.integers(0, len(idx), size=2)
            a, b, cc, d = pre[i], post[i], pre[j], post[j]
            if a == cc or b == d:
                continue
            if exact_count and wg[i] != wg[j]:
                continue
            if (d, a) in present or (b, cc) in present:
                continue
            present.difference_update({(b, a), (d, cc)})
            present.update({(d, a), (b, cc)})
            post[i], post[j] = d, b
            accepted += 1
        new_post[idx] = post
    new = counts.copy()
    new[post_all, pre_all] = 0
    new[new_post, pre_all] = w
    if np.count_nonzero(new[np.ix_(pn, orn)]) != len(w):
        raise AssertionError("edge collision")
    return pack.replace_counts(
        new,
        variant="pairing_exact" if exact_count else "pairing",
        control="within-presynaptic-glomerulus ORN->PN partner swaps"
        + (", equal synapse counts only" if exact_count else ""),
        control_swaps_accepted=int(accepted),
        control_swaps_attempted=int(attempted),
    )


def eligibility(pack: CircuitPack, exact_count: bool = False, channels=None) -> dict:
    """Edges that have at least one legal swap partner in the native graph."""
    _, glom, orn, pn = block(pack)
    sub = pack.counts[np.ix_(pn, orn)]
    r, c = np.nonzero(sub)
    post, pre, w = pn[r], orn[c], sub[r, c]
    present = set(zip(post.tolist(), pre.tolist(), strict=True))
    g = glom[pre]
    ok = np.zeros(len(w), bool)
    for i in range(len(w)):
        for j in np.flatnonzero(g == g[i]):
            if pre[i] == pre[j] or post[i] == post[j]:
                continue
            if exact_count and w[i] != w[j]:
                continue
            if (post[j], pre[i]) in present or (post[i], pre[j]) in present:
                continue
            ok[i] = True
            break
    out = dict(edges=len(w), eligible=int(ok.sum()))
    if channels is not None:
        driven = np.isin(g, list(channels))
        out.update(edges_driven=int(driven.sum()), eligible_driven=int((ok & driven).sum()))
    return out


def diff(native: CircuitPack, ctrl: CircuitPack, channels=None) -> dict:
    """What actually differs between native and control ORN->PN blocks."""
    _, glom, orn, pn = block(native)
    a = native.counts[np.ix_(pn, orn)]
    b = ctrl.counts[np.ix_(pn, orn)]
    ea, eb = a != 0, b != 0
    changed = ea & ~eb  # native edges whose (PN, ORN) pairing no longer exists
    g = glom[orn]
    tot_a, tot_b = a.sum(1), b.sum(1)
    pn_changed = (ea != eb).any(1)
    out = dict(
        edges=int(ea.sum()),
        edges_changed=int(changed.sum()),
        orns_with_changed_edge=int(changed.any(0).sum()),
        pns_with_changed_input=int(pn_changed.sum()),
        pn_input_weight_abs_change_total=int(np.abs(tot_a - tot_b).sum()),
        pn_input_weight_total=int(tot_a.sum()),
        pns_with_weight_total_change=int((tot_a != tot_b).sum()),
        max_pn_relative_weight_change=float(
            np.max(np.abs(tot_a - tot_b) / np.maximum(tot_a, 1))
        ),
    )
    if channels is not None:
        driven = np.isin(g, list(channels))
        out.update(
            edges_driven=int(ea[:, driven].sum()),
            edges_changed_driven=int(changed[:, driven].sum()),
        )
    return out


def invariants(native: CircuitPack, ctrl: CircuitPack, exact_count: bool = False) -> None:
    role, glom, orn, pn = block(native)
    A, B = native.counts, ctrl.counts
    mask = np.zeros_like(A, bool)
    mask[np.ix_(pn, orn)] = True
    if not np.array_equal(A[~mask], B[~mask]):
        raise AssertionError("non ORN->PN entries changed")
    if not np.array_equal(native.sign, ctrl.sign):
        raise AssertionError("signs changed")
    if np.any(np.diag(B) != np.diag(A)):
        raise AssertionError("self-edge changed")
    a, b = A[np.ix_(pn, orn)], B[np.ix_(pn, orn)]
    if (a != 0).sum() != (b != 0).sum():
        raise AssertionError("edge count")
    for k in range(len(orn)):
        if sorted(a[:, k][a[:, k] != 0]) != sorted(b[:, k][b[:, k] != 0]):
            raise AssertionError("ORN weight multiset")
    g = glom[orn]
    for gg in set(g.tolist()):
        cols = g == gg
        if not np.array_equal((a[:, cols] != 0).sum(1), (b[:, cols] != 0).sum(1)):
            raise AssertionError("PN in-degree by presynaptic glomerulus")
        if exact_count:
            for j in range(len(pn)):
                x, y = a[j, cols], b[j, cols]
                if sorted(x[x != 0]) != sorted(y[y != 0]):
                    raise AssertionError("PN weight multiset by glomerulus")
