"""The motion policy has no world, time, experiment label or geometry argument."""

import hashlib

import numpy as np
from fly_nose.model import FlyNose, load_variant

from fly_nose_io.competition.olfactory_reliability.experiment import input_index

NETWORK_SEED = 61086
METHODS = ("connectome", "rewired", "random", "class_mean")


def digest(array):
    return hashlib.sha256(np.ascontiguousarray(array).tobytes()).hexdigest()


def normalize(rows):
    vectors = np.asarray(rows, dtype=np.float64)
    lengths = np.linalg.norm(vectors, axis=1, keepdims=True)
    return np.divide(vectors, lengths, out=np.zeros_like(vectors), where=lengths > 0)


class Recognizer:
    def __init__(self, method, channels, network_seed=NETWORK_SEED):
        if method not in METHODS:
            raise ValueError(method)
        pack = load_variant(
            "connectome" if method == "class_mean" else method, network_seed
        )
        self.network = None if method == "class_mean" else FlyNose(pack, network_seed)
        self.groups, _ = input_index(pack, channels)

    def encode(self, drive_rows):
        if self.network is None:
            return np.column_stack(
                [drive_rows[:, indices].mean(axis=1) for indices in self.groups]
            )
        rates, _ = self.network._run(drive_rows.T)
        return rates[self.network.idx["PN"]].T

    def enroll(self, reference_drives, target_slot):
        self.templates = normalize(self.encode(reference_drives))
        self.target_slot = target_slot

    def sniff(self, drive, tie_order):
        encoded = self.encode(drive[None, :])
        scores = (normalize(encoded) @ self.templates.T).ravel()
        slot = int(tie_order[scores[tie_order].argmax()])
        return {
            "selected_slot": slot,
            "target_slot": self.target_slot,
            "scores": scores.tolist(),
            "drive_sha256": digest(drive),
            "representation_sha256": digest(encoded),
            "request": "stop" if slot == self.target_slot else "continue",
        }
