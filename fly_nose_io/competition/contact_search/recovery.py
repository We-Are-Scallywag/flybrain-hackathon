"""A two-leg collision escape for the frozen local-frame spatial controller."""
import math

import numpy as np
from fly_nose.interface import FORWARD, LEFT, RIGHT, STOP
from ..matched_search.policy import CELL, STEP, Spatial, wrap


class ContactSearch(Spatial):
    def __init__(self, radius, lateral, teaching):
        super().__init__(1.3, .5, None, teaching)
        self.radius = radius
        self.lateral = lateral
        self.escape = []
        self.remembered_avoids = 0
        self.escape_visits = 0

    def _start_escape(self, incoming):
        incoming = np.array([math.cos(incoming), math.sin(incoming)])
        side = np.array([-incoming[1], incoming[0]])
        retreat = self.pos - .35*incoming
        left, right = retreat+self.lateral*side, retreat-self.lateral*side

        def occupied(point):
            past = sum(count*math.exp(-np.sum((np.asarray(cell)*CELL-point)**2)/.40)
                       for cell,count in self.visits.items())
            near = sum(8*math.exp(-np.sum((hit-point)**2)/.30) for hit in self.hits)
            return past+near

        left_cost, right_cost = occupied(left), occupied(right)
        if abs(left_cost-right_cost)<.01:
            # Alternate equal choices on successive escapes; independent of radio and layout.
            lateral = left if self.escape_visits%2==0 else right
        else:
            lateral = left if left_cost<right_cost else right
        self.escape = [retreat,lateral]
        self.escape_visits += 1
        self.waypoint = retreat

    def _near_known_contact(self, heading):
        direction = np.array([math.cos(heading),math.sin(heading)])
        if not self.hits:
            return False
        delta = np.asarray(self.hits)-self.pos
        ahead = delta @ direction > 0
        next_distance = np.linalg.norm(delta - STEP*direction,axis=1)
        return bool(np.any(ahead & (next_distance<self.radius)))

    def act(self, obs):
        incoming = self.prev_heading
        ordinary = super().act(obs)  # applies shared odometry, signal logic and stop override
        if ordinary['action']==STOP:
            self.escape.clear()
            return ordinary
        heading = self.prev_heading
        if obs['obstacle']:
            self._start_escape(incoming)
        elif not self.escape and ordinary['action']==FORWARD and self._near_known_contact(heading):
            self.remembered_avoids += 1
            self._start_escape(heading)
        if not self.escape:
            return ordinary
        while self.escape and np.linalg.norm(self.escape[0]-self.pos) < .13:
            self.escape.pop(0)
        if not self.escape:
            self.waypoint=None
            return ordinary
        self.waypoint = self.escape[0]
        self.waypoint_ticks = 0
        delta = self.waypoint-self.pos
        error = wrap(math.atan2(delta[1],delta[0])-heading)
        if abs(error) > math.radians(25):
            kind = LEFT if error>0 else RIGHT
        elif self.last_receive is None or obs['timestamp_ms']-self.last_receive > 2000:
            kind = STOP
        elif len(self.escape)==1 and self._near_known_contact(heading):
            # Never steer a lateral escape step into the same remembered contact.
            self.remembered_avoids += 1
            self._start_escape(heading)
            kind = LEFT
        else:
            kind = FORWARD
        self.last = kind
        return {'action':kind,'duration_ms':0 if kind==STOP else 500,'seq':ordinary['seq']}
