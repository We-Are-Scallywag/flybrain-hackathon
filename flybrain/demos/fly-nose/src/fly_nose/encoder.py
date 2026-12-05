"""Bluetooth adverts to ORN drive: every token of a device is one odorant hitting 3 glomeruli."""

from __future__ import annotations

import hashlib
from collections.abc import Iterable, Sequence
from dataclasses import dataclass

import numpy as np

GLOMERULI_PER_TOKEN = 3
RSSI_FLOOR_DBM = -100.0
RSSI_SPAN_DB = 50.0


@dataclass(frozen=True)
class Advert:
    tokens: tuple[str, ...]  # e.g. "mfr:004c", "uuid:...", "name:..."
    rssi_dbm: float


def concentration(rssi_dbm: float) -> float:
    return float(np.clip((rssi_dbm - RSSI_FLOOR_DBM) / RSSI_SPAN_DB, 0.0, 1.0))


def token_glomeruli(token: str, n_glomeruli: int) -> tuple[int, ...]:
    """Three distinct glomerulus indices from sha256 (stable across runs and platforms)."""
    if n_glomeruli < GLOMERULI_PER_TOKEN:
        raise ValueError("need at least 3 glomeruli")
    digest = hashlib.sha256(token.encode("utf-8")).digest()
    picked: list[int] = []
    for i in range(0, len(digest) - 1, 2):
        g = int.from_bytes(digest[i : i + 2], "big") % n_glomeruli
        if g not in picked:
            picked.append(g)
        if len(picked) == GLOMERULI_PER_TOKEN:
            return tuple(picked)
    raise RuntimeError("digest exhausted")  # unreachable for sha256 with 3 of >= 3 glomeruli


def glomerulus_drive(adverts: Iterable[Advert], n_glomeruli: int) -> np.ndarray:
    """Per-glomerulus concentration (n_glomeruli,); adverts in the same tick sum."""
    drive = np.zeros(n_glomeruli)
    for adv in adverts:
        c = concentration(adv.rssi_dbm)
        for g in {g for tok in adv.tokens for g in token_glomeruli(tok, n_glomeruli)}:
            drive[g] += c
    return drive


def orn_drive(
    adverts: Sequence[Advert], orn_glomerulus_index: np.ndarray, n_glomeruli: int
) -> np.ndarray:
    """Drive per ORN: each ORN gets its glomerulus's concentration (-1 index = no glomerulus)."""
    g = glomerulus_drive(adverts, n_glomeruli)
    out = np.zeros(len(orn_glomerulus_index))
    ok = orn_glomerulus_index >= 0
    out[ok] = g[orn_glomerulus_index[ok]]
    return out


def orn_drive_lane3(
    adverts: Sequence[Advert],
    orn_glomerulus_index: np.ndarray,
    n_glomeruli: int,
    mode: str,
    rng: np.random.Generator | None = None,
    rssi_sd_db: float = 6.0,
    p_detect: float = 0.7,
) -> np.ndarray:
    """Hill-climb lane 3 encodings (flag-gated; the default path is orn_drive above).

    mode "orn_norm": each ORN gets its glomerulus's concentration / that glomerulus's ORN count,
        so every glomerulus sends the same total drive whatever its 5-66 ORNs.
    mode "orn_noise": every ORN samples its own noisy copy: RSSI + N(0, rssi_sd_db) per ORN and
        per advert, and each token is detected by each ORN independently with p_detect. Pooling
        many ORNs onto one PN can then average the noise.
    """
    ok = orn_glomerulus_index >= 0
    n = len(orn_glomerulus_index)
    if mode == "orn_norm":
        counts = np.bincount(orn_glomerulus_index[ok], minlength=n_glomeruli).astype(float)
        out = orn_drive(adverts, orn_glomerulus_index, n_glomeruli)
        out[ok] /= np.maximum(counts[orn_glomerulus_index[ok]], 1.0)
        return out
    if mode != "orn_noise":
        raise ValueError(mode)
    out = np.zeros(n)
    for adv in adverts:
        noise = rng.normal(0.0, rssi_sd_db, n)
        conc = np.clip((adv.rssi_dbm + noise - RSSI_FLOOR_DBM) / RSSI_SPAN_DB, 0.0, 1.0)
        hit = np.zeros(n, dtype=bool)
        for tok in adv.tokens:
            in_tok = ok & np.isin(orn_glomerulus_index, token_glomeruli(tok, n_glomeruli))
            hit |= in_tok & (rng.random(n) < p_detect)
        out += hit * conc
    return out
