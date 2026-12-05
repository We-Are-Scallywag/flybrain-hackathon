"""Build the olfactory circuit pack (right hemisphere) from the FlyWire v783 files in ``data/``.

Conventions follow ``flybrain_data.build``: synapses summed over neuropils, pairs under the
threshold dropped, sign from the presynaptic neuron's predicted transmitter (ACh +, GABA/Glu -).
"""

from __future__ import annotations

import argparse
import datetime as _dt
import sys
from importlib import resources
from pathlib import Path

import numpy as np
from flybrain_data.build import CITATION, _sign_of, load_edges
from flybrain_data.download import ANNOTATIONS_REPO, FILES, ZENODO_RECORD, default_data_dir
from flybrain_data.pack import CircuitPack

ROLES = ("ORN", "PN", "LN", "KC", "APL", "MBON")
CELL_CLASS_ROLE = {
    "olfactory": "ORN",
    "ALPN": "PN",
    "ALLN": "LN",
    "Kenyon_Cell": "KC",
    "MBON": "MBON",
}
APL_TYPE = "APL"
# FlyWire gives most Kenyon-cell input as 1-4 synapses per partner pair; 5 (the kit's value)
# keeps 94-96% of the PN->KC and ORN->PN synapses and 62% of KC->MBON, see metadata.
MIN_SYNAPSES = 5
PACK_NAME = "olfactory"


def pack_file() -> Path:
    return Path(str(resources.files("fly_nose") / "packs" / f"{PACK_NAME}.npz"))


def _role_of(cell_class: str, cell_type: str) -> str:
    if cell_type == APL_TYPE:
        return "APL"
    return CELL_CLASS_ROLE.get(cell_class, "")


def glomerulus_of(role: str, cell_type: str, sub_class: str) -> str:
    if role == "ORN":
        return "" if cell_type == "nan" else cell_type.removeprefix("ORN_")  # 2 unannotated ORNs
    if role == "PN" and sub_class == "uniglomerular":
        return cell_type.split("_")[0]
    return ""


def find_data(data_dir: Path | None) -> tuple[Path, Path]:
    """Annotation and connection files: the kit's names, or the hackathon repo's ``data/`` names."""
    here = Path(__file__).resolve()
    candidates = (
        [Path(data_dir)] if data_dir else [default_data_dir(), *(p / "data" for p in here.parents)]
    )
    names = [
        (FILES["annotations"].name, FILES["connections"].name),
        ("flywire_neuron_annotations.tsv", "proofread_connections_783.feather"),
    ]
    for d in candidates:
        for ann, con in names:
            if (d / ann).exists() and (d / con).exists():
                return d / ann, d / con
    raise FileNotFoundError(
        f"FlyWire files not found in {[str(c) for c in candidates]}; pass --data-dir"
    )


def build_pack(data_dir: Path | None = None, min_synapses: int = MIN_SYNAPSES) -> CircuitPack:
    import pandas as pd

    ann_path, con_path = find_data(data_dir)

    cols = ["root_id", "super_class", "cell_class", "cell_sub_class", "cell_type", "side", "top_nt"]
    ann = pd.read_csv(
        ann_path, sep="\t", usecols=cols, dtype={"root_id": "int64"}, low_memory=False
    )
    ann = ann[ann.side == "right"].copy()
    ann["role"] = [
        _role_of(str(c), str(t)) for c, t in zip(ann.cell_class, ann.cell_type, strict=True)
    ]
    sel = ann[ann.role != ""].copy()
    for role in ROLES:
        if not (sel.role == role).any():
            raise ValueError(f"no {role} neurons found; check the annotation class names")
    sel["glomerulus"] = [
        glomerulus_of(r, str(t), str(s))
        for r, t, s in zip(sel.role, sel.cell_type, sel.cell_sub_class, strict=True)
    ]
    sel["role_rank"] = sel.role.map({r: i for i, r in enumerate(ROLES)})
    sel = sel.sort_values(["role_rank", "cell_type", "root_id"]).reset_index(drop=True)
    ids = sel.root_id.to_numpy(np.int64)
    pos = {r: i for i, r in enumerate(ids)}
    n = len(ids)

    edges = load_edges(con_path, ids)
    edges["post"] = edges.post_pt_root_id.map(pos)
    edges["pre"] = edges.pre_pt_root_id.map(pos)
    raw = np.zeros((n, n), dtype=np.int64)
    np.add.at(raw, (edges.post.to_numpy(), edges.pre.to_numpy()), edges.syn_count.to_numpy())
    counts = np.where(raw >= min_synapses, raw, 0).astype(np.int32)

    nt = sel.top_nt.fillna("unknown").astype(str).to_numpy()
    sign = np.array([_sign_of(x) for x in nt], dtype=np.int8)
    role = sel.role.to_numpy()

    def block_stats(m: np.ndarray) -> dict:
        out = {}
        for pre in ROLES:
            for post in ROLES:
                b = m[np.ix_(role == post, role == pre)]
                if b.any():
                    out[f"{pre}->{post}"] = {
                        "pairs": int(np.count_nonzero(b)),
                        "synapses": int(b.sum()),
                    }
        return out

    meta = {
        "dataset": "FlyWire FAFB proofread connections v783",
        "description": (
            "Right-hemisphere olfactory circuit: olfactory receptor neurons (ORN), antennal-lobe "
            "projection neurons (PN) and local neurons (LN), Kenyon cells (KC), the APL "
            "neuron and mushroom-body output neurons (MBON)."
        ),
        "role": role.tolist(),
        "glomerulus": sel.glomerulus.tolist(),
        "role_counts": {r: int((role == r).sum()) for r in ROLES},
        "weight": (
            "synapse count summed over all neuropils for each (pre, post) pair, multiplied by "
            "the sign of the presynaptic neuron's predicted neurotransmitter (top_nt): "
            "acetylcholine +1, GABA/glutamate -1, other/unknown +1 (Shiu et al. 2024)"
        ),
        "matrix_convention": "W[post, pre]",
        "min_synapses": min_synapses,
        "threshold_rule": f"pairs with summed synapse count >= {min_synapses} kept",
        "pairs_before_threshold": int(np.count_nonzero(raw)),
        "pairs_after_threshold": int(np.count_nonzero(counts)),
        "synapses_before_threshold": int(raw.sum()),
        "synapses_after_threshold": int(counts.sum()),
        "blocks_before_threshold": block_stats(raw),
        "blocks_after_threshold": block_stats(counts),
        "side": "right soma side only; no neurons subsampled",
        "built": _dt.date.today().isoformat(),
        "sources": {
            "connections": f"{ZENODO_RECORD} ({FILES['connections'].name})",
            "annotations": f"{ANNOTATIONS_REPO} (supplemental_files/{FILES['annotations'].name})",
        },
        "license": "CC BY 4.0",
        "attribution": CITATION,
    }
    return CircuitPack(
        name=PACK_NAME,
        counts=counts,
        sign=sign,
        root_id=ids,
        cell_type=sel.cell_type.astype(str).to_numpy(),
        side=sel.side.astype(str).to_numpy(),
        nt=nt,
        ring_angle=np.full(n, np.nan),
        metadata=meta,
    )


def describe(pack: CircuitPack) -> str:
    m = pack.metadata
    head = (
        f"CircuitPack {pack.name!r}: {pack.n_neurons} neurons, {pack.n_edges} edges, "
        f"{int(pack.counts.sum())} synapses"
    )
    lines = [head]
    lines.append("neurons per role: " + ", ".join(f"{r}={v}" for r, v in m["role_counts"].items()))
    lines.append(
        f"threshold >= {m['min_synapses']} synapses: pairs {m['pairs_before_threshold']} -> "
        f"{m['pairs_after_threshold']}, synapses {m['synapses_before_threshold']} -> "
        f"{m['synapses_after_threshold']}"
    )
    lines.append("blocks (pairs/synapses before -> after threshold):")
    before, after = m["blocks_before_threshold"], m["blocks_after_threshold"]
    for k, a in after.items():
        b = before[k]
        lines.append(
            f"  {k:<10} {b['pairs']:>6}/{b['synapses']:<7} -> {a['pairs']:>6}/{a['synapses']}"
        )
    gloms = {g for g, r in zip(m["glomerulus"], m["role"], strict=True) if r == "ORN" and g}
    lines.append(f"glomeruli with ORNs: {len(gloms)}")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="fly-nose-build", description=__doc__)
    ap.add_argument("--data-dir", type=Path, default=None)
    ap.add_argument("--min-synapses", type=int, default=MIN_SYNAPSES)
    ap.add_argument("--out", type=Path, default=None)
    a = ap.parse_args(argv)
    try:
        pack = build_pack(a.data_dir, a.min_synapses)
    except FileNotFoundError as e:
        print(f"fly-nose-build: {e}", file=sys.stderr)
        return 2
    out = pack.save(a.out or pack_file())
    print(describe(pack))
    print(f"wrote {out} ({out.stat().st_size / 1e6:.2f} MB)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
