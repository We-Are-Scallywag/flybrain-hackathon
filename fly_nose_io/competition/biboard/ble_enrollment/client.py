"""Configure this boot's two enrolled sessions over confirmed BLE writes."""
import argparse
import asyncio
import hashlib
import hmac
from pathlib import Path
from uuid import UUID

CHALLENGE = "7656c402-31e1-4a8e-baad-f15b17e00001"
ENROLL = "7656c405-31e1-4a8e-baad-f15b17e00001"


def uuid_bytes(value):
    parsed = UUID(value)
    if str(parsed) != value or not parsed.int:
        raise ValueError("use a nonzero canonical lowercase hyphenated service UUID")
    return parsed.bytes


def frames(target, decoy, key, challenge):
    if len(key) != 32 or len(challenge) != 16:
        raise ValueError("expected a 32-byte installation key and 16-byte board challenge")
    t, d = uuid_bytes(target), uuid_bytes(decoy)
    if t == d:
        raise ValueError("target and decoy must be distinct")
    tag = hmac.digest(key, b"FlyNoseEnroll1" + challenge + t + d, hashlib.sha256)[:16]
    return (b"\x01" + t, b"\x02" + d, b"\x03" + tag)


async def configure(client, target, decoy, key):
    """Use the existing connected BleakClient to configure before arming."""
    nonce = bytes(await client.read_gatt_char(CHALLENGE))
    for frame in frames(target, decoy, key, nonce):
        await client.write_gatt_char(ENROLL, frame, response=True)
    if nonce == bytes(await client.read_gatt_char(CHALLENGE)):
        raise RuntimeError("missing post-commit challenge rotation")


async def main(args):
    from bleak import BleakClient
    from ..ble_control.client import discover, load_key
    key = load_key(args.key)
    frames(args.target, args.decoy, key, bytes(16))  # validate before opening the link
    peripheral = await discover(args.address)
    async with BleakClient(peripheral) as client:
        await configure(client, args.target, args.decoy, key)
    print("Enrollment accepted for the current boot.")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--address", required=True, help="verified control peripheral address or OS identifier")
    p.add_argument("--key", type=Path, required=True)
    p.add_argument("--target", required=True)
    p.add_argument("--decoy", required=True)
    asyncio.run(main(p.parse_args()))
