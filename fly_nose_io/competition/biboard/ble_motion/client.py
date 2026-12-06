"""Commission one bounded operation on a physically supported Bittle X."""
import argparse
import asyncio
import json
from pathlib import Path
import time
import struct

from ..ble_control import client as radio


PHASE = ("off", "claiming", "rest", "leveling", "qualified", "standing", "ready",
         "waiting_target", "pulse", "done", "fault")
OUTCOME = ("none", "local_interlock", "imu", "power", "heartbeat", "session_timeout",
           "stand_timeout", "complete", "stopped", "radio")
OPS = {"forward": 7, "back": 8, "left": 9, "right": 10, "target-forward": 11}


async def commission(client, key, mode):
    start = time.monotonic()
    last_report = None

    async def status(acceptable):
        nonlocal last_report
        raw = bytes(await client.read_gatt_char(radio.STATUS))
        if len(raw) != 20 or raw[:2] != bytes([1, 7]):
            raise RuntimeError("expected authenticated motion status")
        end, target, decoy, selected, wins, windows, ts, ds = struct.unpack_from("<IHHBBHHH", raw, 4)
        result = {"state": "motion", "motion_phase": raw[2], "motion_outcome": raw[3]}
        if windows:
            result.update(end_ms=end, counts=[target, decoy], selected=radio.SELECTIONS[selected],
                          target_wins=wins, windows=windows, scores=[ts/10000, ds/10000])
        if result != last_report:
            print(json.dumps({"elapsed_s": round(time.monotonic() - start, 3), **result}), flush=True)
            last_report = result
        phase = PHASE[result["motion_phase"]]
        if phase not in acceptable:
            raise RuntimeError(f"unexpected phase {phase}, outcome {OUTCOME[result['motion_outcome']]}")
        return phase

    async def wait_for(expected, pending, seconds):
        deadline = time.monotonic() + seconds
        while time.monotonic() < deadline:
            actual = await status({expected, *pending})
            if actual == expected:
                return
            try:
                await radio.signed_write(client, key, 6)
            except Exception:
                # A heartbeat can race normal terminal entry. Read back once,
                # never retry any motion or ambiguous write.
                if client.is_connected and await status({expected, *pending}) == expected:
                    return
                raise
            await asyncio.sleep(.075)
        raise TimeoutError(f"no {expected} acknowledgement")

    if (await radio.read_status(client))["state"] != "idle":
        raise RuntimeError("start from a fresh idle boot/connection")
    print(json.dumps({"preflight": await radio.read_power(client)}), flush=True)
    try:
        await radio.signed_write(client, key, 3)
        await wait_for("rest", ("claiming",), 1.5)
        await radio.signed_write(client, key, 4)
        await wait_for("qualified", ("leveling",), 6)
        await radio.signed_write(client, key, 5)
        await wait_for("ready", ("standing",), 1)
        if mode == "disconnect-at-stand":
            await client.disconnect()
            return
        if mode == "stand-only":
            return
        await radio.signed_write(client, key, OPS[mode])
        await wait_for("done", ("waiting_target", "pulse"), 14)
        if mode == "target-forward" and last_report.get("target_wins", 0) < 2:
            raise RuntimeError("completed target pulse lacks signed-session classifier evidence")
        if last_report["motion_outcome"] != 7:
            raise RuntimeError(f"motion did not complete its bounded lease: {last_report}")
    finally:
        # Never repeat an uncertain gait write. A distinct stop or loss of link
        # cancels this session. A failed send is surfaced to the bench operator.
        if client.is_connected:
            await radio.signed_write(client, key, 2)
            result = await radio.read_status(client)
            if result["state"] != "idle":
                raise RuntimeError(f"STOP did not release commissioning ownership: {result}")
            print(json.dumps({"after_stop": result}), flush=True)


async def main(args):
    from bleak import BleakClient
    device = await radio.discover(args.address)
    async with BleakClient(device) as client:
        await commission(client, radio.load_key(args.key), args.mode)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=[*OPS, "stand-only", "disconnect-at-stand"])
    parser.add_argument("--key", required=True, type=Path)
    parser.add_argument("--address", required=True)
    asyncio.run(main(parser.parse_args()))
