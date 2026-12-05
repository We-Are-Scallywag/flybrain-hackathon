"""Compare sanitized XIAO window diagnostics with the pinned Python FlyNose.

Only witnessed, raw-verified 500 ms windows in a single teaching session can
establish agreement. The role-to-session assignment is supplied by the operator;
the USB protocol does not transmit UUIDs or attest which image was flashed.
A reported forward is an LED intent. This program has no device interfaces.
"""

import argparse
from collections import Counter
from functools import lru_cache
import hashlib
import json
from pathlib import Path

from . import readout
from .model_export import PACK, channels


SOURCE_HASHES = {
    "model": "572d580d9900a5fc0edfecb2306324032bee1a14b3d1649b63055b8660bd1eca",
    "encoder": "284eda3bb6a53dd466e0b323099790601fd6dcd7ec5b7cd17c9c21f06e640cbf",
}
# Firmware prints %.4f. Allow half one displayed unit plus float32 reference
# arithmetic. Decisions below always use the full Python score, including ties.
SCORE_ERROR = 0.00005 + 0.0000002


def reference():
    from fly_nose import encoder, model
    from fly_nose.build import pack_file

    for module in (encoder, model):
        if (
            hashlib.sha256(Path(module.__file__).read_bytes()).hexdigest()
            != SOURCE_HASHES[module.__name__.split(".")[-1]]
        ):
            raise ValueError(f"unrecognized reference source {module.__name__}")
    if hashlib.sha256(pack_file().read_bytes()).hexdigest() != PACK:
        raise ValueError("unrecognized circuit pack")
    return model.FlyNose(model.load_variant("connectome"), seed=0)


def select(scores, present):
    choices = [
        (scores[i], role) for i, role in enumerate(("target", "decoy")) if present[i] and scores[i] >= 0.5
    ]
    if len(choices) == 2 and choices[0][0] == choices[1][0]:
        return "tie"
    return max(choices)[1] if choices else "none"


def replay(rows, target, decoy, *, make_model=reference):
    from fly_nose.encoder import Advert

    ids = (target, decoy)
    for uid in ids:
        channels(uid)  # Requires the same lowercase canonical, nonzero UUID as the firmware build.
    if target == decoy:
        raise ValueError("target and decoy must differ")
    if (
        len(rows) < 2
        or rows[0].get("type") != "capture_start"
        or rows[-1].get("type") != "capture_end"
        or rows[-1].get("status") != "finished"
    ):
        raise ValueError("one finished capture_start/capture_end envelope required")
    if rows[0].get("baud") != 115200 or any(type(r.get("host_monotonic_ns")) is not int for r in rows):
        raise ValueError("expected a sanitized, host-timestamped 115200 edge readout")
    for row in rows[1:-1]:
        if set(row) == {"host_monotonic_ns", "device"}:
            continue
        if (
            set(row) == {"host_monotonic_ns", "type", "reason"}
            and row["type"] == "host_notice"
            and row["reason"] in ("discarded_line", "partial_final_line")
        ):
            continue
        raise ValueError("unexpected raw record, capture splice or duplicate envelope")
    audit = readout.audit(rows)
    if audit["faults"] or audit["consistency_errors"]:
        raise ValueError(
            f"latched firmware fault or inconsistent raw telemetry: {audit['faults']}, {audit['consistency_errors']}"
        )

    diagnostics, discarded = [], False
    last_partial = False
    for row in rows[1:-1]:
        device = row.get("device", {})
        if row.get("type") == "host_notice":
            discarded = True
            last_partial = row["reason"] == "partial_final_line"
        if device.get("type") == "diagnostic":
            diagnostics.append((device, discarded))
            discarded = last_partial = False
    flags = [i for i, (d, _) in enumerate(diagnostics) if d["selected"] == "teaching"]
    if len(flags) != 1:
        raise ValueError(f"exactly one witnessed teaching decision required; saw {len(flags)}")
    teaching = flags[0]
    if any(d["selected"] != "none" for d, _ in diagnostics[:teaching]):
        raise ValueError("active selection before teaching; ambiguous model state")
    if not audit["windows"][teaching]["raw_medians_verified"]:
        raise ValueError("missing or inconsistent raw evidence at the teaching window")

    # If the capture joined after scan start, the teaching frame alone can
    # anchor a fresh known pattern. Never reconstruct an unobserved prior state.
    def break_reason(i):
        diag, notice = diagnostics[i]
        raw = audit["windows"][i]
        if not raw["raw_medians_verified"]:
            return "incomplete_raw_window"
        if i > 0 and diag["end_ms"] != diagnostics[i - 1][0]["end_ms"] + readout.WINDOW_MS:
            return "missing_diagnostic"
        if i > 0 and raw["usb_drops_since_previous_retained"] != 0:
            return "usb_drop_counter_increased"
        if notice:
            return "discarded_host_line"
        return None

    from_scan_start = (
        diagnostics[0][0]["end_ms"] == readout.WINDOW_MS
        and diagnostics[0][0]["usb_drops"] == 0
        and not any(break_reason(i) for i in range(teaching + 1))
    )
    start = 0 if from_scan_start else teaching
    model = make_model()
    model.pattern = None
    taught = False
    matched = []
    mismatches = []
    stop_reason = None
    max_error = 0.0

    @lru_cache(None)
    def sniff(role, median):
        return model.sniff([Advert(("uuid:" + ids[role],), median)]).approach

    for i in range(start, len(diagnostics)):
        diag = diagnostics[i][0]
        raw = audit["windows"][i]
        reason = break_reason(i)
        if i > start and reason:
            stop_reason = reason
            break
        levels = raw["retained_medians_dbm"]
        expected = [0.0, 0.0]
        if not taught:
            selection = "none"
            if levels[0] is not None:
                example = [Advert(("uuid:" + target,), levels[0])]
                if model.sniff(example).kc_active.any():
                    model.learn(example)
                    taught = True
                    selection = "teaching"
        else:
            expected = [
                sniff(role, value) if value is not None else 0.0 for role, value in enumerate(levels)
            ]
            selection = select(expected, [v is not None for v in levels])
        score_errors = [abs(a - b) for a, b in zip(expected, diag["scores"], strict=True)]
        max_error = max(max_error, *score_errors)
        intent = "forward" if selection == "target" else "stop"
        differences = []
        if any(round(x, 4) != x for x in diag["scores"]):
            differences.append("unsupported_score_precision")
        if max(score_errors) > SCORE_ERROR:
            differences.append("scores")
        if diag["selected"] != selection:
            differences.append("selected")
        if diag["intent"] != intent:
            differences.append("intent")
        record = dict(
            end_ms=diag["end_ms"],
            median_dbm=levels,
            python_scores=[float(s) for s in expected],
            device_scores=diag["scores"],
            python_selected=selection,
            device_selected=diag["selected"],
            python_intent=intent,
            device_intent=diag["intent"],
        )
        if differences:
            mismatches.append(dict(record, discrepancies=differences))
        matched.append(record)
    if len(matched) <= teaching - start + 1 and not mismatches:
        stop_reason = stop_reason or "no_verified_post_teaching_window"

    outcome = (
        "mismatch" if mismatches else "interval_only" if stop_reason or not from_scan_start else "match"
    )
    return dict(
        status=outcome,
        scope="LED diagnostic intent only; supplied UUID roles, no motion or image attestation",
        pack_sha256=PACK,
        reference_source_sha256=SOURCE_HASHES,
        reference_seed=0,
        uuid_roles={"target": target, "decoy": decoy},
        window_ms=readout.WINDOW_MS,
        score_printed_decimals=4,
        max_score_absolute_tolerance=SCORE_ERROR,
        max_observed_absolute_error=max_error,
        diagnostic_windows=len(diagnostics),
        checked_windows=len(matched),
        checked_scores=len(matched) * 2,
        teaching_end_ms=diagnostics[teaching][0]["end_ms"],
        first_checked_end_ms=matched[0]["end_ms"],
        last_checked_end_ms=matched[-1]["end_ms"],
        scan_prefix_verified=from_scan_start,
        skipped_before_interval=start,
        skipped_after_interval=len(diagnostics) - start - len(matched),
        interval_end_reason=stop_reason,
        last_partial_host_line=last_partial,
        trailing_unparsed_line=discarded,
        coverage="Only raw-verified closed windows in the stated interval were scored.",
        raw_without_diagnostic=audit["raw_without_diagnostic"],
        usb_drops_at_first=audit["usb_drops_at_first"],
        usb_drops_at_last=audit["usb_drops_at_last"],
        missing_internal_diagnostics=audit["missing_internal_diagnostics"],
        selection_counts=dict(Counter(r["device_selected"] for r in matched)),
        mismatches=mismatches,
        windows=matched,
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    parser.add_argument("--target", required=True)
    parser.add_argument("--decoy", required=True)
    args = parser.parse_args()
    raw = args.input.read_bytes()
    try:
        result = replay([json.loads(line) for line in raw.splitlines()], args.target, args.decoy)
    except (TypeError, KeyError, ValueError, AttributeError) as exc:
        result = {"status": "unsupported", "reason": str(exc)}
    result["input_sha256"] = hashlib.sha256(raw).hexdigest()
    print(json.dumps(result, indent=2, allow_nan=False))
    return 0 if result["status"] == "match" else 1


if __name__ == "__main__":
    raise SystemExit(main())
