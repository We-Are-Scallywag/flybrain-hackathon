"""Score the target and any enrolled decoy before selecting the taught source."""
import argparse
import hashlib
import json
from pathlib import Path

from fly_nose_io.replay import canonical, windows


def score_capture(rows, target, decoy, model):
    from fly_nose.encoder import Advert
    if target == decoy:
        raise ValueError("two distinct enrollments required")
    if not rows or rows[-1].get("type") != "tick":
        raise ValueError("missing terminal tick")
    enrollments = (target,) if decoy is None else (target, decoy)
    observations = [list(windows(rows, s, enrollments)) for s in enrollments]
    samples = list(zip(*observations, strict=True))

    def advert(idx, obs):
        return Advert(("uuid:" + enrollments[idx],), obs["median_rssi_dbm"])

    teaching_index = None
    for index, sample in enumerate(samples):
        target_obs = sample[0]
        if target_obs["packet_count"]:
            model.learn([advert(0, target_obs)])
            if model.pattern.any():
                teaching_index = index
                break
    after_teaching = [] if teaching_index is None else samples[teaching_index:]
    unique = {advert(i, obs) for pair in after_teaching for i, obs in enumerate(pair) if obs["packet_count"]}
    # Bound working memory when the input trace contains many signal levels.
    ordered = sorted(unique, key=lambda a: (a.tokens, a.rssi_dbm))
    scores = {}
    for start in range(0, len(ordered), 16):
        chunk = ordered[start:start+16]
        for sample, smell in zip(chunk, model.sniff_many([[item] for item in chunk]), strict=True):
            scores[sample] = smell.approach

    def select(values, threshold):
        candidates = [(value, label) for value, label in zip(values, ("target", "decoy"))
                      if value is not None and value >= threshold]
        candidates.sort(reverse=True)
        if len(candidates) == 2 and candidates[0][0] == candidates[1][0]:
            return "tie"
        return candidates[0][1] if candidates else "abstain"

    results = []
    for index, pair in enumerate(samples):
        level = [o["median_rssi_dbm"] for o in pair]
        counts = [o["packet_count"] for o in pair]
        has_pattern = teaching_index is not None and index >= teaching_index
        similarity = [scores[advert(i, obs)] if has_pattern and obs["packet_count"] else None
                      for i, obs in enumerate(pair)]
        results.append(dict(end_ms=pair[0]["timestamp_ms"], counts=counts, median_rssi_dbm=level,
                            fly_similarity=similarity, scored=teaching_index is not None and index > teaching_index,
                            selected={"fly": select(similarity, 0.5), "strongest": select(level, -127),
                                      "exact": "target" if counts[0] else "abstain"}))
    summary = {}
    for name in ("fly", "strongest", "exact"):
        scored = [r for r in results if r["scored"]]
        summary[name] = dict(target_selections=sum(r["selected"][name]=="target" for r in scored),
                             decoy_selections=sum(r["selected"][name]=="decoy" for r in scored),
                             abstentions=sum(r["selected"][name]=="abstain" for r in scored),
                             ties=sum(r["selected"][name]=="tie" for r in scored))
    return dict(roles=["target","decoy"][:len(enrollments)], window_ms=500, teaching_end_ms=results[teaching_index]["end_ms"] if teaching_index is not None else None,
                threshold=0.5, summary=summary, windows=results)


def main():
    from fly_nose.model import FlyNose, load_variant
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("capture", type=Path)
    parser.add_argument("--target", required=True, type=canonical)
    parser.add_argument("--decoy", type=canonical)
    parser.add_argument("--source", required=True, choices=["virtual-hci", "physical-linux", "physical-xiao", "synthetic"])
    args = parser.parse_args()
    if args.capture.name.endswith(".partial"):
        parser.error("capture is incomplete")
    raw = args.capture.read_bytes()
    result = score_capture([json.loads(row) for row in raw.splitlines()], args.target, args.decoy,
                           FlyNose(load_variant("connectome"), seed=0))
    result.update(source=args.source, sha256=hashlib.sha256(raw).hexdigest())
    print(json.dumps(result, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
