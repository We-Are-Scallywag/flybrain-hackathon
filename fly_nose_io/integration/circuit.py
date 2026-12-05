"""Run an installed team circuit on enrolled observation windows, in software."""
import argparse
import json
from pathlib import Path

from fly_nose import controller
from fly_nose.encoder import Advert
from fly_nose.model import FlyNose, load_variant
from fly_nose_io.actuator.mock import MockActuator
from fly_nose_io.replay import windows


ACTIONS = {controller.FORWARD: "forward", controller.TURN_LEFT: "left",
           controller.TURN_RIGHT: "right", controller.HALT: "stop"}


class CircuitPolicy:
    """One receiver session, one model instance, one teaching window."""
    def __init__(self, model, target):
        self.model = model
        self.target = target
        self.taught = False
        self.state = controller.STOP
        self.cast_ticks = self.missing_ticks = 0
        self.approach = 0.0

    def __call__(self, observation):
        if observation["target_id"] != self.target:
            raise ValueError("target changed within circuit session")
        median = observation["median_rssi_dbm"]
        adverts = [] if median is None else [Advert((f"uuid:{self.target}",), median)]
        if not self.taught and adverts:
            self.model.learn(adverts)
            self.taught = bool(self.model.pattern.any())
            self.missing_ticks = 0
            self.approach = self.model.sniff(adverts).approach
            return None
        smell = self.model.sniff(adverts)
        self.missing_ticks = 0 if adverts else self.missing_ticks + 1
        if not self.taught:
            return None
        self.state, self.cast_ticks, gait = controller.next(
            self.state, self.cast_ticks, smell.approach, self.approach, self.missing_ticks
        )
        self.approach = smell.approach
        action = ACTIONS[gait]
        return {"action": action, "duration_ms": 0 if action == "stop" else 250}


def replay(rows, target, decoy, model):
    policy = CircuitPolicy(model, target)
    actuator = MockActuator()
    for seq, obs in enumerate(windows(rows, target, [target, decoy])):
        now = obs["timestamp_ms"]
        status = actuator.update_safety(now, obstacle=obs["obstacle"], stop=obs["stop"],
                                        signal_ok=obs["packet_count"] > 0)
        safety = status["reason"]
        request = policy(obs)
        if request is not None:
            request["seq"] = seq
            status = actuator.command(now, request)
        yield {"observation": obs, "taught": policy.taught, "approach": policy.approach,
               "state": policy.state, "request": request, "safety": safety,
               "motion": status["motion"]}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("capture", type=Path)
    parser.add_argument("--target", required=True)
    parser.add_argument("--decoy", required=True)
    args = parser.parse_args()
    if args.target == args.decoy:
        parser.error("target and decoy must be distinct")
    model = FlyNose(load_variant("connectome"), seed=0)
    with args.capture.open() as stream:
        for row in replay(map(json.loads, stream), args.target, args.decoy, model):
            print(json.dumps(row, allow_nan=False))
