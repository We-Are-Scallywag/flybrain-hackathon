import copy
import unittest
from unittest.mock import AsyncMock, patch

from . import probe

POWER = {
    "rail_mV": 7800,
    "rail_age_ms": 300,
    "stock_low_battery": False,
    "stock_flag_age_ms": 400,
}


def sample(end, target, decoy):
    return {
        "state": "running",
        "reason": "none",
        "window_end_ms": end,
        "selected": "teaching" if end == 1500 else "target",
        "counts": [3 if target is not None else 0, 2 if decoy is not None else 0],
        "scores": [0.6, 0.1],
        "median_rssi_dbm": [target, decoy],
    }


def journal(
    levels=(-73, -58, -73, -73),
    decoys=(-30, -90, -40, -45),
    origin=(2.0, 4.0, 0.15, 174.0),
    run=1,
):
    log = []
    now = 0

    def add(event, station=None, delay=0, **v):
        nonlocal now
        now += delay
        record = {"event": event, "mono_ns": now * 1_000_000, **v}
        if station is not None:
            record["station"] = station
        log.append(record)

    add("trial", trial_no=run, pair="pair")
    add("origin", pose=origin)
    for j in probe.ORDERS[(run - 1) % 4]:
        mark = probe.position(origin, j)
        add("placed", j, delay=5000, pose=mark)
        add("preflight", j, delay=3000, status={"state": "idle"}, power=POWER)
        add("enrolled", j, pair="pair")
        add("sniff_requested", j)
        for i in range(1, 14):
            add("status", j, delay=1500, status=sample(1500 * i, levels[j], decoys[j]))
        add("stopped", j, delay=150, status={"state": "stopped"})
        add("held", j, delay=1000, pose=mark)
    add("center_return", delay=5000, pose=origin)
    return log


class Replay(unittest.TestCase):
    def test_reference_physical_cannot_supply_direction(self):
        s = probe.replay_station(probe.REFERENCE)
        self.assertEqual(
            (
                s["complete_board_windows"],
                s["usable_target_windows"],
                s["missing_scheduled_window_end_ms"],
                s["outcome"],
            ),
            (12, 11, [19500], "abstain"),
        )

    def test_all_cardinal_directions_rotated_frame_all_orders_opposed_decoy(self):
        for direction in range(4):
            for run in range(1, 5):
                levels = [-75.0] * 4
                levels[direction] = -60.0
                for decoys in ((None,) * 4, (-30, -90, -25, -35)):
                    out = probe.assess(journal(levels, decoys, run=run))
                    self.assertEqual(out["body_relative"], probe.NAMES[direction])
                    self.assertAlmostEqual(
                        out["map_yaw_deg"],
                        probe.math.remainder(174 + probe.ANGLES[direction], 360),
                    )
                    self.assertFalse(out["motion_issued"])

    def test_flat_absent_transient_and_teaching_abstain(self):
        for levels in ((None,) * 4, (-74,) * 4):
            self.assertIsNone(probe.assess(journal(levels))["body_relative"])
        log = journal()
        for r in log:
            if (
                r["event"] == "status"
                and r["station"] == 1
                and r["status"]["window_end_ms"] > 10500
            ):
                r["status"]["median_rssi_dbm"][0] = -73
        self.assertIsNone(probe.assess(log)["body_relative"])
        log = journal()
        for r in log:
            if r["event"] == "status":
                r["status"]["selected"] = "teaching"
        self.assertIsNone(probe.assess(log)["body_relative"])

    def test_unseen_window_bad_dwell_bad_clock_journal_abort_and_geometry(self):
        base = journal()
        cases = []
        for event in ("stopped", "center_return", "status"):
            log = copy.deepcopy(base)
            log.pop(next(i for i, r in enumerate(log) if r["event"] == event))
            cases.append(log)
        for event, offset in (("placed", 30), ("held", -25), ("center_return", 40)):
            log = copy.deepcopy(base)
            r = next(r for r in log if r["event"] == event)
            r["pose"] = list(r["pose"])
            r["pose"][3] += offset
            cases.append(log)
        log = copy.deepcopy(base)
        next(r for r in log if r["event"] == "placed")["pose"][0] += 0.15
        cases.append(log)
        log = copy.deepcopy(base)
        next(r for r in log if r["event"] == "held")["pose"][2] += 0.03
        cases.append(log)
        log = copy.deepcopy(base)
        next(r for r in log if r["event"] == "enrolled")["pair"] = "wrong"
        cases.append(log)
        log = copy.deepcopy(base)
        next(r for r in log if r["event"] == "preflight")["power"][
            "stock_low_battery"
        ] = True
        cases.append(log)
        log = copy.deepcopy(base)
        next(r for r in log if r["event"] == "sniff_requested")["mono_ns"] += (
            4_000_000_000
        )
        cases.append(log)
        log = copy.deepcopy(base)
        r = next(r for r in log if r["event"] == "status")
        r["status"]["counts"][0] = 0
        cases.append(log)
        for i, log in enumerate(cases):
            with self.subTest(case=i), self.assertRaises(ValueError):
                probe.assess(log)

    def test_repeated_poll_does_not_add_dwell_and_gaps_never_become_weak(self):
        values = [sample(1500 * i, -60, None) for i in range(1, 14)]
        rows, miss = probe.fixed_windows([val for v in values for val in (v, v)])
        self.assertEqual((len(rows), miss), (12, []))
        rows, miss = probe.fixed_windows(values[:5] + values[6:])
        self.assertEqual(miss, [9000])
        self.assertEqual(rows[4], (None, None))
        edited = copy.deepcopy(values[0])
        edited["counts"][0] += 1
        with self.assertRaises(ValueError):
            probe.fixed_windows([values[0], edited])


class Link(unittest.IsolatedAsyncioTestCase):
    async def check_flow(self, malfunction):
        class Link:
            is_connected = True

        client = Link()
        verbs = []
        log = []
        stage = "idle"
        end = 0

        async def write(c, k, opcode):
            nonlocal stage
            self.assertIs(c, client)
            verbs.append(opcode)
            stage = "running" if opcode == 1 else "stopped"

        async def status(c):
            nonlocal end, malfunction
            if stage != "running":
                return {"state": stage}
            if malfunction == "read" and end > 0:
                malfunction = None
                raise OSError("simulated loss of a GATT read")
            end += 1500
            return sample(end, -68, -77)

        configuration = AsyncMock()
        with (
            patch.object(probe.control, "signed_write", write),
            patch.object(probe.control, "read_status", status),
            patch.object(probe.control, "read_power", AsyncMock(return_value=POWER)),
            patch.object(probe, "configure", configuration),
            patch.object(probe.asyncio, "sleep", AsyncMock()),
        ):
            op = probe.stationary(
                client,
                b"k" * 32,
                "t",
                "d",
                "pair",
                lambda name, **v: log.append(dict(event=name, **v)),
            )
            if malfunction:
                with self.assertRaises(OSError):
                    await op
            else:
                await op
        configuration.assert_awaited_once_with(client, "t", "d", b"k" * 32)
        self.assertEqual(verbs, [1, 2])
        self.assertEqual(log[-1]["status"]["state"], "stopped")
        return log

    async def test_stationary_link_only_starts_and_stops_and_captures_all_slots(self):
        log = await self.check_flow(None)
        self.assertFalse(
            probe.fixed_windows([r["status"] for r in log if r["event"] == "status"])[1]
        )

    async def test_interrupted_read_attempts_and_acknowledges_stop(self):
        await self.check_flow("read")


if __name__ == "__main__":
    unittest.main()
