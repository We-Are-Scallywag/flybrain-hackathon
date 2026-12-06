"""Read-only conformance checks against saved raw trajectories; only stdlib is required."""

import csv
import gzip
import json
import math
import unittest
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent
RESULTS = ROOT / "results"
METHODS = ("connectome", "rewired", "random", "class_mean")


class SavedRollouts(unittest.TestCase):
    directory = RESULTS
    networks = (61086,)
    first_episode = 618200
    episode_count = 24
    pool = "dev"
    file_by_network = False

    @classmethod
    def setUpClass(cls):
        cls.worlds = json.loads((cls.directory / "worlds.json").read_text())
        summary = json.loads((cls.directory / "summary.json").read_text())
        cls.summaries = (
            summary["methods"] if cls.file_by_network else summary["results"]
        )
        cls.traces = {}
        for network in cls.networks:
            directory = (
                cls.directory / str(network) if cls.file_by_network else cls.directory
            )
            for method in METHODS:
                with gzip.open(directory / (method + ".jsonl.gz"), "rt") as source:
                    for row in map(json.loads, source):
                        key = (
                            method,
                            row["episode"],
                            row["target_station"],
                            row["condition"],
                            network,
                        )
                        if key in cls.traces:
                            raise ValueError(key)
                        cls.traces[key] = row

    def test_geometry_scoring_from_actual_terminal_native_free_body(self):
        counts = {method: Counter() for method in METHODS}
        for (method, ep, target, condition, network), r in self.traces.items():
            qpos = r["final_qpos"]
            self.assertEqual(len(qpos), 16)
            ox, oy, angle = r["map_registration"]["native_settled_xyyaw"]
            projected = [
                (qpos[0] - ox) * math.cos(angle) + (qpos[1] - oy) * math.sin(angle),
                7 - (qpos[0] - ox) * math.sin(angle) + (qpos[1] - oy) * math.cos(angle),
            ]
            self.assertLess(math.dist(projected, r["final_pose"][:2]), 1e-10)
            centers = self.worlds[str(ep)]["centers"]
            distances = [math.dist(projected, c) for c in centers]
            if r["cause"] == "recognizer":
                expected = (
                    "correct_target_stop"
                    if distances[target] <= 0.05
                    else "wrong_decoy_stop"
                    if distances[1 - target] <= 0.05
                    else "off_station_stop"
                )
                self.assertEqual(r["commands"][-1]["request"]["action"], "stop")
            else:
                expected = {
                    "health_loss": "sensor_offline",
                    "deadline": "timeout",
                    "obstacle": "obstacle",
                }[r["cause"]]
            self.assertEqual(r["outcome"], expected)
            if condition == "nominal":
                counts[method][expected] += 1
            self.assertEqual(r["solid_contact_samples"], 0)
        for method in METHODS:
            self.assertEqual(dict(counts[method]), self.summaries[method]["counts"])
        self.assertEqual(
            len(self.traces),
            len(METHODS) * len(self.networks) * (2 * self.episode_count + 2),
        )
        for network in self.networks:
            for method in METHODS:
                for ep in range(
                    self.first_episode, self.first_episode + self.episode_count
                ):
                    for target in (0, 1):
                        self.assertIn(
                            (method, ep, target, "nominal", network), self.traces
                        )
                for extra in ("offline", "no_emission"):
                    self.assertIn(
                        (method, self.first_episode, 1, extra, network), self.traces
                    )

    def test_station_sensor_first_entry_and_hidden_odor_bindings_are_paired(self):
        with (
            ROOT.parent / "olfactory_reliability/data/hallem_responses.csv"
        ).open() as source:
            eligible_ids = {
                row["inchikey"]
                for row in csv.DictReader(source)
                if row["pool"] == self.pool
            }
        for (method, ep, target, condition, network), r in self.traces.items():
            scene = self.worlds[str(ep)]
            centers = scene["centers"]
            arrival = {}
            self.assertEqual(len(set(scene["gallery_odor_ids"])), 12)
            self.assertTrue(set(scene["gallery_odor_ids"]) <= eligible_ids)
            self.assertNotEqual(scene["target_slot"], scene["decoy_slot"])
            for t, x, y, *_ in r["sensor_ticks_20ms"]:
                for j, center in enumerate(centers):
                    if math.hypot(x - center[0], y - center[1]) <= 0.025:
                        arrival.setdefault(j, t)
            self.assertEqual(
                [(j, t) for j, t in arrival.items()],
                [(e["entry_station"], e["t"]) for e in r["events"]],
            )
            for event in r["events"]:
                if condition == "no_emission":
                    self.assertFalse(event["emitted"])
                    self.assertNotIn("scores", event)
                    continue
                slot = (
                    scene["target_slot"]
                    if event["entry_station"] == target
                    else scene["decoy_slot"]
                )
                self.assertEqual(
                    event["drive_sha256"], scene["query_sha256_by_slot"][str(slot)]
                )
                self.assertEqual(len(event["scores"]), 12)
                self.assertEqual(
                    max(event["scores"]), event["scores"][event["selected_slot"]]
                )
                expected = (
                    "stop"
                    if event["selected_slot"] == scene["target_slot"]
                    else "continue"
                )
                self.assertEqual(event["request"], expected)
                if expected == "stop":
                    self.assertEqual(r["cause"], "recognizer")
                    self.assertEqual(event["t"], r["cutoff_ms"])

    def test_bounded_motion_and_two_meanings_of_silence(self):
        for (method, ep, target, condition, network), r in self.traces.items():
            commands = r["commands"]
            self.assertEqual(
                [c["request"]["seq"] for c in commands], list(range(len(commands)))
            )
            for c in commands:
                if c["request"]["action"] == "forward":
                    self.assertEqual(c["deadline_ms"], c["t"] + 250)
                    self.assertEqual(c["request"]["duration_ms"], 250)
                    self.assertEqual(c["accepted_motion"], "forward")
                else:
                    self.assertEqual(c["request"]["action"], "stop")
                    self.assertEqual(c["request"]["duration_ms"], 0)
                    self.assertEqual(c["accepted_motion"], "stop")
            if condition == "offline":
                self.assertEqual((r["cutoff_ms"], commands, r["events"]), (0, [], []))
                self.assertLess(math.dist(r["final_pose"][:2], [0, 7]), 1e-5)
            if condition == "no_emission":
                self.assertEqual(r["visited_stations"], [0, 1])
                self.assertEqual(r["cutoff_ms"], 9500)
                self.assertGreater(
                    r["final_pose"][0],
                    max(c[0] for c in self.worlds[str(ep)]["centers"]) + 0.05,
                )
            if ep == self.first_episode:
                q = r["qpos_trace"]
                self.assertEqual(
                    [p[0] for p in q], list(range(0, r["cutoff_ms"] + 1001, 20))
                )
                self.assertTrue(all(len(p) == 21 for p in q))
                self.assertEqual(q[-1][5:], r["final_qpos"])
            else:
                self.assertFalse(r["qpos_trace"])

    def test_controller_surface_never_accepts_station_or_truth(self):
        import ast

        file = ast.parse((ROOT / "recognition.py").read_text())
        recognizer = next(
            node
            for node in file.body
            if isinstance(node, ast.ClassDef) and node.name == "Recognizer"
        )
        calls = {
            node.name: [arg.arg for arg in node.args.args]
            for node in recognizer.body
            if isinstance(node, ast.FunctionDef)
        }
        self.assertEqual(calls["sniff"], ["self", "drive", "tie_order"])
        self.assertEqual(calls["enroll"], ["self", "reference_drives", "target_slot"])
        self.assertEqual(calls["encode"], ["self", "drive_rows"])


class SavedConfirmation(SavedRollouts):
    directory = ROOT / "confirm"
    networks = range(63093, 63099)
    first_episode = 639300
    episode_count = 40
    pool = "reserved"
    file_by_network = True


if __name__ == "__main__":
    unittest.main()
