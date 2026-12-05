"""2D indoor Bluetooth search simulator. Seeded and deterministic: a field fixes the layout,
device positions, path-loss exponent and the shadowing maps; the per-tick packet noise depends
only on (field seed, tick), so every policy meets the same noise at the same tick.

Physics (typical indoor 2.4 GHz BLE; numbers are mid-range of published indoor measurements):
* log-distance path loss, 1 m reference -59 dBm (iPhone advertising at the XIAO), exponent
  2.0-3.0 per field, distance floored at 0.3 m.
* 5-8 dB per interior wall crossed (drywall/door 3-6, brick/concrete more); a doorway is a gap.
* spatially correlated shadowing: sd 4 dB, correlation length about 2 m, one independent map
  per device (random Fourier features, so it is a smooth function of position).
* per-packet fast fading, Gaussian in dB, sd 4-6 dB per field. With shadowing the swing at
  one spot is 5-10 dB, matching the plan's measured-noise target.
* advertising at 10 Hz, 25% of packets lost, packets below -95 dBm (receiver sensitivity)
  never arrive. A 0.5 s window therefore holds about 3.75 packets of a device; empty windows
  happen (median_rssi None) and are common behind walls.
Robot: 15 cm/s forward (with a 0-10% shortfall), in-place turns 90 deg/s (45 deg per 0.5 s
action) with 6 deg sd, walls stop it 10 cm short (obstacle=True, counted).
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np

from .encoder import Advert
from .interface import (
    DECOY_ID, FORWARD, LEFT, MAX_DURATION_MS, RIGHT, STOP, TARGET_ID, device_tokens,
    validate_action,
)

LAYOUTS = ("open", "partial", "office", "two_walls", "venue")
TIME_LIMIT_S = 180.0
SUCCESS_M = 0.5
WINDOW_S = 0.5
ADV_HZ = 10.0
P_LOSS = 0.25
SENSITIVITY_DBM = -95.0
TX_1M = -59.0
SPEED = 0.15  # m/s
TURN_RATE = 90.0  # deg/s
TURN_SD = 6.0
STOP_SHORT_M = 0.10
SHADOW_SD, SHADOW_LEN, N_FEAT = 4.0, 2.0, 24
TARGET_SESSION = TARGET_ID
DECOY_SESSION = DECOY_ID
PASSAGE_DB = 1.5  # doorway/opening crossed (RF still passes, slightly weaker)
OBSTACLE_DB = 1.0  # per furniture edge crossed (2 dB through a piece of furniture)
GRID_M = 0.25
CLEARANCE_M = 0.35  # free cell = at least this far from any wall/furniture edge


@dataclass
class Field:
    layout: str
    seed: int
    size: tuple[float, float]
    walls: np.ndarray  # (M,4) interior walls: block movement, attenuate RF wall_db each
    start: np.ndarray
    start_heading: float  # degrees
    target: np.ndarray
    decoy: np.ndarray
    exponent: float
    wall_db: float
    fast_sd: float
    decoy_tx: float
    passages: np.ndarray = field(default_factory=lambda: np.zeros((0, 4)))  # walkable, PASSAGE_DB
    obst: np.ndarray = field(default_factory=lambda: np.zeros((0, 4)))  # furniture edges
    outline: np.ndarray | None = None  # (B,4) floor outline; None = the size box
    floor: np.ndarray | None = None  # venue: outline polygon (p,2)
    shadow: list = field(default_factory=list)  # per device (k (K,2), phi (K,))

    @property
    def field_id(self) -> str:
        return f"{self.layout}-{self.seed}"

    @property
    def all_walls(self) -> np.ndarray:
        """Every segment that stops the robot."""
        if self.outline is None:
            w, h = self.size
            box = np.array([[0, 0, w, 0], [w, 0, w, h], [w, h, 0, h], [0, h, 0, 0]], float)
        else:
            box = self.outline
        return np.vstack([self.walls, self.obst, box])


def _crossings(p: np.ndarray, q: np.ndarray, walls: np.ndarray) -> np.ndarray:
    """Parameter t in [0,1] along p->q of each wall hit (inf if none), shape (M,)."""
    if len(walls) == 0:
        return np.empty(0)
    d = q - p
    e = walls[:, 2:] - walls[:, :2]
    den = d[0] * e[:, 1] - d[1] * e[:, 0]
    w0 = walls[:, :2] - p
    with np.errstate(divide="ignore", invalid="ignore"):
        t = (w0[:, 0] * e[:, 1] - w0[:, 1] * e[:, 0]) / den
        u = (w0[:, 0] * d[1] - w0[:, 1] * d[0]) / den
    ok = (np.abs(den) > 1e-12) & (t >= 0) & (t <= 1) & (u >= 0) & (u <= 1)
    return np.where(ok, t, np.inf)


def make_field(layout: str, seed: int) -> Field:
    if layout not in LAYOUTS:
        raise ValueError(layout)
    if layout == "venue":
        return _venue_field(seed)
    rng = np.random.default_rng([seed, LAYOUTS.index(layout), 7])
    U = rng.uniform
    if layout == "open":
        size = (7.0, 6.0)
        walls = np.empty((0, 4))
        start = np.array([U(0.8, 2.0), U(0.8, 5.2)])
        target = np.array([U(4.5, 6.2), U(0.8, 5.2)])
        decoy = np.array([U(2.0, 6.2), U(0.8, 5.2)])
    elif layout == "partial":
        size = (8.0, 6.0)
        if rng.random() < 0.5:
            walls = np.array([[4.0, 0.0, 4.0, 4.0]])
        else:
            walls = np.array([[4.0, 2.0, 4.0, 6.0]])
        start = np.array([U(0.8, 3.0), U(0.8, 5.2)])
        target = np.array([U(5.0, 7.2), U(0.8, 5.2)])
        decoy = np.array([U(1.0, 7.2), U(0.8, 5.2)])
    elif layout == "office":
        size = (11.0, 6.0)
        c = U(1.5, 4.5)
        walls = np.array([[6.0, 0.0, 6.0, c - 0.5], [6.0, c + 0.5, 6.0, 6.0]])
        start = np.array([U(0.8, 3.0), U(0.8, 5.2)])
        target = np.array([U(7.0, 10.2), U(0.8, 5.2)])
        decoy = (
            np.array([U(3.0, 5.2), U(0.8, 5.2)])
            if rng.random() < 0.5
            else np.array([U(7.0, 10.2), U(0.8, 5.2)])
        )
    else:  # two_walls: held-out only layout, two staggered partial walls
        size = (9.0, 6.0)
        walls = np.array([[3.0, 0.0, 3.0, 4.0], [6.0, 2.0, 6.0, 6.0]])
        start = np.array([U(0.8, 2.2), U(0.8, 5.2)])
        target = np.array([U(6.8, 8.2), U(0.8, 5.2)])
        decoy = np.array([U(3.5, 8.2), U(0.8, 5.2)])
    # decoy at least 2 m from the target; target at least 3.5 m from start
    for _ in range(100):
        if np.linalg.norm(decoy - target) >= 2.0 and np.linalg.norm(target - start) >= 3.5:
            break
        decoy = np.array([U(0.8, size[0] - 0.8), U(0.8, size[1] - 0.8)])
    f = Field(
        layout, seed, size, walls, start, float(U(0, 360)), target, decoy,
        exponent=float(U(2.0, 3.0)), wall_db=float(U(5.0, 8.0)), fast_sd=float(U(4.0, 6.0)),
        decoy_tx=float(U(-3.0, 3.0)),
    )
    return _finish(f, rng)


def _finish(f: Field, rng) -> Field:
    for _ in range(2):  # target, decoy
        k = rng.normal(0.0, 1.0 / SHADOW_LEN, (N_FEAT, 2))
        f.shadow.append((k, rng.uniform(0, 2 * np.pi, N_FEAT)))
    return f


def mean_rssi(f: Field, dev: int, pos: np.ndarray) -> float:
    """Local-mean RSSI of device 0 (target) or 1 (decoy) at pos: path loss + walls + shadowing."""
    src = f.target if dev == 0 else f.decoy
    d = max(float(np.linalg.norm(pos - src)), 0.3)
    n_walls = int(np.isfinite(_crossings(pos, src, f.walls)).sum())
    extra = PASSAGE_DB * int(np.isfinite(_crossings(pos, src, f.passages)).sum())
    extra += OBSTACLE_DB * int(np.isfinite(_crossings(pos, src, f.obst)).sum())
    k, phi = f.shadow[dev]
    sh = SHADOW_SD * math.sqrt(2.0 / N_FEAT) * float(np.cos(k @ pos + phi).sum())
    tx = TX_1M + (f.decoy_tx if dev else 0.0)
    return tx - 10.0 * f.exponent * math.log10(d) - f.wall_db * n_walls - extra + sh


class Sim:
    """One trial. ``reset()`` then ``step(action)`` until ``done``."""

    def __init__(self, f: Field):
        self.f = f
        self.pos = f.start.copy()
        self.heading = f.start_heading
        self.t = 0.0
        self.tick = 0
        self.path_m = 0.0
        self.collisions = 0
        self.stop_ticks = 0
        self.obstacle = False
        self.last_target_t: float | None = None
        self.track = [self.pos.copy()]
        self.walls_all = f.all_walls
        self.done = False
        self.success = False

    # ---- sensing ------------------------------------------------------------------------
    def _window(self, rng: np.random.Generator, pos: np.ndarray):
        """Packets of both devices in one window at pos: (Advert, device index, time fraction)."""
        n = int(round(WINDOW_S * ADV_HZ))
        out = []
        toks = (device_tokens(TARGET_SESSION), device_tokens(DECOY_SESSION))
        for dev in (0, 1):
            m = mean_rssi(self.f, dev, pos)
            lost = rng.random(n) < P_LOSS
            fade = rng.normal(0.0, self.f.fast_sd, n)
            for i in range(n):
                r = m + fade[i]
                if lost[i] or r < SENSITIVITY_DBM:
                    continue
                out.append((Advert(toks[dev], float(r)), dev, (i + 1) / n))
        return out

    def _observe(self, stop: bool) -> dict:
        """Interface v1 observation (+ the simulator-only ``reports`` extension)."""
        lay = LAYOUTS.index(self.f.layout)
        rng = np.random.default_rng([self.f.seed, lay, self.tick, 1])
        pk = self._window(rng, self.pos)
        tgt = [a.rssi_dbm for a, d, _ in pk if d == 0]
        if tgt:
            last = max(fr for _, d, fr in pk if d == 0)
            self.last_target_t = self.t - WINDOW_S * (1.0 - last)
        age = None if self.last_target_t is None else int(round(1000 * max(0.0, self.t - self.last_target_t)))
        hrng = np.random.default_rng([self.f.seed, lay, self.tick, 3])
        ids = (TARGET_SESSION, DECOY_SESSION)
        return {
            "timestamp_ms": int(round(1000 * self.t)), "window_ms": int(1000 * WINDOW_S),
            "target_id": TARGET_SESSION,
            "median_rssi_dbm": float(np.median(tgt)) if tgt else None,
            "packet_count": len(tgt), "last_packet_age_ms": age,
            "heading_rad": float(math.radians(self.heading + hrng.normal(0, 2.0)) % math.tau),
            "heading_valid": True, "obstacle": self.obstacle, "stop": stop,
            "reports": [{"id": ids[d], "rssi_dbm": a.rssi_dbm} for a, d, _ in pk],
        }

    def learning_adverts(self) -> tuple[Advert, ...]:
        """One window of the target alone at 1 m (the one-shot teaching moment)."""
        toks = device_tokens(TARGET_SESSION)
        for attempt in range(50):
            rng = np.random.default_rng([self.f.seed, LAYOUTS.index(self.f.layout), 10_000 + attempt])
            n = int(round(WINDOW_S * ADV_HZ))
            keep = rng.random(n) >= P_LOSS
            fade = rng.normal(0.0, self.f.fast_sd, n)
            ads = tuple(Advert(toks, float(TX_1M + fade[i])) for i in range(n) if keep[i])
            if ads:
                return ads
        raise RuntimeError("no packets in 50 windows")  # unreachable at 25% loss

    def reset(self) -> dict:
        return self._observe(stop=False)

    # ---- acting -------------------------------------------------------------------------
    def step(self, a: dict) -> dict:
        if self.done:
            raise RuntimeError("trial is over")
        validate_action(a)
        lay = LAYOUTS.index(self.f.layout)
        mrng = np.random.default_rng([self.f.seed, lay, self.tick, 2])
        kind = a["action"]
        dur = WINDOW_S if kind == STOP else a["duration_ms"] / 1000.0  # a stop still lets a window pass
        self.obstacle = False
        if kind == FORWARD:
            dist = SPEED * dur * mrng.uniform(0.9, 1.0)
            rad = math.radians(self.heading)
            q = self.pos + dist * np.array([math.cos(rad), math.sin(rad)])
            t = _crossings(self.pos, q, self.walls_all).min(initial=np.inf)
            if np.isfinite(t):
                dist_ok = max(0.0, t * dist - STOP_SHORT_M)
                q = self.pos + dist_ok * np.array([math.cos(rad), math.sin(rad)])
                dist = dist_ok
                self.obstacle = True
                self.collisions += 1
            self.pos = q
            self.path_m += dist
        elif kind in (LEFT, RIGHT):
            sign = 1.0 if kind == LEFT else -1.0
            self.heading = (self.heading + sign * (TURN_RATE * dur + mrng.normal(0, TURN_SD))) % 360.0
        else:
            self.stop_ticks += 1
        self.t += dur
        self.tick += 1
        self.track.append(self.pos.copy())
        if np.linalg.norm(self.pos - self.f.target) <= SUCCESS_M:
            self.success, self.done = True, True
        elif self.t >= TIME_LIMIT_S:
            self.done = True
        return self._observe(stop=kind == STOP)

    # ---- scoring ------------------------------------------------------------------------
    def result(self) -> dict:
        tr = np.array(self.track)
        dt = np.linalg.norm(tr - self.f.target, axis=1)
        dd = np.linalg.norm(tr - self.f.decoy, axis=1)
        n_last = max(1, int(round(30.0 / 0.5)))
        end_at_decoy = bool(dd[-1] <= SUCCESS_M) and not self.success
        last30_decoy = bool(np.all(dd[-n_last:] < dt[-n_last:])) and self.t >= 30.0
        return dict(
            success=self.success,
            time_s=self.t,
            distance_m=self.path_m,
            wrong_target=(not self.success) and (end_at_decoy or last30_decoy),
            decoy_touched=bool((dd <= SUCCESS_M).any()),
            collisions=self.collisions,
            stop_ticks=self.stop_ticks,
            interventions=0,  # simulated trials need no human; kept for schema parity with robot runs
            final_dist_target=float(dt[-1]),
            final_dist_decoy=float(dd[-1]),
            start_dist_target=float(dt[0]),
        )


# ---- the real venue (Apple RoomPlan scan, read by roomscan.py) ---------------------------------
def _segs(a: np.ndarray) -> np.ndarray:
    """(n,2,2) -> (n,4)."""
    return np.asarray(a, float).reshape(-1, 4)


def _point_in_poly(p: np.ndarray, poly: np.ndarray) -> np.ndarray:
    """Even-odd test for points (n,2) against polygon (m,2)."""
    x, y = p[:, 0], p[:, 1]
    inside = np.zeros(len(p), bool)
    x1, y1 = poly[:, 0], poly[:, 1]
    x2, y2 = np.roll(x1, -1), np.roll(y1, -1)
    for a, b, c, d in zip(x1, y1, x2, y2):
        cond = (b > y) != (d > y)
        with np.errstate(divide="ignore", invalid="ignore"):
            xin = (c - a) * (y - b) / (d - b) + a
        inside ^= cond & (x < xin)
    return inside


def _dist_to_segments(p: np.ndarray, segs: np.ndarray) -> np.ndarray:
    """Min distance from each point (n,2) to any segment (m,4)."""
    a, b = segs[:, :2], segs[:, 2:]
    ab = b - a
    L = np.maximum((ab**2).sum(1), 1e-12)
    out = np.full(len(p), np.inf)
    for i in range(len(segs)):
        t = np.clip(((p - a[i]) @ ab[i]) / L[i], 0, 1)
        out = np.minimum(out, np.linalg.norm(p - (a[i] + t[:, None] * ab[i]), axis=1))
    return out


_VENUE: dict = {}


def venue_grid() -> dict:
    """Layout, free-cell grid (cached): cell centres on GRID_M, free = inside the floor, outside
    furniture, CLEARANCE_M from every wall/furniture edge."""
    if _VENUE:
        return _VENUE
    from . import roomscan

    lay = roomscan.load()
    walls, passages, obst = _segs(lay.walls), _segs(lay.passages), None
    obst = np.vstack([_segs(np.stack([o, np.roll(o, -1, axis=0)], axis=1)) for o in lay.obstacles])
    outline = _segs(np.stack([lay.floor, np.roll(lay.floor, -1, axis=0)], axis=1))
    x0, y0, x1, y1 = lay.bounds
    xs = np.arange(x0, x1, GRID_M) + GRID_M / 2
    ys = np.arange(y0, y1, GRID_M) + GRID_M / 2
    gx, gy = np.meshgrid(xs, ys, indexing="ij")
    pts = np.c_[gx.ravel(), gy.ravel()]
    inside = _point_in_poly(pts, lay.floor)
    in_obst = np.zeros(len(pts), bool)
    for o in lay.obstacles:
        in_obst |= _point_in_poly(pts, o)
    near = np.full(len(pts), np.inf)
    cand = inside & ~in_obst
    near[cand] = _dist_to_segments(pts[cand], np.vstack([walls, obst, outline]))
    free = (cand & (near >= CLEARANCE_M)).reshape(gx.shape)
    _VENUE.update(
        walls=walls, passages=passages, obst=obst, outline=outline, floor=lay.floor,
        sections=lay.sections, xs=xs, ys=ys, free=free,
    )
    return _VENUE


def _bfs(free: np.ndarray, src: tuple[int, int]) -> np.ndarray:
    """Path length in metres over free cells (8-connected), inf where unreachable."""
    from collections import deque

    dist = np.full(free.shape, np.inf)
    dist[src] = 0.0
    q = deque([src])
    steps = [(dx, dy, GRID_M * (1.4142 if dx and dy else 1.0)) for dx in (-1, 0, 1) for dy in (-1, 0, 1) if dx or dy]
    nx, ny = free.shape
    while q:
        i, j = q.popleft()
        for dx, dy, c in steps:
            a, b = i + dx, j + dy
            if 0 <= a < nx and 0 <= b < ny and free[a, b] and dist[a, b] > dist[i, j] + c + 1e-9:
                dist[a, b] = dist[i, j] + c
                q.append((a, b))
    return dist


def _venue_field(seed: int) -> Field:
    """Start near one RoomPlan section centre; target 5-10 m of walking away with no line of sight
    (through a doorway into another area: the PLAN's nearby-office case); decoy elsewhere
    reachable, at least 2 m from the target. All on free cells inside the floor outline."""
    g = venue_grid()
    rng = np.random.default_rng([seed, LAYOUTS.index("venue"), 7])
    free, xs, ys = g["free"], g["xs"], g["ys"]
    cells = np.argwhere(free)
    pos = lambda c: np.array([xs[c[0]], ys[c[1]]])
    for attempt in range(200):
        label, centre = g["sections"][rng.integers(len(g["sections"]))]
        d = np.linalg.norm(np.c_[xs[cells[:, 0]], ys[cells[:, 1]]] - np.array(centre), axis=1)
        near = cells[d < 2.5]
        if len(near) == 0:
            continue
        sc = tuple(near[rng.integers(len(near))])
        dist = _bfs(free, sc)
        sp = pos(sc)
        ring = np.argwhere(np.isfinite(dist) & (dist >= 5.0) & (dist <= 10.0))
        # no line of sight: the straight line crosses at least one wall
        blocked = [
            c for c in ring
            if np.isfinite(_crossings(sp, pos(c), g["walls"])).any()
        ]
        if not blocked:
            continue
        tc = tuple(blocked[rng.integers(len(blocked))])
        tp = pos(tc)
        dec = np.argwhere(np.isfinite(dist) & (dist >= 2.0) & (dist <= 14.0))
        dec = [c for c in dec if np.linalg.norm(pos(c) - tp) >= 2.0]
        if not dec:
            continue
        dp = pos(dec[rng.integers(len(dec))])
        break
    else:
        raise RuntimeError("no venue placement found")
    f = Field(
        "venue", seed, (0.0, 0.0), g["walls"], sp, float(rng.uniform(0, 360)), tp, dp,
        exponent=float(rng.uniform(2.0, 3.0)), wall_db=float(rng.uniform(5.0, 8.0)),
        fast_sd=float(rng.uniform(4.0, 6.0)), decoy_tx=float(rng.uniform(-3.0, 3.0)),
        passages=g["passages"], obst=g["obst"], outline=g["outline"], floor=g["floor"],
    )
    f.section = label
    return _finish(f, rng)
