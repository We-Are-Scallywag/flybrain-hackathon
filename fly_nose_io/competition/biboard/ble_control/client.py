"""Read the dog's BLE status or request one stationary sensing session."""
import argparse
import asyncio
import hmac
import json
from pathlib import Path
import struct
import time

SERVICE, STATUS, CHALLENGE, COMMAND, POWER = (
    f"7656c40{i}-31e1-4a8e-baad-f15b17e00001" for i in range(5)
)
STATES = ("idle", "running", "complete", "stopped", "disconnected", "fault", "requested", "motion")
SELECTIONS = ("none", "teaching", "target", "decoy", "tie")
REASONS = ("none", "session_ended", "scan_ended", "expired", "queue_overflow", "window_overrun",
           "radio_init", "self_test", "model_alloc", "enrollment", "scan_start",
           "scan_config", "scan_stopped", "task_alloc", "not_at_full_rest")


def load_key(path):
    path = Path(path)
    if path.is_symlink() or not path.is_file() or path.stat().st_mode & 0o077:
        raise ValueError("expected a private (0600) regular control key file")
    key = path.read_bytes()
    if len(key) != 32:
        raise ValueError("key must contain 32 raw bytes")
    return key


async def discover(address=None, timeout=8.0):
    from bleak import BleakScanner
    devices = await BleakScanner.discover(timeout=timeout, service_uuids=[SERVICE], return_adv=True)
    matches = [dev for dev, adv in devices.values() if SERVICE in {s.lower() for s in adv.service_uuids}
               and (address is None or dev.address.lower() == address.lower())]
    if len(matches) != 1:
        raise RuntimeError(f"Found {len(matches)} matching control services; select the intended device explicitly.")
    return matches[0]


def signed_packet(key, challenge, opcode):
    if len(key) != 32 or len(challenge) != 16 or not 1 <= opcode <= 255:
        raise ValueError("invalid key, challenge or opcode")
    verb = bytes([opcode])
    return verb + hmac.digest(key, b"FlyNoseBLE1" + challenge + verb, "sha256")[:16]


async def signed_write(client, key, opcode):
    challenge = bytes(await client.read_gatt_char(CHALLENGE))
    await client.write_gatt_char(COMMAND, signed_packet(key, challenge, opcode), response=True)


async def read_status(client):
    packet = await client.read_gatt_char(STATUS)
    if len(packet) != 20 or packet[0] != 1:
        raise ValueError("unexpected GATT status version or length")
    _, state, selection, reason, end, tc, dc, ts, ds, tr, dr = struct.unpack("<BBBBIHHHHhh", packet)
    if state >= len(STATES):
        raise ValueError("unknown GATT state")
    info = {"state": STATES[state]}
    if state == 7:
        return dict(info, motion_phase=selection, motion_outcome=reason)
    info["reason"] = REASONS[reason] if reason < len(REASONS) else f"unknown_{reason}"
    if end:
        if selection >= len(SELECTIONS):
            raise ValueError("unknown selection")
        info.update(window_end_ms=end, selected=SELECTIONS[selection], counts=[tc, dc],
                    scores=[ts / 10000, ds / 10000],
                    median_rssi_dbm=[None if v == -32768 else v * .5 for v in (tr, dr)])
    return info


async def read_power(client):
    packet = await client.read_gatt_char(POWER)
    if len(packet) != 12 or packet[0] != 1:
        raise ValueError("unexpected rail packet version or length")
    _, flags, mv, sample_age, flag_age = struct.unpack("<BBHII", packet)
    return {"rail_mV": mv if flags & 1 and mv != 0xffff else None,
            "rail_age_ms": None if sample_age == 0xffffffff else sample_age,
            "stock_low_battery": bool(flags & 2) if flags & 4 else None,
            "stock_flag_age_ms": None if flag_age == 0xffffffff else flag_age}


async def run(args):
    from bleak import BleakClient
    key = load_key(args.key) if args.mode == "sniff" else None
    async with BleakClient(await discover(args.address)) as client:
        print(json.dumps({"status": await read_status(client), "power": await read_power(client)}), flush=True)
        if args.mode == "status":
            return
        await signed_write(client, key, 1)
        prev = None
        try:
            start = time.monotonic()
            while time.monotonic() - start < 70:
                status = await read_status(client)
                if status != prev:
                    print(json.dumps({"host_s": round(time.monotonic() - start, 3), **status}), flush=True)
                    prev = status
                if status["state"] == "complete":
                    return
                if status["state"] not in ("requested", "running"):
                    raise RuntimeError(f"Stopped sensing: {status}")
                await asyncio.sleep(.3)
            raise TimeoutError("no final packet within 70 s")
        finally:
            if client.is_connected:
                status = await read_status(client)
                if status["state"] in ("requested", "running"):
                    await signed_write(client, key, 2)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=["status", "sniff"])
    parser.add_argument("--key", type=Path, help="per-install 32-byte private file")
    parser.add_argument("--address", help="optional specific dog address if more than one control service is present")
    args = parser.parse_args()
    if args.mode == "sniff" and args.key is None:
        parser.error("sniff requires --key")
    asyncio.run(run(args))


if __name__ == "__main__":
    main()
