"""Local-frame search. This module has no simulator import or world/pose input."""
import math
from collections import defaultdict
from functools import lru_cache
from statistics import median

import numpy as np
from fly_nose.interface import FORWARD, LEFT, RIGHT, STOP, action, uuid_token

CELL = .35
STEP = .15 * .5 * .95  # commanded metres using the nominal centre of the slip range
ANGLES = np.arange(16) * (math.tau / 16)
DIRECTIONS = np.column_stack((np.cos(ANGLES), np.sin(ANGLES)))
axis = np.arange(-12, 12.01, .4)
SOURCE_GRID = np.stack(np.meshgrid(axis, axis), axis=-1).reshape(-1, 2)


def wrap(angle):
    return (angle + math.pi) % math.tau - math.pi


@lru_cache(maxsize=4)
def gate_bank(variant, session_id):
    """Actual one-shot learned similarity for each integer teaching/current dBm pair."""
    from fly_nose.encoder import Advert
    from fly_nose.policies import get_nose
    nose = get_nose(variant, 0)
    levels = range(-100, -19)
    odors = [[Advert((uuid_token(session_id),), float(level))] for level in levels]
    result = np.empty((len(levels), len(levels)), dtype=float)
    for i, teaching in enumerate(odors):
        nose.learn(teaching)
        result[i] = [smell.approach for smell in nose.sniff_many(odors)]
    return result


def level(rssi):
    return max(-100, min(-20, round(rssi)))


class Spatial:
    def __init__(self, spacing, novelty, variant, teaching):
        self.spacing = spacing
        self.novelty = novelty
        self.variant = variant
        self.teach = level(median(a.rssi_dbm for a in teaching))
        self.pos = np.zeros(2)
        self.origin_heading = None
        self.prev_heading = 0.
        self.last = STOP
        self.seq = 0
        self.samples = defaultdict(list)
        self.visits = defaultdict(int)
        self.hits = []
        self.waypoint = None
        self.waypoint_ticks = 0
        self.leg = 0
        self.last_receive = None
        self.observed = self.rejected = 0
        self.avoid_side = 1

    def _issue(self, kind, heading):
        result = action(kind, 0 if kind == STOP else 500, self.seq)
        self.seq += 1
        self.prev_heading, self.last = heading, kind
        return result

    def _estimate(self):
        # RSSI variation across locations carries direction. Fit a soft unknown offset
        # for wall loss/transmitter calibration instead of treating one RSSI as range.
        if len(self.samples) < 3:
            return None
        points = np.asarray(list(self.samples)) * CELL
        values = np.asarray([np.mean(v) for v in self.samples.values()])
        delta = SOURCE_GRID[:,None,:] - points[None,:,:]
        d2 = np.maximum(.30**2, np.einsum('ijk,ijk->ij', delta, delta))
        residuals = values[None,:] - (self.teach - 12.0 * np.log10(d2))
        offset = np.clip(.65 * residuals.mean(axis=1), -10, 6)
        errors = residuals - offset[:,None]
        # Huber loss limits the influence of isolated noisy/shadowed cells.
        absolute = np.abs(errors)
        loss = np.where(absolute < 5, errors*errors/10, absolute-2.5).mean(axis=1)
        return SOURCE_GRID[int(np.argmin(loss))]

    def _plan(self, heading):
        self.leg += 1
        self.waypoint_ticks = 0
        if self.leg <= 2:
            # Two noncollinear probes disambiguate the mirror solution of a straight run.
            direction = heading if self.leg == 1 else heading + math.pi/2
            return self.pos + self.spacing * np.array([math.cos(direction),math.sin(direction)])
        goal = self._estimate()
        ends = self.pos + self.spacing * DIRECTIONS
        score = np.zeros(len(ends))
        if goal is not None:
            score += np.linalg.norm(self.pos-goal) - np.linalg.norm(ends-goal,axis=1)
        visits = np.asarray(list(self.visits)) * CELL
        counts = np.minimum(8, np.asarray(list(self.visits.values()))) / 5
        r2 = ((ends[:,None,:] - visits[None,:,:])**2).sum(axis=2)
        heat = np.exp(-r2/(2*.58**2)) @ counts
        score -= self.novelty * np.log1p(heat)
        score += .16 * np.cos(ANGLES-heading)
        if self.hits:
            hit = np.asarray(self.hits) - self.pos
            proj = np.clip(DIRECTIONS @ hit.T, 0, self.spacing)
            cross = hit[None,:,:] - proj[:,:,None] * DIRECTIONS[:,None,:]
            nearest = np.sqrt((cross**2).sum(axis=2)).min(axis=1)
            score -= 3.5 * np.exp(-(nearest/.27)**2)
        return ends[int(np.argmax(score))]

    def act(self, obs):
        if not obs['heading_valid'] or obs['heading_rad'] is None:
            self.waypoint = None
            return self._issue(STOP, self.prev_heading)
        if self.origin_heading is None:
            self.origin_heading = obs['heading_rad']
        heading = wrap(obs['heading_rad'] - self.origin_heading)
        prev_dir = np.array([math.cos(self.prev_heading), math.sin(self.prev_heading)])
        if self.last == FORWARD and not obs['obstacle']:
            self.pos += STEP * prev_dir
        cell = tuple(np.rint(self.pos/CELL).astype(int))
        if self.last == FORWARD or not self.visits:
            self.visits[cell] += 1
        rssi = obs['median_rssi_dbm']
        if rssi is not None and obs['packet_count'] > 0:
            self.observed += 1
            self.last_receive = obs['timestamp_ms']
            current = level(rssi)
            if self.variant and gate_bank(self.variant,obs['target_id'])[self.teach+100,current+100] < .2:
                self.rejected += 1
            else:
                self.samples[cell].append(current)
        if obs['stop'] and self.last != STOP:
            self.waypoint = None
            return self._issue(STOP, heading)
        if obs['obstacle']:
            self.hits.append(self.pos + .18 * prev_dir)
            # Choose a clearance direction from visited space and hit history only.
            side = np.array([-prev_dir[1], prev_dir[0]])
            costs = []
            for sign in (1,-1):
                ahead = self.pos + sign * side * .65
                cost = sum(v*math.exp(-np.sum((np.asarray(k)*CELL-ahead)**2)/.32) for k,v in self.visits.items())
                cost += sum(6*math.exp(-np.sum((h-ahead)**2)/.18) for h in self.hits)
                costs.append(cost)
            sign = self.avoid_side if abs(costs[0]-costs[1])<.01 else (1 if costs[0]<costs[1] else -1)
            self.avoid_side = -sign
            self.waypoint = self.pos + sign * side * .8
            self.waypoint_ticks = 0
            return self._issue(LEFT if sign>0 else RIGHT, heading)
        if self.last_receive is None or obs['timestamp_ms']-self.last_receive > 2000:
            self.waypoint = None
            return self._issue(STOP, heading)
        if (self.waypoint is None or np.linalg.norm(self.waypoint-self.pos)<.16
                or self.waypoint_ticks > 2*self.spacing/STEP+8):
            self.waypoint = self._plan(heading)
        self.waypoint_ticks += 1
        delta = self.waypoint-self.pos
        error = wrap(math.atan2(delta[1],delta[0])-heading)
        kind = (LEFT if error>0 else RIGHT) if abs(error)>math.radians(25) else FORWARD
        return self._issue(kind,heading)
