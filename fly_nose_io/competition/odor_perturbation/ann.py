"""Recover the first archived DEV metric-learning network for the odor comparison."""
import hashlib
import os

os.environ.setdefault("CUBLAS_WORKSPACE_CONFIG", ":4096:8")

import numpy as np
import torch

from fly_nose_io.competition.learned_nose import run as original
from fly_nose_io.competition.learned_nose.confirm import train
from fly_nose_io.competition.olfactory_reliability import experiment

SEED = original.SEEDS[0]


def make_encoder():
    """Train once from original DEV inputs and verify the frozen step-256 weights.

    The returned function takes a batch of raw ORN drives and produces the 344
    ReLU outputs. Cosine scoring is performed by the caller on those outputs.
    """
    torch.use_deterministic_algorithms(True)
    torch.backends.cuda.matmul.allow_tf32 = False
    torch.backends.cudnn.allow_tf32 = False
    device = torch.device("cuda", 0)
    channels, ids, rates = experiment.source(experiment.DEV)
    train_indices, _ = original.split(ids)
    pack = original.load_variant("connectome", SEED)
    groups, norn = experiment.input_index(pack, channels)
    episodes = original.episodes(original.TRAIN_STREAM, rates[train_indices], groups, norn)
    archived = original.HERE / "dev"
    expected_inputs = (archived / "train_inputs.sha256").read_text().splitlines()
    if expected_inputs != [f"{episode[5]}  episode-{episode[0]}" for episode in episodes]:
        raise RuntimeError("DEV training inputs differ from the archive")
    snapshots, _ = train(SEED, episodes, device, permuted=False)
    weights = snapshots[original.PRIMARY]
    records = (archived / "checkpoints.sha256").read_text().splitlines()
    hashes = {name: digest for digest, name in (record.split() for record in records)}
    digest = hashlib.sha256(weights.numpy().tobytes()).hexdigest()
    if digest != hashes[f"mlp_paired@{original.PRIMARY}/{SEED}"]:
        raise RuntimeError(f"DEV checkpoint differs from the archive: {digest}")
    weights = weights.to(device)

    @torch.inference_mode()
    def encode(x):
        x = np.asarray(x, dtype=np.float32)
        if x.ndim != 2 or x.shape[1] != norn:
            raise ValueError(f"expected (samples, {norn}) ORN drives")
        return torch.relu(torch.from_numpy(np.ascontiguousarray(x)).to(device) @ weights.T).cpu().numpy()

    return encode
