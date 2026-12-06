"""Check one previously USB-enrolled stock Bittle. Only application command: '?\n'."""

import argparse
import asyncio
import json
import logging
import re
import sys
from dataclasses import dataclass
from pathlib import Path

SERVICE = '6e400001-b5a3-f393-e0a9-e50e24dcca9e'
RX = '6e400002-b5a3-f393-e0a9-e50e24dcca9e'
TX = '6e400003-b5a3-f393-e0a9-e50e24dcca9e'
MODEL = 'Bittle X'
FIRMWARE = 'B10_260527'
QUERY = b'?\n'


class ProbeError(Exception):
    """Safe to print. Messages contain no identifiers supplied by a peripheral."""


@dataclass(frozen=True, repr=False)
class Enrollment:
    names: frozenset[str]


def identity_reply(data):
    # Accept CR/LF-delimited prints, notification fragments, or the older glued form.
    # The terminal echo separates the query from the initial Petoi <MODEL> greeting.
    pattern = rb'(?:^|[\r\n])(?:[Gp][\r\n]*)*Bittle X[\r\n]*B10_260527[\r\n]*\?(?:[\r\n]|$)'
    return re.search(pattern, data) is not None


def enroll(path):
    """Only a USB startup transcript with a subsequent successful identity query is eligible."""
    startup = bytearray()
    reply = bytearray()
    queried = False
    for line in path.read_text().splitlines():
        row = json.loads(line)
        data = bytes.fromhex(row['hex'])
        if row['direction'] == 'tx':
            if queried or data != QUERY:
                raise ProbeError('Require a single USB identity query in the enrollment log.')
            queried = True
        elif row['direction'] == 'rx':
            (reply if queried else startup).extend(data)
        else:
            raise ProbeError('Unknown USB transcript record.')
    if b'BLE Server mode activated' not in startup or b'Ready!' not in startup or not identity_reply(reply):
        raise ProbeError('Expected a ready BLE server and a matching post-query USB identity.')
    labels = {}
    for role in ('BLE', 'SSP'):
        pattern = rb'^' + role.encode() + rb':[ \t]*([\x20-\x7e]{1,24}?' + b'_' + role.encode() + rb')\r?$'
        names = set(re.findall(pattern, startup, re.M))
        if len(names) != 1:
            raise ProbeError('Missing or ambiguous Bluetooth label in USB transcript.')
        labels[role] = names.pop().decode()
    if labels['BLE'][:-4] != labels['SSP'][:-4]:
        raise ProbeError('USB Bluetooth labels have different stems.')
    return Enrollment(frozenset(labels.values()))


async def discover(enrollment, scanner_factory, seconds, adapter):
    matches = {}

    def observed(device, advertisement):
        # No service-only fallback, substring matching, cached device.name or foreign logs.
        if advertisement.local_name in enrollment.names:
            matches[device.address] = device

    async with scanner_factory(detection_callback=observed, bluez={'adapter': adapter}):
        await asyncio.sleep(seconds)
    if len(matches) > 1:
        raise ProbeError('Multiple peers have an enrolled label. Stop and physically isolate the robot.')
    return next(iter(matches.values()), None)


async def identify(device, client_factory, settle=3.0, timeout=4.0):
    async with client_factory(device, pair=False, timeout=10) as client:
        service = client.services.get_service(SERVICE)
        rx = service.get_characteristic(RX) if service else None
        tx = service.get_characteristic(TX) if service else None
        if not rx or not tx or 'notify' not in tx.properties or not {'write', 'write-without-response'}.intersection(rx.properties):
            raise ProbeError('Enrolled peer lacks the expected Nordic UART characteristics and properties.')
        received = bytearray()
        complete = asyncio.Event()
        accepting = False

        def notified(_characteristic, chunk):
            if accepting and len(received) < 512:
                received.extend(chunk[:512 - len(received)])
                if identity_reply(received):
                    complete.set()

        await client.start_notify(tx, notified)
        # Let the firmware finish its connection hold, Petoi greeting, and rest selection.
        await asyncio.sleep(settle)
        accepting = True
        await client.write_gatt_char(rx, QUERY, response='write' in rx.properties)
        try:
            await asyncio.wait_for(complete.wait(), timeout)
        except TimeoutError:
            raise ProbeError('No complete matching post-query identity with terminal echo.') from None
        return {'model': MODEL, 'firmware': FIRMWARE, 'query_hex': QUERY.hex(), 'matching_reply': True}


async def run(args):
    enrollment = enroll(args.boot_log)
    if args.mode == 'inspect':
        return {'usb_enrolled': True, 'ble_server_reported': True, 'model': MODEL, 'firmware': FIRMWARE}
    from bleak import BleakClient, BleakScanner
    device = await discover(enrollment, BleakScanner, 8.0, args.adapter)
    if args.mode == 'discover':
        return {'enrolled_peer_seen': device is not None, 'connect_attempted': False}
    if device is None:
        raise ProbeError('Enrolled robot was not found.')
    return await asyncio.wait_for(identify(device, BleakClient), 23.0)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mode', choices=('inspect', 'discover', 'identify'))
    parser.add_argument('--boot-log', type=Path, required=True, help='private USB ready-identity.jsonl')
    parser.add_argument('--adapter', default='hci0', help='local Linux Bluetooth adapter')
    args = parser.parse_args()
    if not re.fullmatch(r'hci\d+', args.adapter):
        parser.error('Expected an hci index.')
    logging.disable(logging.CRITICAL)
    try:
        print(json.dumps(asyncio.run(run(args))))
    except ProbeError as exc:
        print(str(exc), file=sys.stderr)
        return 1
    except Exception as exc:
        # Backend errors may contain nearby addresses, names or other device data.
        print(f'{type(exc).__name__}: probe incomplete; check local enrollment, adapter and battery.', file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
