"""Check the hackathon environment works: run with `uv run python smoke_test.py`."""

from pathlib import Path

import numpy as np
import pandas as pd
import torch

ROOT = Path(__file__).parent
DATA = ROOT / "data"

# Torch + accelerator
device = "cuda" if torch.cuda.is_available() else "mps" if torch.backends.mps.is_available() else "cpu"
x = torch.randn(2048, 2048, device=device)
print(f"torch {torch.__version__} on {device}: matmul ok, sum={float((x @ x).sum()):.1f}")

# FlyWire connectome (v783)
conn = pd.read_feather(DATA / "proofread_connections_783.feather")
ids = np.load(DATA / "proofread_root_ids_783.npy")
print(f"connections: {len(conn):,} rows, columns={list(conn.columns)}")
print(f"proofread neurons: {len(ids):,}")

ann = pd.read_csv(DATA / "flywire_neuron_annotations.tsv", sep="\t", low_memory=False)
print(f"annotations: {len(ann):,} neurons; top super_class:")
print(ann["super_class"].value_counts().head(8).to_string())

# Shiu et al. whole-brain LIF model inputs
shiu = pd.read_parquet(ROOT / "external/Drosophila_brain_model/Connectivity_783.parquet")
print(f"Shiu LIF connectivity: {len(shiu):,} edges")

# MuJoCo + flybody fly model
import mujoco

xml = ROOT / "external/flybody/flybody/fruitfly/assets/fruitfly.xml"
model = mujoco.MjModel.from_xml_path(str(xml))
data = mujoco.MjData(model)
for _ in range(100):
    mujoco.mj_step(model, data)
print(f"mujoco {mujoco.__version__}: fly model loaded, {model.nbody} bodies, {model.nu} actuators, stepped 100x")

# flyvis (connectome-constrained fly visual system model)
import flyvis

print(f"flyvis imported from {Path(flyvis.__file__).parent}")

print("\nALL OK")
