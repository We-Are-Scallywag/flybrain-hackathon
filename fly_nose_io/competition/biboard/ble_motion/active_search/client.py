"""Request one supervised active search from the onboard experimental profile."""
import argparse
import asyncio
import json
import struct
import sys
import time
from pathlib import Path

from ...ble_control import client as radio
from ..client import PHASE, OUTCOME
from ..v2.client import TRIP, IMU, decode_trip

SEARCH = "7656c408-31e1-4a8e-baad-f15b17e00001"
STEPS = ("idle", "dwell", "forward", "left", "right", "restore", "done", "failed")
REASONS = ("none", "ambiguous", "missing", "excessive", "deadline", "budget", "invalid")


def decode_search(page):
    version, step, reason, moves, turns, t0, t1, d0, d1, *values = struct.unpack("<9B4h",page)
    if version != 1 or step >= len(STEPS) or reason >= len(REASONS):
        raise ValueError("unknown search page")
    return dict(step=STEPS[step], reason=REASONS[reason], issued_moves=moves, tumbles=turns,
                dwell_target_counts=[t0,t1], dwell_decoy_counts=[d0,d1],
                last_target_dBm=[x/2 if x else None for x in values[:2]],
                last_difference_dB=[x/2 for x in values[2:]])


async def presentation_cue(keep_ready):
    if not sys.stdin.isatty():
        raise RuntimeError("the presentation cue needs an attended terminal")
    loop = asyncio.get_running_loop()
    cue = loop.create_future()
    def entered():
        if not cue.done():
            cue.set_result(sys.stdin.readline() == "\n")
    print("Standing. Press Enter now to begin the search.", flush=True)
    loop.add_reader(sys.stdin.fileno(), entered)
    try:
        async with asyncio.timeout(4):
            while not cue.done():
                await keep_ready()
                await asyncio.wait({cue}, timeout=.05)
        if not cue.result():
            raise RuntimeError("search cue cancelled")
    finally:
        loop.remove_reader(sys.stdin.fileno())


async def commission(client, key, *, confirmed_clear, demo=False, cue=None):
    if confirmed_clear is not True:
        raise PermissionError("requires an attended, independently cleared space")
    if (await radio.read_status(client))["state"] != "idle":
        raise RuntimeError("fresh idle receiver required")
    started = time.monotonic()
    print(json.dumps({"preflight": await radio.read_power(client)}), flush=True)

    async def read_phase():
        raw = await client.read_gatt_char(radio.STATUS)
        if len(raw) != 20 or bytes(raw[:2]) != bytes((1,7)):
            raise RuntimeError("receiver does not own the authenticated motion session")
        _, _, phase, why, end, tc, dc, selection, wins, windows, ts, ds = struct.unpack("<4BI2H2B3H",raw)
        return dict(phase=PHASE[phase], outcome=OUTCOME[why], window_end_ms=end,
                    target_count=tc, decoy_count=dc, role=radio.SELECTIONS[selection],
                    target_wins=wins, windows=windows, scores=[ts/10000,ds/10000])

    async def wait(expected, transient, timeout):
        deadline = time.monotonic()+timeout
        last = None
        while time.monotonic() < deadline:
            row = await read_phase()
            # The receiver only renews its 450 ms lease on opcode 6. Give it
            # priority over optional ATT telemetry and over moving to the next phase.
            if row["phase"] in transient | {expected} and row["phase"] != "done":
                try:
                    await radio.signed_write(client, key, 6)
                except Exception:
                    if not client.is_connected:
                        raise
                    row = await read_phase()
                    if row["phase"] != "done" or expected != "done":
                        raise RuntimeError(f"heartbeat refused: {row}")
            if row["phase"] in {"rest", "pulse", "done", "fault"}:
                row.update(decode_search(bytes(await client.read_gatt_char(SEARCH))))
            if row != last:
                print(json.dumps({"elapsed_s":round(time.monotonic()-started,3), **row}),flush=True)
                last = row
            if row["phase"] == expected:
                return row
            if row["phase"] not in transient:
                raise RuntimeError(f"receiver stopped: {row}")
            await asyncio.sleep(.01)
        raise TimeoutError(f"no {expected} response")

    try:
        await radio.signed_write(client,key,3)
        # Read the authenticated search-specific page before requesting any posture.
        await wait("rest",{"claiming"},2)
        await radio.signed_write(client,key,15 if demo else 4)
        await wait("qualified",{"leveling"},6)
        await radio.signed_write(client,key,13)
        await wait("ready",{"standing"},4.5)
        if cue is not None:
            await cue(lambda: wait("ready", set(), 1))
        await radio.signed_write(client,key,14)  # separate open-floor search authorization
        row = await wait("done",{"waiting_target","pulse"},18)
        if row["step"] != "done" or row["reason"] not in {"ambiguous","budget"}:
            raise RuntimeError(f"unexpected search terminal state: {row}")
        return row
    finally:
        if client.is_connected:
            await radio.signed_write(client,key,2)
            trip = decode_trip(await client.read_gatt_char(TRIP),await client.read_gatt_char(IMU))
            status = await radio.read_status(client)
            print(json.dumps({"first_trip":trip,"after_stop":status}),flush=True)
            if status["state"] != "idle":
                raise RuntimeError("receiver did not acknowledge idle")


async def main(args):
    from bleak import BleakClient
    key = radio.load_key(args.key)
    if args.demo:
        from bleak import BleakScanner
        dog = await BleakScanner.find_device_by_filter(
            lambda device, adv: device.address.lower() == args.address.lower()
            and radio.SERVICE in adv.service_uuids,
            timeout=8, service_uuids=[radio.SERVICE])
        if dog is None:
            raise RuntimeError("enrolled Bittle control service unavailable")
    else:
        dog = await radio.discover(args.address)
    async with BleakClient(dog) as client:
        await commission(client,key,confirmed_clear=args.attended_clear_open_floor, demo=args.demo,
                         cue=presentation_cue if args.on_cue else None)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--address",required=True)
    p.add_argument("--key",type=Path,required=True)
    p.add_argument("--attended-clear-open-floor",action="store_true",required=True)
    p.add_argument("--demo", action="store_true", help="match the first advertisement and prepare sensing during leveling; requires the demo profile")
    p.add_argument("--on-cue", action="store_true", help="pause at stand for Enter in an attended terminal; expires in four seconds")
    args = p.parse_args()
    if args.on_cue and not args.demo:
        p.error("--on-cue requires --demo")
    asyncio.run(main(args))
