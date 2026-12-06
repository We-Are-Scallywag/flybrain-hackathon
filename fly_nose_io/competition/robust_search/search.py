"""Online source estimation with a time/space-correlated RSS residual."""
import math
import numpy as np

from fly_nose_io.competition.navigation.policies import request

AXIS = np.arange(-30, 31) * .08
CANDIDATES = np.column_stack([a.ravel() for a in np.meshgrid(AXIS, AXIS)])


def prediction(location):
    dsq = np.sum((CANDIDATES - location)**2, axis=1)
    return -10 * np.log10(dsq + .12**2)


def covariance(locations, times, location, timestamp):
    space_sq = np.sum((locations-location)**2, axis=1)
    time_sq = (times-timestamp)**2
    return 2.5**2 * (np.exp(-.5 * space_sq/.2**2) + np.exp(-.5 * time_sq/1.5**2))


class CorrelatedFit:
    def __init__(self):
        self.positions = []
        self.times = []
        self.lower = np.empty((0,0))
        self.white_residuals = []
        self.white_intercept = []
        self.yy = np.zeros(len(CANDIDATES))
        self.xy = np.zeros(len(CANDIDATES))
        self.xx = 0.

    def add(self, pos, seconds, level):
        # One rank-one expansion of the observation covariance Cholesky factor.
        n = len(self.times)
        residual = level - prediction(pos)
        intercept = 1.
        variance = 1. + 2 * 2.5**2
        lower = np.zeros((n+1, n+1))
        if n:
            k = covariance(np.asarray(self.positions), np.asarray(self.times), pos, seconds)
            weights = np.linalg.solve(self.lower, k)
            variance -= weights @ weights
            residual -= weights @ np.asarray(self.white_residuals)
            intercept -= weights @ self.white_intercept
            lower[:n,:n] = self.lower
            lower[n,:n] = weights
        scale = math.sqrt(variance)
        lower[n,n] = scale
        self.lower = lower
        rw = residual / scale
        hw = intercept / scale
        self.yy += rw * rw
        self.xy += hw * rw
        self.xx += hw * hw
        self.white_residuals.append(rw)
        self.white_intercept.append(hw)
        self.positions.append(pos.copy())
        self.times.append(seconds)

    def log_likelihood(self):
        # Profile the same unknown constant transmitter power out of every grid point.
        return -.5 * (self.yy - self.xy**2/self.xx)


class Search:
    def __init__(self, length, scout):
        self.fit = CorrelatedFit()
        self.pos = np.zeros(2)
        self.history = [self.pos.copy()]
        self.last_displacement = None
        self.survey = ["forward"]*length + ["left"]*2 + ["forward"]*length
        self.scout = scout
        self.waypoint = None
        self.moves = 0
        self.taught = False
        self.turns_at_peak = 0

    def choose_waypoint(self, heading):
        logp = self.fit.log_likelihood()
        best = np.argmax(logp)
        target = CANDIDATES[best]
        if not self.scout:
            return target
        # Use the 192 most likely locations for the acquisition calculation.
        idx = np.argpartition(logp, -192)[-192:]
        hypotheses = CANDIDATES[idx]
        prob = np.exp(logp[idx]-logp[best])
        prob /= prob.sum()
        center = prob @ hypotheses
        spread = math.sqrt(prob @ np.sum((hypotheses-center)**2, axis=1))
        history = np.asarray(self.history)
        # Give spatially novel hypotheses a chance when the robot revisits a local maximum.
        if np.linalg.norm(self.pos-target) < .18 and len(history) > 4:
            clearance = np.linalg.norm(hypotheses[:,None,:]-history[None,:,:],axis=2).min(axis=1)
            target = hypotheses[np.argmax(logp[idx] + 5*np.minimum(clearance,.35))]
        if self.moves % 4 or spread < .22:
            return target
        angles = np.linspace(-math.pi*.66, math.pi*.66, 11)
        delta = center-self.pos
        headings = angles + math.atan2(delta[1],delta[0])
        trial = self.pos + .32*np.column_stack((np.cos(headings),np.sin(headings)))
        dist_now = np.linalg.norm(hypotheses-self.pos,axis=1)
        dsq = np.sum((trial[:,None,:]-hypotheses[None,:,:])**2,axis=2)
        progress = (dist_now - np.sqrt(dsq)) @ prob
        predicted_change = -10*np.log10((dsq + .12**2)/(dist_now**2 + .12**2))
        entropy_proxy = np.sqrt(((predicted_change-(predicted_change@prob)[:,None])**2)@prob)
        novelty = np.linalg.norm(trial[:,None,:]-history[None,:,:],axis=2).min(axis=1)
        turn = np.abs(np.arctan2(np.sin(headings-heading),np.cos(headings-heading)))
        utility = progress + .08*np.minimum(entropy_proxy,4) + .6*np.minimum(novelty,.3) - .04*turn
        return trial[np.argmax(utility)]

    def __call__(self, obs):
        if self.last_displacement is not None:
            self.pos += self.last_displacement
            self.history.append(self.pos.copy())
            self.last_displacement = None
        level = obs["median_rssi_dbm"]
        if level is None or not obs["heading_valid"]:
            return request("stop")
        heading = obs["heading_rad"]
        self.fit.add(self.pos, obs["timestamp_ms"]/1000, level)
        if not self.taught:
            self.taught = True
            return None
        duration = 250
        if self.survey:
            action = self.survey.pop(0)
        else:
            if self.waypoint is None:
                self.waypoint = self.choose_waypoint(heading).copy()
            delta = self.waypoint - self.pos
            dist = np.linalg.norm(delta)
            angle = math.remainder(math.atan2(delta[1],delta[0]) - heading, math.tau)
            if dist < .075:
                self.turns_at_peak += 1
                action = "left" if self.turns_at_peak % 2 == 1 else "right"
                self.survey.append("forward")
                self.waypoint = None
            elif abs(angle) > .09:
                action = "left" if angle > 0 else "right"
                duration = max(1, min(250, round(abs(angle)*1000/math.pi)))
            else:
                action = "forward"
                duration = max(1, min(250, round(dist*1000/.6)))
                self.waypoint = None
        if action == "forward":
            self.last_displacement = .6*duration/1000*np.array([math.cos(heading), math.sin(heading)])
            self.moves += 1
        return request(action,duration)
