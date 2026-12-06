"""Replay one measured and one matched hypothetical stimulus through the team's model."""

import base64
import copy
import hashlib
import json
import platform
from pathlib import Path
from statistics import median

import numpy as np
import scipy
from fly_nose.build import pack_file
from fly_nose.encoder import Advert, concentration, token_glomeruli
from fly_nose.model import STEPS, FlyNose, load_variant
from scipy.sparse import csr_matrix

from fly_nose_io.competition.edge.model_export import PACK, channels

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
RAW = HERE.parent / "linux_ble/evidence/physical-signed-iphone16-b277.jsonl"
RECEIPT = RAW.with_name("physical-signed-iphone16-b277-scores.json")
RAW_SHA = "6c6d5dc4fede6eeca6d2fde374d11e52921d1180ffcb7dd1e6f122fd35e1ffcd"
IDS = {
    "16": "69f6aee6-9264-4773-b277-e8c8d79f6db5",
    "17": "d86f5d29-2062-4dfb-9200-540987c7829c",
}


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def conditions():
    assert sha(RAW) == RAW_SHA and sha(pack_file()) == PACK
    rows = [json.loads(line) for line in RAW.read_text().splitlines()]
    packets = [row for row in rows if row["type"] == "packet"]
    assert {row["session_id"] for row in packets} == {IDS["16"]}
    first = [p for p in packets if 0 <= p["timestamp_ms"] < 500]
    rssi = median(p["rssi_dbm"] for p in first)
    archived = json.loads(RECEIPT.read_text())
    assert rssi == -54 == archived["windows"][0]["median_rssi_dbm"][0]
    assert archived["teaching_end_ms"] == 500 and len(first) == 1
    adverts = [[Advert(("uuid:" + selector,), rssi)] for selector in IDS.values()]
    return adverts, {
        "first_window_ms": [0, 500],
        "packet": first[0],
        "total_packets": len(packets),
        "capture_median_dbm": median(p["rssi_dbm"] for p in packets),
        "sha256": RAW_SHA,
        "source_file": str(RAW.relative_to(ROOT)),
        "capture_commit": "0e6b1f4",
        "rssis_dbm": [a[0].rssi_dbm for a in adverts],
    }


def activity(rates):
    return {
        "n": len(rates),
        "active": int(np.count_nonzero(rates > 0)),
        "sum": float(np.sum(rates, dtype=np.float64)),
    }


def measure(nose, adverts, reference_patterns=None):
    drive = nose._drive(adverts)
    rates, _ = nose._run(drive)
    kc = rates[nose.idx["KC"]] > 0
    pn = rates[nose.idx["PN"]]
    assert np.array_equal(rates[nose.idx["ORN"]], drive)
    reference_patterns = kc.copy() if reference_patterns is None else reference_patterns
    scores = []
    for reference in reference_patterns.T:
        nose.pattern = reference
        scores.append(nose._approach(kc).tolist())
    glom = np.array(nose.pack.metadata["glomerulus"])[nose.idx["PN"]]
    result = {}
    for i, (name, session_id) in enumerate(IDS.items()):
        indices = token_glomeruli(adverts[i][0].tokens[0], len(nose.glomeruli))
        assert list(indices) == channels(session_id)
        names = [nose.glomeruli[j] for j in indices]
        selected = np.isin(nose.orn_glom, indices)
        np.testing.assert_array_equal(
            drive[:, i], selected * np.float32(concentration(adverts[i][0].rssi_dbm))
        )
        groups = {
            label: activity(pn[glom == label, i])
            for label in sorted(set(glom))
            if label
        }
        tagged = glom != ""
        matched = np.isin(glom, names)
        mb = rates[nose.idx["MBON"], i]
        result[name] = {
            "session_id": session_id,
            "input_dbm": adverts[i][0].rssi_dbm,
            "channels": list(indices),
            "glomeruli": names,
            "drive_each": concentration(adverts[i][0].rssi_dbm),
            "orn": activity(drive[:, i]),
            "orn_counts": [int(np.sum(nose.orn_glom == j)) for j in indices],
            "pn_total": activity(pn[:, i]),
            "pn_annotated": activity(pn[tagged, i]),
            "pn_unassigned": activity(pn[~tagged, i]),
            "pn_matching": activity(pn[matched, i]),
            "pn_by_annotation": groups,
            "kc": activity(rates[nose.idx["KC"], i]),
            "kc_bits_le": base64.b64encode(
                np.packbits(kc[:, i], bitorder="little")
            ).decode(),
            "mbons": activity(mb),
            "mbon_rates": mb.astype(float).tolist(),
            "score_to_16": scores[0][i],
            "score_to_17": scores[1][i],
        }
        assert np.isclose(
            result[name]["pn_total"]["sum"],
            result[name]["pn_annotated"]["sum"] + result[name]["pn_unassigned"]["sum"],
        )
    shared = int((kc[:, 0] & kc[:, 1]).sum())
    return {"handsets": result, "kc_shared": shared}, kc.copy()


def check_archived_scores(nose, template):
    windows = json.loads(RECEIPT.read_text())["windows"]
    positive = [w for w in windows if w["counts"][0] > 0]
    nose.learn(template)
    query = [[Advert(template[0].tokens, w["median_rssi_dbm"][0])] for w in positive]
    errors = [
        abs(smell.approach - w["fly_similarity"][0])
        for smell, w in zip(nose.sniff_many(query), positive, strict=True)
    ]
    assert len(windows) == 50 and len(positive) == 27 and max(errors) < 1e-5
    assert all(w["fly_similarity"][0] is None for w in windows if not w["counts"][0])
    return {
        "total_windows": len(windows),
        "observed_windows": len(positive),
        "max_abs_score_error": max(errors),
    }


def main():
    adverts, capture = conditions()
    result = {
        "pack_sha256": PACK,
        "source": capture,
        "seed": 0,
        "steps": STEPS,
        "versions": {
            "python": platform.python_version(),
            "numpy": np.__version__,
            "scipy": scipy.__version__,
        },
        "stimulus_evidence": {
            "16": "Historical B277 primary HCI report, first [0,500) ms window in 0e6b1f4. This phone was the capture target and is the current comparison phone.",
            "17": "Current operator-enrolled D86F selector. Input RSSI was injected at the 16 Pro window median; no measured D86F RSSI is used.",
        },
        "activation": "Positive final-step model rate; arbitrary units, not measured firing rates.",
        "controls": {},
    }
    for variant in ("connectome", "rewired", "random"):
        nose = FlyNose(load_variant(variant, seed=0), seed=0)
        assert nose.pack.n_neurons == 4337 and nose.Wsp.nnz == 46665
        row, patterns = measure(nose, adverts)
        row["calibration"] = nose.calibration
        result["controls"][variant] = row
        if variant == "connectome":
            for i, (phone, a) in enumerate(zip(IDS, adverts, strict=True)):
                nose.learn(adverts[0])
                public = nose.sniff(a)
                assert np.array_equal(public.kc_active, patterns[:, i])
                assert (
                    abs(public.approach - row["handsets"][phone]["score_to_16"]) < 1e-5
                )
            result["archive_replay"] = check_archived_scores(nose, adverts[0])
            result["role_counts"] = {k: len(v) for k, v in nose.idx.items()}
            result["mbon_order"] = [
                {
                    "root_id": str(nose.pack.root_id[j]),
                    "cell_type": str(nose.pack.cell_type[j]),
                }
                for j in nose.idx["MBON"]
            ]
            # Fork the calibrated dynamics. Replace only the indicated [post, pre] entries.
            blocked = copy.copy(nose)
            sparse = nose.Wsp.tocoo()
            cut = np.isin(sparse.col, nose.idx["ORN"]) & np.isin(
                sparse.row, nose.idx["PN"]
            )
            blocked.Wsp = csr_matrix(
                (sparse.data[~cut], (sparse.row[~cut], sparse.col[~cut])),
                shape=sparse.shape,
            )
            assert (nose.Wsp != blocked.Wsp).nnz == cut.sum() == 2100
            assert (
                blocked.gain is nose.gain
                and blocked.theta is nose.theta
                and blocked.pn_ref == nose.pn_ref
            )
            row, _ = measure(blocked, adverts, reference_patterns=patterns)
            row["removed_directed_pairs"] = int(cut.sum())
            row["remaining_pairs"] = int(blocked.Wsp.nnz)
            result["controls"]["blocked_direct_orn_pn"] = row
    # Verify the same channels, levels and role-local drive in every topology.
    for phone in IDS:
        for row in result["controls"].values():
            for key in ["channels", "input_dbm", "orn", "drive_each", "orn_counts"]:
                assert (
                    row["handsets"][phone][key]
                    == result["controls"]["connectome"]["handsets"][phone][key]
                )
    result["source_sha256"] = {
        str(p.relative_to(ROOT)): sha(p)
        for p in [
            ROOT / "flybrain/demos/fly-nose/src/fly_nose" / n
            for n in ("encoder.py", "model.py", "build.py")
        ]
        + [ROOT / "flybrain/packages/flybrain-data/src/flybrain_data/controls.py"]
    }
    (HERE / "pathway.json").write_text(
        json.dumps(result, indent=2, allow_nan=False) + "\n"
    )


if __name__ == "__main__":
    main()
