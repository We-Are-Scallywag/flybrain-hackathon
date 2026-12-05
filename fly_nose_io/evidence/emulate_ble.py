# /// script
# requires-python = ">=3.11"
# dependencies = ["bumble==0.0.236"]
# ///
"""Emulate BLE reports from three advertisers and feed the actual scanner selector."""

import argparse
import asyncio
import ctypes
import json
import subprocess
import sys
from collections import Counter
from pathlib import Path
from tempfile import TemporaryDirectory

from bumble.core import UUID, AdvertisingData
from bumble.testing.test_utils import Devices

TARGET = "97d2829f-b139-4319-a070-533b7772a921"
DECOY = "d2acc310-b4fd-488a-b536-ee361e1daab4"
UNENROLLED = "73496abd-ac76-46ef-a47a-0df347585f8c"


def payload(service):
    field = AdvertisingData.Type.COMPLETE_LIST_OF_128_BIT_SERVICE_CLASS_UUIDS
    return bytes(AdvertisingData([(field, bytes(UUID(service)))]))


async def emulate(select):
    # LocalLink connects four software controllers. No local radio is opened.
    devices = Devices(4)
    scanner, *advertisers = devices.devices
    for device in devices.devices:
        await device.power_on()
    events = asyncio.Queue()
    scanner.on(scanner.EVENT_ADVERTISEMENT, events.put_nowait)
    await scanner.start_scanning(legacy=True, active=False, filter_duplicates=False)
    identifiers = TARGET, DECOY, UNENROLLED
    expected = {payload(s): index for s, index in zip(identifiers, [0, 1, -1])}
    start = asyncio.get_running_loop().time()
    rows = [{"type": "tick", "timestamp_ms": 0}]

    def elapsed_ms():
        return int((asyncio.get_running_loop().time() - start) * 1000)

    last_tick = 0

    def record(ad, allowed, counts):
        nonlocal last_tick
        raw = ad.data_bytes
        selector = select(TARGET.encode(), DECOY.encode(), raw, len(raw))
        if raw not in expected or selector != expected[raw] or selector not in allowed:
            raise ValueError("unexpected advertiser or incorrect enrollment decision")
        counts[selector] += 1
        now = elapsed_ms()
        if now - last_tick >= 100:
            rows.append({"type": "tick", "timestamp_ms": now})
            last_tick = now
        if selector >= 0:
            rows.append(dict(type="packet", timestamp_ms=now,
                             session_id=identifiers[selector], rssi_dbm=ad.rssi))

    async def receive(allowed, through_ms):
        counts = Counter()
        while elapsed_ms() < through_ms or any(counts[s] < 3 for s in allowed):
            record(await events.get(), allowed, counts)
        return counts

    for device, service in zip(advertisers, identifiers):
        await device.start_advertising(advertising_data=payload(service),
                                       advertising_interval_min=100, advertising_interval_max=100)
    simultaneous = await asyncio.wait_for(receive({0, 1, -1}, 250), timeout=5)
    await advertisers[0].stop_advertising()
    # Drain reports already delivered before the acknowledged virtual stop.
    while not events.empty():
        record(events.get_nowait(), {0, 1, -1}, simultaneous)
    after_stop = await asyncio.wait_for(receive({1, -1}, 1600), timeout=5)
    for device in advertisers[1:]:
        await device.stop_advertising()
    await scanner.stop_scanning()
    end = elapsed_ms()
    if end > last_tick:
        rows.append({"type": "tick", "timestamp_ms": end})
    return rows, simultaneous, after_stop


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw", type=Path, help="create an emulated packet/tick JSONL file")
    args = parser.parse_args()
    with TemporaryDirectory() as temp:
        library = Path(temp) / "selector.so"
        source = Path(__file__).with_name("selector_bridge.cpp")
        subprocess.run(["c++", "-std=c++11", "-shared", "-fPIC", "-Wall", "-Werror",
                        str(source), "-o", str(library)], check=True)
        select = ctypes.CDLL(str(library)).select_enrolled
        select.argtypes = [ctypes.c_char_p] * 3 + [ctypes.c_size_t]
        select.restype = ctypes.c_int
        rows, both, stopped = asyncio.run(emulate(select))
    if args.raw:
        with args.raw.open("x") as out:
            for row in rows:
                print(json.dumps(row), file=out)
    print(f"virtual reports (target, decoy, rejected): "
          f"all active = {both[0], both[1], both[-1]}; "
          f"target stopped = {stopped[0], stopped[1], stopped[-1]}", file=sys.stderr)


if __name__ == "__main__":
    main()
