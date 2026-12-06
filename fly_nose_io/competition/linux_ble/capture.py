"""Capture only enrolled primary BLE service advertisements on a Linux receiver."""
import argparse
import asyncio
import json
import os
from contextlib import suppress
from pathlib import Path
import socket
import struct
import subprocess
import time
from uuid import UUID

from fly_nose_io.replay import canonical

# A Linux HCI socket silently masks LE Meta Events for an unprivileged process.
# The optional helper opens a filtered socket and exits; no project or third-party
# Python code is imported as root. The main process owns discovery and decoding.
FILTER_HELPER = """
import array, socket, struct, sys
s = socket.socket(socket.AF_BLUETOOTH, socket.SOCK_RAW, socket.BTPROTO_HCI)
s.bind((int(sys.argv[1]),))
mask = struct.pack('=IIIHxx', 1 << 4, 0, 1 << 30, 0)
s.setsockopt(socket.SOL_HCI, socket.HCI_FILTER, mask)
if s.getsockopt(socket.SOL_HCI, socket.HCI_FILTER, 16) != mask:
    sys.exit('Linux denied the LE event filter; use --sudo-filter if authorized.')
channel = socket.socket(fileno=1)
channel.sendmsg([b'F'], [(socket.SOL_SOCKET, socket.SCM_RIGHTS, array.array('i', [s.fileno()]))])
"""


def open_receiver(adapter, sudo_filter):
    # The accepted descriptor belongs to the requested local controller.
    command = ["/usr/bin/python3", "-I", "-S", "-c", FILTER_HELPER, str(adapter)]
    if sudo_filter:
        command = ["sudo", "-n", *command]
    reader, writer = socket.socketpair()
    with reader, writer:
        with subprocess.Popen(command, stdout=writer, stderr=subprocess.PIPE) as helper:
            writer.close()
            _, messages, _, _ = reader.recvmsg(1, socket.CMSG_SPACE(4), socket.MSG_CMSG_CLOEXEC)
            _, error = helper.communicate()
            if helper.returncode or len(messages) != 1:
                raise OSError(error.decode().strip() or "did not receive an HCI socket")
            level, kind, data = messages[0]
            if (level, kind) != (socket.SOL_SOCKET, socket.SCM_RIGHTS):
                raise OSError("expected a local HCI descriptor")
            receiver = socket.socket(fileno=struct.unpack("i", data)[0])
            receiver.setblocking(False)
            return receiver


def enrolled(payload, selectors):
    found = set()
    offset = 0
    while offset < len(payload):
        length = payload[offset]
        if length == 0:
            break
        end = offset + length + 1
        if end > len(payload):
            return None
        if payload[offset + 1] in (6, 7):
            if (length - 1) % 16:
                return None
            for i in range(offset + 2, end, 16):
                service = selectors.get(payload[i:i + 16])
                if service:
                    found.add(service)
        offset = end
    return next(iter(found)) if len(found) == 1 else None


def reports(event, selectors):
    """Return only UUID/RSSI. Discard partial events, fragmented data and scan responses."""
    if (len(event) < 5 or event[:2] != b'\x04\x3e' or event[2] != len(event) - 3
            or event[3] not in (0x02, 0x0d)):
        return []
    extended = event[3] == 0x0d
    rows = []
    start = 5
    for _ in range(event[4]):
        header = 24 if extended else 9
        if start + header > len(event):
            return []
        size = event[start + header - 1]
        end = start + header + size + (0 if extended else 1)
        if end > len(event):
            return []
        if extended:
            flags = int.from_bytes(event[start:start + 2], "little")
            primary = not flags & 0x68  # Complete advertising data, independent of legacy flag.
            rssi = event[start + 13]
        else:
            primary = event[start] in (0, 1, 2, 3)
            rssi = event[end - 1]
        rssi = rssi - 256 if rssi >= 128 else rssi
        if primary and -127 <= rssi <= 20:
            service = enrolled(event[start + header:start + header + size], selectors)
            if service:
                rows.append((service, rssi))
        start = end
    return rows if start == len(event) else []


async def capture(adapter, ids, duration, out, sudo_filter, *, on_row=None):
    from dbus_fast import BusType, Message, MessageType, Variant
    from dbus_fast.aio import MessageBus

    path = f"/org/bluez/hci{adapter}"
    bus = await MessageBus(bus_type=BusType.SYSTEM).connect()
    async def call(interface, member, signature="", body=None):
        reply = await asyncio.wait_for(bus.call(Message(destination="org.bluez", path=path,
            interface=interface, member=member, signature=signature, body=body or [])), 5)
        if reply.message_type == MessageType.ERROR:
            raise OSError(f"{member}: {reply.error_name}")
        return reply.body

    async def check_adapter():
        props, = await call("org.freedesktop.DBus.Properties", "GetAll", "s", ["org.bluez.Adapter1"])
        if not props["Powered"].value or not props["Discovering"].value:
            raise OSError("adapter stopped discovery")

    selectors = {UUID(service).bytes[::-1]: service for service in ids}
    def write(row):
        out.write(json.dumps(row, separators=(",", ":")) + "\n")
        if on_row is not None:
            on_row(row)

    adapter_api = "org.bluez.Adapter1"
    started = False
    try:
        await call(adapter_api, "SetDiscoveryFilter", "a{sv}", [{
            "Transport": Variant("s", "le"), "UUIDs": Variant("as", ids),
            "DuplicateData": Variant("b", True)}])
        await call(adapter_api, "StartDiscovery")
        started = True
        await check_adapter()
        with open_receiver(adapter, sudo_filter) as receiver:
            start = time.monotonic_ns()
            elapsed = lambda: (time.monotonic_ns() - start) // 1_000_000
            write({"type": "tick", "timestamp_ms": 0})
            tick = 0
            while True:
                t = elapsed()
                if t - tick > 1500:
                    raise OSError("host heartbeat stalled")
                if t >= duration:
                    write({"type": "tick", "timestamp_ms": duration})
                    break
                if t - tick >= 100:
                    write({"type": "tick", "timestamp_ms": t})
                    tick = t
                wait_ms = min(duration, tick + 100) - t
                try:
                    event = await asyncio.wait_for(asyncio.get_running_loop().sock_recv(receiver, 1024),
                                                   max(0.001, wait_ms / 1000))
                except TimeoutError:
                    continue
                if not event:
                    raise OSError("HCI stream closed")
                when = elapsed()
                if when < duration:
                    for service, rssi in reports(event, selectors):
                        write({"type":"packet","timestamp_ms":when,"session_id":service,"rssi_dbm":rssi})
            await check_adapter()
    finally:
        if started:
            # Disconnecting the client releases its own discovery session even if BlueZ vanished.
            with suppress(OSError, TimeoutError):
                await call(adapter_api, "StopDiscovery")
        bus.disconnect()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--target", required=True, type=canonical)
    parser.add_argument("--decoy", type=canonical)
    parser.add_argument("--adapter", type=int, default=0, help="hci number")
    parser.add_argument("--duration-ms", type=int, default=30000)
    parser.add_argument("--sudo-filter", action="store_true", help="use sudo -n for socket setup only")
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    ids = [x for x in (args.target, args.decoy) if x]
    if len(ids) != len(set(ids)) or not 0 <= args.adapter < 65535 or not 1 <= args.duration_ms <= 3600000:
        parser.error("invalid adapter, enrollment pair or duration")
    if args.output.exists():
        parser.error("output already exists")
    partial = args.output.with_name(args.output.name + ".partial")
    try:
        with partial.open("x") as out:
            asyncio.run(capture(args.adapter, ids, args.duration_ms, out, args.sudo_filter))
            out.flush()
            os.fsync(out.fileno())
        os.link(partial, args.output)
        partial.unlink()
    except OSError as error:
        parser.exit(1, f"incomplete capture: {error}\n")


if __name__ == "__main__":
    main()
