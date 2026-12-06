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
REASONS = ("none", "ambiguous", "missing", "excessive", "deadline", "budget", "invalid", "near")


def decode_search(page):
    if not page or (page[0], len(page)) not in ((1, 17), (2, 19), (3, 20)):
        raise ValueError("unknown search page version or length")
    version, step, reason, moves, turns, t0, t1, d0, d1, *values = struct.unpack_from("<9B4h", page)
    if step >= len(STEPS) or reason >= len(REASONS) or (version == 1 and reason == 7):
        raise ValueError("unknown search page")
    result = dict(step=STEPS[step], reason=REASONS[reason], issued_moves=moves, tumbles=turns,
                dwell_target_counts=[t0,t1], dwell_decoy_counts=[d0,d1],
                last_target_dBm=[x/2 if x else None for x in values[:2]],
                last_difference_dB=[x/2 for x in values[2:]])
    if version >= 2:
        result["completed_forward_frames"] = struct.unpack_from("<H", page, 17)[0]
    if version == 3:
        result["entry_joint_writes"] = page[19]
    return result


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


async def commission(client, key, *, confirmed_clear=False, supported_bench=False, demo=False, cue=None):
    if (confirmed_clear is True) == (supported_bench is True) or (supported_bench and not demo):
        raise PermissionError("choose an attended clear floor, or a supported bench with demo firmware")
    if (await radio.read_status(client))["state"] != "idle":
        raise RuntimeError("fresh idle receiver required")
    started = time.monotonic()
    setup = "supported_bench" if supported_bench else "attended_clear_open_floor"
    print(json.dumps({"setup": setup, "preflight": await radio.read_power(client)}), flush=True)

    async def search_page():
        return decode_search(bytes(await client.read_gatt_char(SEARCH)))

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
            heartbeat_error = None
            # The receiver only renews its 450 ms lease on opcode 6. Give it
            # priority over optional ATT telemetry and over moving to the next phase.
            if row["phase"] in transient | {expected} and row["phase"] != "done":
                try:
                    await radio.signed_write(client, key, 6)
                except Exception as exc:
                    if not client.is_connected:
                        raise
                    row = await read_phase()
                    if row["phase"] != "done" or expected != "done":
                        heartbeat_error = exc
            if row["phase"] == "fault" or heartbeat_error is not None:
                try:
                    row.update(await search_page())
                except Exception as exc:
                    row["search_read_error"] = str(exc)
            elif row["phase"] in {"rest", "pulse", "done"}:
                row.update(await search_page())
            if row != last:
                print(json.dumps({"elapsed_s":round(time.monotonic()-started,3), **row}),flush=True)
                last = row
            if heartbeat_error is not None:
                raise RuntimeError(f"heartbeat refused: {row}") from heartbeat_error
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
        await radio.signed_write(client,key,14)  # separate authorization for the gait
        row = await wait("done",{"waiting_target","pulse"},18)
        if row["step"] != "done" or row["reason"] not in {"ambiguous","budget","near"}:
            raise RuntimeError(f"unexpected search terminal state: {row}")
        return row
    finally:
        if client.is_connected:
            await radio.signed_write(client,key,2)
            status = await radio.read_status(client)
            final = {"after_stop": status}
            if status["state"] == "idle":
                try:
                    final["final_search"] = await search_page()
                except Exception as exc:
                    final["final_search_error"] = str(exc)
            try:
                final["first_trip"] = decode_trip(await client.read_gatt_char(TRIP),await client.read_gatt_char(IMU))
            except Exception as exc:
                final["trip_read_error"] = str(exc)
            print(json.dumps(final),flush=True)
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
                         supported_bench=args.supported_bench,
                         cue=presentation_cue if args.on_cue else None)


def parse_args(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--address",required=True)
    p.add_argument("--key",type=Path,required=True)
    setup = p.add_mutually_exclusive_group(required=True)
    setup.add_argument("--attended-clear-open-floor", action="store_true")
    setup.add_argument("--supported-bench", action="store_true",
                       help="operator confirms firm belly support, all four feet clear and switch attended")
    p.add_argument("--demo", action="store_true", help="match the first advertisement and prepare sensing during leveling; requires the demo profile")
    p.add_argument("--on-cue", action="store_true", help="pause at stand for Enter in an attended terminal; expires in four seconds")
    args = p.parse_args(argv)
    if args.on_cue and not args.demo:
        p.error("--on-cue requires --demo")
    if args.supported_bench and not args.demo:
        p.error("--supported-bench requires --demo")
    return args


if __name__ == "__main__":
    asyncio.run(main(parse_args()))
