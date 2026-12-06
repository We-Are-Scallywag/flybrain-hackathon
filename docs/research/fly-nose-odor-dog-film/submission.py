"""Build a separately named, narrated judging cut from the logged experiments."""

import csv
import gzip
import json
import math
import re
import textwrap
from collections import Counter, defaultdict

from make_segment import (
    COMP,
    GOLD,
    GREEN,
    HERE,
    LINE,
    MUTED,
    ROOT,
    WHITE,
    arguments,
    assemble,
    chip,
    gpu,
    holdout,
    label,
    top,
)

DOG = COMP / "odor_dog"
EVIDENCE = ROOT / "fly_nose_io/evidence/xiao-sense"
TEAL = "#80d4e4"
DARK = "#284139"


def profiles():
    world = json.loads((DOG / "results/worlds.json").read_text())["618200"]
    with (COMP / "olfactory_reliability/data/hallem_responses.csv").open() as source:
        reader = csv.DictReader(source)
        channels = reader.fieldnames[3:]
        rows = {row["inchikey"]: row for row in reader}
    profiles = [rows[world["gallery_odor_ids"][world[key]]] for key in ("target_slot", "decoy_slot")]
    assert [row["odor"] for row in profiles] == ["ethyl decanoate", "methanol"] and len(channels) == 23
    values = [[float(row[k]) for k in channels] for row in profiles]
    im, d = top(
        "PUBLISHED RECEPTOR PROFILES    /    SIMULATED REPEAT SAMPLES", "Two chemicals. Two fingerprints."
    )
    label(d, 48, 175, "Processed receptor responses as tabulated by DoOR", 24, MUTED)
    axis_min = min(0, math.floor(min(map(min, values)) / 10) * 10)
    axis_max = math.ceil(max(map(max, values)) / 10) * 10
    for idx, (odor, color) in enumerate(zip(profiles, [GOLD, TEAL])):
        x = 50 + 596 * idx
        label(d, x, 229, odor["odor"].capitalize(), 31, color, "bold")
        label(d, x, 286, f"{axis_max:g}", 15, MUTED, "mono")

        def y(value):
            return 457 - (value - axis_min) / (axis_max - axis_min) * 156

        d.line((x + 40, y(0), x + 543, y(0)), fill=LINE)
        label(d, x, y(0) - 5, "0", 15, MUTED, "mono")
        for i, value in enumerate(values[idx]):
            bx = x + 43 + i * 22
            d.rectangle((bx, min(y(value), y(0)), bx + 13, max(y(value), y(0))), fill=color)
        label(d, x + 39, 473, "DA3", 16, MUTED, "mono")
        label(d, x + 433, 473, "VM5v", 16, MUTED, "mono")
    d.line((49, 516, 1228, 516), fill=LINE)
    label(
        d,
        50,
        535,
        "23 receptor classes  →  4,337 simulated FlyWire olfactory neurons  →  344 projection neurons",
        24,
        WHITE,
    )
    label(
        d,
        50,
        583,
        "Hallem & Carlson, Cell (2006)  ·  Both charts share one scale  ·  Simulation adds a further baseline offset",
        19,
        MUTED,
    )
    return im


def heldout_rows():
    methods = ("connectome", "rewired", "random", "class_mean")
    counts = {m: defaultdict(dict) for m in methods}
    for seed in range(63093, 63099):
        for method in methods:
            path = DOG / "confirm" / str(seed) / (method + ".jsonl.gz")
            with gzip.open(path, "rt") as stream:
                for row in map(json.loads, stream):
                    if row["condition"] != "nominal":
                        continue
                    key = (seed, row["target_station"])
                    group = counts[method][row["episode"]]
                    assert row["method"] == method and key not in group
                    group[key] = (
                        row["cause"] == "recognizer" and row["target_distance_after_standing_m"] <= 0.05
                    )
    for by_ep in counts.values():
        assert len(by_ep) == 40 and all(len(one) == 12 for one in by_ep.values())
    totals = [sum(sum(one.values()) for one in counts[m].values()) for m in methods]
    native = sorted((ep, sum(trials.values())) for ep, trials in counts["connectome"].items())
    assert totals == [468, 25, 37, 480] and sorted(n for _, n in native) == [0] + [12] * 39
    return native, totals


def learned():
    counts, correct = Counter(), Counter()
    path = COMP / "learned_nose/confirm/predictions.csv.gz"
    with gzip.open(path, "rt") as stream:
        for row in csv.DictReader(stream):
            method = row["representation"]
            counts[method] += 1
            correct[method] += row["predicted"] == row["odor"]
    methods = ["flynose_connectome", "mlp_paired@256", "class_mean"]
    assert [counts[m] for m in methods] == [8400] * 3
    assert [correct[m] for m in methods] == [7912, 7258, 8281]
    im, d = top(
        "SEPARATE 12-WAY HOLDOUT    /    ONE TRAINED NEURAL NETWORK",
        "Could a trained network recognize odors?",
    )
    label(
        d,
        49,
        182,
        "55 reserved chemicals  ·  1,200 fresh queries crossed with seven seeds  ·  one reference per odor",
        23,
        MUTED,
    )
    for i, (method, name, color) in enumerate(
        zip(methods, ["Fly wiring", "Trained ReLU network", "Receptor means"], [GREEN, WHITE, GOLD])
    ):
        x = 50 + 400 * i
        d.line((x, 260, x + 351, 260), fill=color, width=3)
        label(d, x, 293, f"{100 * correct[method] / counts[method]:.2f}%", 65, color, "serif")
        label(d, x, 400, name, 28, color, "bold")
    label(
        d,
        49,
        496,
        "The network trained on 35 other chemicals in 256 episodes, with 3,072 labelled pairs.",
        24,
        WHITE,
    )
    label(
        d,
        49,
        565,
        "Native minus trained network: +7.79 percentage points   ·   paired 95% interval +4.02 to +12.17",
        22,
        MUTED,
    )
    return im


def worlds():
    episodes, totals = heldout_rows()
    im, d = top(
        "EMBODIED HOLDOUT    /    STOP WITHIN 5 CM AFTER STANDING",
        "The fly circuit passed 39 of 40 episodes",
    )
    label(
        d,
        49,
        186,
        "Each tile is an independent odor and station episode. Each contained 12 paired placements and calibrations.",
        22,
        MUTED,
    )
    for i, (_, correct) in enumerate(episodes):
        x, y = 50 + i % 20 * 57, 243 + i // 20 * 52
        d.rounded_rectangle((x, y, x + 44, y + 37), radius=5, fill=GREEN if correct else DARK)
        if not correct:
            d.line((x + 12, y + 9, x + 31, y + 28), fill=GOLD, width=3)
            d.line((x + 31, y + 9, x + 12, y + 28), fill=GOLD, width=3)
    label(d, 48, 356, "Green  ·  12 of 12 correct", 23, GREEN)
    label(d, 508, 356, "Cross  ·  timed out in all 12 trials", 23, GOLD)
    d.line((49, 422, 1214, 422), fill=LINE)
    for i, (name, total, c) in enumerate(
        zip(("Fly wiring", "Shuffled", "Random", "Receptor means"), totals, (GREEN, MUTED, MUTED, GOLD))
    ):
        x = 50 + i * 297
        label(d, x, 449, f"{total} / 480", 40, c, "bold")
        label(d, x, 513, name, 24, WHITE)
    label(
        d,
        50,
        580,
        "40 episodes × 2 station orders × 6 seeds for each method   ·   1,920 nominal MuJoCo trajectories",
        20,
        MUTED,
    )
    return im


def pair():
    audit = json.loads((EVIDENCE / "xiao-17-optimized/audit.json").read_text())
    log = EVIDENCE / "xiao-17-optimized/readout.jsonl"
    with log.open() as f:
        windows = [v for ln in f if (v := json.loads(ln).get("device", {})).get("type") == "diagnostic"]
    target = sum(v["counts"][0] for v in windows)
    decoy = sum(v["counts"][1] for v in windows)
    assert (target, decoy, len(windows)) == (0, 542, 65)
    assert all(v["selected"] == "none" and v["intent"] == "stop" for v in windows)
    assert audit["retained_packets_by_role"] == [target, decoy] and audit["usb_drops_at_last"] == 0
    im, d = top("PHYSICAL RADIO    /    OPTIMIZED XIAO SCANNER", "What happened with both phones enrolled?")
    label(d, 50, 186, "Enrollment restored to iPhone 17 Pro Max target and iPhone 16 Pro decoy", 25, MUTED)
    for i, (n, sub, phone, col) in enumerate(
        (
            (target, "target reports", "iPhone 17 Pro Max", GOLD),
            (decoy, "decoy reports", "iPhone 16 Pro", GREEN),
        )
    ):
        x = 51 + i * 595
        d.line((x, 265, x + 485, 265), fill=col, width=3)
        label(d, x, 291, str(n), 86, col, "serif")
        label(d, x, 409, sub, 31, WHITE, "bold")
        label(d, x, 465, phone, 24, MUTED)
    label(
        d,
        50,
        553,
        "65 / 65 windows reported stop. Simultaneous two-phone reception remains open.",
        25,
        WHITE,
    )
    return im


def motor():
    base = COMP / "untethered/evidence"
    observation = json.loads((base / "observations.json").read_text())["battery-floor-circle-3s"]
    with (base / "battery-floor-circle-3s.jsonl").open() as f:
        events = list(map(json.loads, f))
    forward = next(
        r["elapsed_ms"] for r in events if r["event"] == "tx" and bytes.fromhex(r["hex"]) == b"kwkF 3000\n"
    )
    stand = next(
        r["elapsed_ms"]
        for r in events
        if r["event"] == "tx" and r["elapsed_ms"] > forward and bytes.fromhex(r["hex"]) == b"kup\n"
    )
    assert math.isclose(stand - forward, 3003.3) and observation["phone_guided"] is False
    quote = observation["verbatim"]
    assert quote == "Center entered the circle and dog stopped upright"
    im, d = top(
        "PHYSICAL MOTOR TEST    /    OPERATOR-TRIGGERED, BATTERY-POWERED BITTLE X",
        "The dog entered the marked circle",
    )
    label(d, 49, 184, "Wireless command log  ·  independent of the phone and the XIAO", 25, MUTED)
    d.line((68, 281, 1130, 281), fill=LINE, width=4)
    for x, t, k in ((75, "0.000 s", "Forward requested"), (878, "+3.0033 s", "Stand requested")):
        d.ellipse((x - 7, 273, x + 7, 288), fill=GREEN)
        label(d, x - 10, 312, t, 29, GREEN, "mono")
        label(d, x - 10, 354, k, 23, WHITE)
    label(d, 48, 464, "“" + quote + "”", 39, WHITE, "serif")
    label(d, 51, 526, "Direct operator observation  ·  physical stop latency unmeasured", 21, MUTED)
    label(
        d,
        50,
        580,
        "Scallywag / Fly Nose     FlyWire  ·  Hallem & Carlson / DoOR  ·  Neuraffica  ·  Petoi  ·  Bittle MuJoCo  ·  OpenPlan3D",
        18,
        MUTED,
    )
    return im


def submission_captions(line):
    # Keep sentences and short phrases together, including spoken units and negatives.
    captions = []
    for sentence in re.split(r"(?<=[.?!])\s+", line):
        words = sentence.split()
        count = math.ceil(len(sentence) / 86)
        while count > 0:
            desired = len(words) / count
            if count == 1:
                take = len(words)
            else:
                candidates = range(max(1, round(desired) - 3), min(len(words), round(desired) + 4))

                def cost(i, words=words, desired=desired):
                    punctuation = 2 if words[i - 1].endswith((",", ".")) else 0
                    conjunction = (
                        1 if words[i].lower() in ("and", "then", "while", "until", "using", "with") else 0
                    )
                    return abs(i - desired) - punctuation - conjunction

                take = min(candidates, key=cost)
            fragment = " ".join(words[:take])
            captions.append(
                "\n".join(textwrap.wrap(fragment, 47, break_long_words=False, break_on_hyphens=False))
            )
            words = words[take:]
            count -= 1
    return captions


if __name__ == "__main__":
    assemble(
        arguments(),
        script=HERE / "submission-narration.json",
        cards={
            "profiles": profiles,
            "worlds": worlds,
            "holdout": holdout,
            "learned": learned,
            "gpu": gpu,
            "chip": chip,
            "pair": pair,
            "motor": motor,
        },
        captions_name="submission.en.srt",
        chapters_name="submission.chapters.json",
        video_name="fly-nose-odor-dog-submission.mp4",
        limits=(100, 140),
        split_captions=submission_captions,
    )
