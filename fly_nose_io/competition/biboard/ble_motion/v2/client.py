"""Commission one optional v2 operation on the supported rig."""

import argparse
import asyncio
import json
from pathlib import Path
import struct
import time

from ...ble_control import client as radio
from ..client import PHASE, OUTCOME, OPS

TURNS = {"left": OPS["left"], "right": OPS["right"]}
MODES = ("soft-stand", "disconnect-at-stand", "target-walk", *TURNS)

TRIP, IMU = (f"7656c40{i}-31e1-4a8e-baad-f15b17e00001" for i in (6, 7))
IMU_FLAGS = (
    "nonfinite",
    "tilt",
    "acceleration",
    "stock_exception",
    "delivery_late",
    "missing",
    "stale",
)
LOCAL_FLAGS = (
    "other_mode",
    "level_active",
    "board_config",
    "no_icm",
    "stock_exception",
    "queue_busy",
    "pending_command",
    "active_token",
    "not_rest",
    "usb_pending",
    "incomplete_rest",
)


def decode_trip(core, imu):
    v, phase, cause, op, clock, adc, rail_age, local, imu_age, beat_age, minimum = (
        struct.unpack("<BBBBI6H", core)
    )
    vi, flags, low, exception, iclock, pitch, roll, gravity, gap, delay, samples = (
        struct.unpack("<BBBbIhh4H", imu)
    )
    if v != 1 or vi != 1 or clock != iclock:
        raise ValueError("invalid or unpaired trip diagnostics")
    if not cause:
        return None

    def value(x):
        return None if x == 65535 else x

    return dict(
        receiver_ms=clock,
        phase=PHASE[phase],
        outcome=OUTCOME[cause],
        gait_opcode=op,
        adc_count=value(adc),
        minimum_adc_count=value(minimum),
        estimated_rail_mV=1900 + (adc * 1000 + 257) // 515 if 0 < adc < 4095 else None,
        rail_age_ms=value(rail_age),
        stock_low_at_guard=bool(low),
        imu_age_ms=value(imu_age),
        heartbeat_age_ms=value(beat_age),
        qualification_samples=samples,
        pitch_deg=None if pitch == -32768 else pitch / 100,
        roll_deg=None if roll == -32768 else roll / 100,
        acceleration_m_s2=None if gravity == 65535 else gravity / 1000,
        stock_imu_exception=exception,
        fifo_update_gap_ms=value(gap),
        callback_delivery_ms=value(delay),
        imu_flags=[k for i, k in enumerate(IMU_FLAGS) if flags & 1 << i],
        local_flags=[k for i, k in enumerate(LOCAL_FLAGS) if local & 1 << i],
    )


async def commission(client, key, mode):
    if mode not in MODES:
        raise ValueError("unknown operation")
    if (await radio.read_status(client))["state"] != "idle":
        raise RuntimeError("expected an idle receiver")
    print(json.dumps({"preflight": await radio.read_power(client)}), flush=True)
    last = None

    async def status():
        nonlocal last
        packet = bytes(await client.read_gatt_char(radio.STATUS))
        if len(packet) != 20 or packet[:2] != bytes([1, 7]) or packet[2] >= len(PHASE):
            raise RuntimeError("invalid commissioning status")
        _, _, phase, cause, end, tc, dc, selected, wins, windows, ts, ds = (
            struct.unpack("<BBBBIHHBBHHH", packet)
        )
        if packet != last:
            print(
                json.dumps(
                    dict(
                        phase=PHASE[phase],
                        outcome=OUTCOME[cause],
                        window_end_ms=end,
                        counts=[tc, dc],
                        selected=radio.SELECTIONS[selected],
                        target_wins=wins,
                        windows=windows,
                        scores=[ts / 10000, ds / 10000],
                    )
                ),
                flush=True,
            )
            last = packet
        return PHASE[phase], cause, wins

    async def wait(expected, pending, timeout):
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            phase, cause, wins = await status()
            if phase == expected:
                return cause, wins
            if phase not in pending:
                raise RuntimeError(f"unexpected {phase} with outcome {OUTCOME[cause]}")
            try:
                await radio.signed_write(client, key, 6)
            except Exception:
                if client.is_connected:
                    phase, cause, wins = await status()
                    if phase == expected:
                        return cause, wins
                raise
            await asyncio.sleep(0.075)
        raise TimeoutError(f"no {expected} acknowledgement")

    try:
        await radio.signed_write(client, key, 3)
        await wait("rest", {"claiming"}, 1.5)
        # Verify the receiver supports this profile while still at full rest.
        decode_trip(await client.read_gatt_char(TRIP), await client.read_gatt_char(IMU))
        await radio.signed_write(client, key, 4)
        await wait("qualified", {"leveling"}, 6)
        await radio.signed_write(client, key, 13)
        await wait("ready", {"standing"}, 4.5)
        if mode == "disconnect-at-stand":
            await client.disconnect()
            return
        if mode in TURNS:
            await radio.signed_write(client, key, TURNS[mode])
            outcome, _ = await wait("done", {"pulse"}, 1.5)
            if outcome != 7:
                raise RuntimeError("turn did not complete its bounded pulse")
        if mode == "target-walk":
            await radio.signed_write(client, key, 12)
            outcome, wins = await wait("done", {"waiting_target", "pulse"}, 18)
            if outcome != 7 or wins < 2:
                raise RuntimeError(
                    "walk completion lacks target selections or lease expiry"
                )
    finally:
        if client.is_connected:
            await radio.signed_write(client, key, 2)
            try:
                trip = decode_trip(
                    await client.read_gatt_char(TRIP), await client.read_gatt_char(IMU)
                )
                print(
                    json.dumps(
                        {
                            "first_trip": trip,
                            "latest_power": await radio.read_power(client),
                        }
                    ),
                    flush=True,
                )
            finally:
                result = await radio.read_status(client)
                if result["state"] != "idle":
                    raise RuntimeError(
                        f"STOP did not return receiver to idle: {result}"
                    )


async def main(args):
    from bleak import BleakClient

    peer = await radio.discover(args.address)
    async with BleakClient(peer) as client:
        await commission(client, radio.load_key(args.key), args.mode)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("mode", choices=MODES)
    p.add_argument("--address", required=True)
    p.add_argument("--key", type=Path, required=True)
    p.add_argument("--attended-supported-rig", action="store_true", required=True)
    asyncio.run(main(p.parse_args()))
