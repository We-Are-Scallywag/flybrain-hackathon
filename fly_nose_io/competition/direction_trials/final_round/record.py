"""Record an instrumented replay of the archived clear behind-target trial."""

import argparse
import gzip
import hashlib
import json
import math
from pathlib import Path
import sys
import tempfile
from unittest.mock import patch

import mujoco
from ..four_site_firmware import body

HERE = Path(__file__).resolve().parent
ARCHIVE = HERE.parent / "four_site_firmware/results/trials.jsonl.gz"
AUDIT = HERE.parent / "four_site_firmware/results/guest-receipts.jsonl"
SEED = 92102


def record(model, gaits, qemu, guest, output):
    with gzip.open(ARCHIVE, "rt") as fh:
        original = next(
            r
            for r in map(json.loads, fh)
            if r["condition"] == "clear"
            and r["seed"] == SEED
            and r["bearing_deg"] == 180
        )
    receipts = [
        r
        for r in map(json.loads, AUDIT.read_text().splitlines())
        if r["condition"] == "clear" and r["seed"] == SEED
    ]
    assets = body.load(model, gaits)
    rows = []
    dogs = []
    active_round = 0
    park_index = 0
    survey_active = False
    dwell = False
    phase = "warmup"

    def emit(dog, event, **kw):
        rows.append(
            dict(
                type="event",
                event=event,
                t=dog.ticks / 50,
                round=active_round,
                xy=dog.xy.tolist(),
                yaw=dog.yaw,
                **kw,
            )
        )

    def pose(dog, action, kind="pose"):
        latest = dog.radio.latest if dog.radio else None
        rows.append(
            dict(
                type=kind,
                t=dog.ticks / 50,
                qpos=dog.data.qpos.tolist(),
                action=action,
                phase=phase,
                round=active_round,
                recognition=latest[2] if latest else None,
                rssi_half_dbm=latest[1] if latest else None,
            )
        )

    class RecordingDog(body.Dog):
        def __init__(self, *args):
            super().__init__(*args)
            dogs.append(self)
            emit(self, "trial_start")
            pose(self, "stand")

        def step(self, action):
            # Base.step recursively dispatches through self.step for actual transition ticks.
            super().step(action)
            if self.ticks % 25 == 0:
                pose(self, action)
            elif (
                phase in ("chosen_turn", "chosen_step", "chosen_settle")
                and self.ticks % 5 == 0
            ):
                pose(self, action, "pose_detail")

        def park(self, point, yaw):
            nonlocal park_index, dwell, phase
            if dwell:
                emit(self, "dwell_end", side=park_index - 1)
            dwell = False
            side = park_index if park_index < 4 else None
            phase = "return_center" if side is None else "travel_to_dwell"
            emit(
                self, "waypoint_start", side=side, waypoint=point.tolist(), goal_yaw=yaw
            )
            super().park(point, yaw)
            emit(
                self,
                "waypoint_arrival",
                side=side,
                waypoint=point.tolist(),
                goal_yaw=yaw,
            )
            if side is not None:
                phase = "dwell"
                dwell = True
                emit(self, "dwell_start", side=side)
            park_index += 1

        def go(self, point, *args, **kwargs):
            nonlocal phase
            chosen = not survey_active and phase == "chosen_turn"
            if chosen:
                phase = "chosen_step"
                emit(self, "chosen_step_start", waypoint=point.tolist())
            val = super().go(point, *args, **kwargs)
            if chosen:
                emit(self, "chosen_step_end", waypoint=point.tolist())
                phase = "chosen_settle"
            return val

    base_survey = body.survey

    def wrapped_survey(dog, radio, decide, centre, heading, radius):
        nonlocal active_round, park_index, survey_active, dwell, phase
        if active_round:
            emit(dog, "chosen_step_settled")
        active_round += 1
        park_index = 0
        survey_active = True
        dwell = False
        phase = "survey"
        emit(
            dog,
            "survey_start",
            centre=centre.tolist(),
            reference_yaw=heading,
            radius_m=radius,
        )
        answer = base_survey(dog, radio, decide, centre, heading, radius)
        survey_active = False
        phase = "chosen_turn"
        emit(
            dog,
            "chosen_turn_start",
            choice=answer[0],
            goal_yaw=body.wrap(heading + answer[0] * math.pi / 2),
        )
        return answer

    with tempfile.TemporaryDirectory() as temp:
        audit = Path(temp) / "receipts.jsonl"
        cmd = [
            sys.executable,
            str(HERE.parent / "xtensa_emulator/bridge.py"),
            "--qemu",
            str(qemu),
            "--build",
            str(guest),
            "--audit",
            str(audit),
        ]
        with (
            body.decision_service(cmd) as guest_decide,
            patch.object(body, "Dog", RecordingDog),
            patch.object(body, "survey", wrapped_survey),
        ):

            def decide(matrix):
                reply = guest_decide(matrix)
                receipt = json.loads(audit.read_text().splitlines()[-1])
                expected = receipts[active_round - 1]
                if reply != expected["direction"] or any(
                    receipt[k] != expected[k] for k in receipt
                ):
                    raise ValueError(
                        "QEMU UART receipt differs from the archived trial"
                    )
                emit(
                    dogs[0],
                    "choice",
                    choice=reply,
                    direction=body.DIRECTION[reply],
                    guest=receipt,
                )
                return reply

            got = body.trial(assets, decide, SEED, 180, "clear")
    dog = dogs[0]
    if got != original:
        raise ValueError(
            "replayed trial differs from archive, including classifier, joint-root trace or final range"
        )
    emit(dog, "chosen_step_settled")
    emit(dog, "trial_end")
    if dog.ticks % 25:
        pose(dog, "stand")
    times = [r["t"] for r in rows if r["type"] == "pose"]
    if times != [i * 0.5 for i in range(dog.ticks // 25 + 1)] + (
        [dog.ticks / 50] if dog.ticks % 25 else []
    ):
        raise ValueError("missing or repeated sample in nested gait transitions")
    events = [r for r in rows if r["type"] == "event"]
    if (
        sum(r["event"] == "dwell_start" for r in events) != 8
        or sum(r["event"] == "dwell_end" for r in events) != 8
    ):
        raise ValueError("incomplete sampling sequence")
    header = dict(
        type="metadata",
        format_version=1,
        seed=SEED,
        condition="clear",
        bearing_deg=180,
        model_revision=body.ASSET_PIN,
        mujoco_version=mujoco.__version__,
        nq=assets[0].nq,
        sample_period_s=0.5,
        postchoice_detail_period_s=0.1,
        target=got["target"],
        decoy=got["decoy"],
        initial_heading=got["initial_heading"],
        simulated_s=got["simulated_s"],
        final_target_m=got["final_target_m"],
        final_decoy_m=got["final_decoy_m"],
        final_xy=got["final_xy"],
        choices=[r["choice"] for r in got["rounds"]],
        post_step_target_ranges_m=[
            r["post_step_target_range_m"] for r in got["rounds"]
        ],
        model_decisions=got["model_decisions"],
        full_archive_record_matched=True,
        guest_receipts_matched=True,
        qpos_order="MuJoCo MJCF qpos order: free root xyz, quaternion wxyz, nine joint positions in radians.",
        archive_sha256=hashlib.sha256(ARCHIVE.read_bytes()).hexdigest(),
        flash_sha256=receipts[0]["flash_sha256"],
    )
    raw = "".join(
        json.dumps(r, separators=(",", ":"), allow_nan=False) + "\n"
        for r in [header, *rows]
    ).encode()
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_bytes(gzip.compress(raw, compresslevel=9, mtime=0))
    print(
        json.dumps(
            dict(
                **header,
                poses=len(times),
                events=len(events),
                sha256=hashlib.sha256(output.read_bytes()).hexdigest(),
            )
        )
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for arg in ("model", "gaits", "qemu", "guest"):
        p.add_argument(arg, type=Path)
    p.add_argument("--output", type=Path, default=HERE / "assets/behind.jsonl.gz")
    a = p.parse_args()
    record(a.model, a.gaits, a.qemu, a.guest, a.output)
