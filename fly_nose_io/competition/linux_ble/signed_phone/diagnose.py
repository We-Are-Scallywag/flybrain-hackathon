"""Separate non-scan-response advertising, complete scan responses and BlueZ merged callbacks."""

import argparse
import asyncio
import json
import time
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path
from uuid import UUID

from fly_nose_io.competition.linux_ble.capture import open_receiver


def ad_types(payload, wire):
    """Return matching AD types, or None for a malformed AD block."""
    pos = 0
    matched = set()
    while pos < len(payload):
        length = payload[pos]
        if length == 0:
            return sorted(matched) if not any(payload[pos:]) else None
        end = pos + 1 + length
        if end > len(payload):
            return None
        tag = payload[pos + 1]
        if tag in (0x06, 0x07):
            if (length - 1) % 16:
                return None
            if any(payload[i : i + 16] == wire for i in range(pos + 2, end, 16)):
                matched.add(tag)
        pos = end
    return sorted(matched)


def decode(frame, wire):
    """Validate the entire HCI event before exposing any report or identifier."""
    if len(frame) < 5 or frame[:2] != b"\x04\x3e" or frame[3] not in (0x02, 0x0D):
        return [], "other"
    if frame[2] != len(frame) - 3 or frame[4] == 0:
        return [], "malformed"
    ext = frame[3] == 0x0D
    encoding = "extended" if ext else "legacy"
    offset = 5
    rows = []
    for _ in range(frame[4]):
        header = 24 if ext else 9
        if offset + header > len(frame):
            return [], "malformed"
        size = frame[offset + header - 1]
        stop = offset + header + size + (not ext)
        if stop > len(frame):
            return [], "malformed"
        if ext:
            flags = int.from_bytes(frame[offset : offset + 2], "little")
            if flags & ~0x7F or (flags >> 5) & 3:
                channel = "incomplete_or_reserved"
            else:
                channel = "scan_response" if flags & 8 else "non_scan_response"
            level = frame[offset + 13]
        else:
            typ = frame[offset]
            channel = (
                "non_scan_response"
                if typ in (0, 1, 2, 3)
                else "scan_response"
                if typ == 4
                else "incomplete_or_reserved"
            )
            level = frame[stop - 1]
        level = level - 256 if level >= 128 else level
        payload = frame[offset + header : offset + header + size]
        types = (
            ad_types(payload, wire)
            if channel in ("non_scan_response", "scan_response")
            else []
        )
        rows.append((encoding, channel, types, level if -127 <= level <= 20 else None))
        offset = stop
    return (rows, "valid") if offset == len(frame) else ([], "malformed")


def bluez_observation(adv, session):
    if not any(str(value).lower() == session for value in adv.service_uuids):
        return None
    properties = adv.platform_data[1]
    return {
        "kind": "bluez_merged",
        "session_id": session,
        "rssi_dbm": properties.get("RSSI"),
        "explicit_uuid_in_callback": True,
        "services_resolved": properties.get("ServicesResolved"),
        "connected": properties.get("Connected"),
    }


async def capture(session, output):
    import socket
    from importlib.metadata import version

    from bleak import BleakScanner

    duration = 28
    driver = Path("/sys/class/bluetooth/hci0/device/driver").resolve(strict=True).name
    if driver != "btusb":
        raise OSError("expected the physical btusb hci0 receiver")
    counts = Counter()
    first = set()
    wire = UUID(session).bytes[::-1]
    start = None
    loop = asyncio.get_running_loop()
    with output.open("x") as stream:

        def save(data):
            stream.write(json.dumps(data, separators=(",", ":")) + "\n")
            stream.flush()

        def retain(data):
            elapsed = (time.monotonic_ns() - start) // 1_000_000
            if elapsed >= duration * 1000:
                return
            save({"timestamp_ms": elapsed, **data})
            counts["enrolled_" + data["kind"]] += 1
            if data["kind"] not in first:
                first.add(data["kind"])
                print(
                    "First enrolled " + data["kind"] + " at " + str(elapsed) + " ms",
                    flush=True,
                )

        def merged(_device, adv):
            if start is None:
                return
            obs = bluez_observation(adv, session)
            if obs is not None:
                retain(obs)

        scan = BleakScanner(
            detection_callback=merged,
            service_uuids=[session],
            scanning_mode="active",
            bluez={"adapter": "hci0", "filters": {"DuplicateData": True}},
        )
        with open_receiver(0, True) as sock:
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_RCVBUF, 262144)
            async with scan:
                # Discard queued packets from before the declared sample epoch.
                while True:
                    try:
                        sock.recv(65535)
                    except BlockingIOError:
                        break
                start = time.monotonic_ns()
                save(
                    {
                        "kind": "start",
                        "source": "physical-linux",
                        "adapter": "hci0",
                        "driver": driver,
                        "utc": datetime.now(UTC).isoformat(),
                        "duration_ms": duration * 1000,
                        "session_id": session,
                        "bleak": version("bleak"),
                        "dbus_fast": version("dbus-fast"),
                        "bluez_filter": "explicit enrolled UUID, DuplicateData=true",
                    }
                )
                stop = start + duration * 1_000_000_000
                while time.monotonic_ns() < stop:
                    try:
                        frame = await asyncio.wait_for(
                            loop.sock_recv(sock, 8192),
                            max(0.0001, (stop - time.monotonic_ns()) / 1e9),
                        )
                    except TimeoutError:
                        break
                    if not frame:
                        raise OSError("HCI socket closed early")
                    if time.monotonic_ns() >= stop:
                        break
                    rows, state = decode(frame, wire)
                    counts["hci_events_" + state] += 1
                    for encoding, channel, types, level in rows:
                        counts[encoding + "_" + channel] += 1
                        if types is None:
                            counts["malformed_ad_payload"] += 1
                        elif types:
                            retain(
                                {
                                    "kind": "hci_" + channel,
                                    "session_id": session,
                                    "encoding": encoding,
                                    "ad_types": types,
                                    "rssi_dbm": level,
                                }
                            )
                elapsed = (time.monotonic_ns() - start) // 1_000_000
                start = None
        save(
            {
                "kind": "end",
                "elapsed_ms": elapsed,
                "utc": datetime.now(UTC).isoformat(),
                "counts": dict(sorted(counts.items())),
                "enrolled_reports": {
                    kind: counts["enrolled_" + kind]
                    for kind in (
                        "hci_non_scan_response",
                        "hci_scan_response",
                        "bluez_merged",
                    )
                },
            }
        )
        print(dict(sorted(counts.items())), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("session", type=lambda val: str(UUID(val)))
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    asyncio.run(capture(args.session, args.output))
