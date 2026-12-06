"""Three synthetic advertisers on a private Bumble link attached to Linux VHCI."""
import asyncio
import os
import sys

from bumble.controller import Controller
from bumble.core import AdvertisingData, UUID
from bumble.testing.test_utils import Devices

SERVICES = (
    "97d2829f-b139-4319-a070-533b7772a921",
    "d2acc310-b4fd-488a-b536-ee361e1daab4",
    "73496abd-ac76-46ef-a47a-0df347585f8c",
)


async def run(fd):
    os.set_blocking(fd, False)

    class Sink:
        def on_packet(self, packet):
            os.write(fd, packet)

    devices = Devices(3)
    controller = Controller("enrollment test", host_sink=Sink(), link=devices.link,
                            public_address="02:AB:BB:CC:DD:01")

    def read_from_kernel():
        try:
            packet = os.read(fd, 4096)
        except BlockingIOError:
            return
        if packet and packet[0] != 0xff:  # VHCI sends a one-time vendor setup event.
            controller.on_packet(packet)

    loop = asyncio.get_running_loop()
    loop.add_reader(fd, read_from_kernel)
    try:
        os.write(fd, b"\xff\x00")  # Request a primary virtual controller.
        typ = AdvertisingData.Type.COMPLETE_LIST_OF_128_BIT_SERVICE_CLASS_UUIDS
        for peripheral, service in zip(devices.devices, SERVICES, strict=True):
            await peripheral.power_on()
            data = bytes(AdvertisingData([(typ, bytes(UUID(service)))]))
            await peripheral.start_advertising(advertising_data=data,
                                               advertising_interval_min=100,
                                               advertising_interval_max=100)
        print("Virtual advertisers ready. Enter to retire the target.", flush=True)
        await asyncio.to_thread(sys.stdin.readline)
        await devices.devices[0].stop_advertising()
        print("Target retired. Enter to remove the virtual adapter.", flush=True)
        await asyncio.to_thread(sys.stdin.readline)
    finally:
        loop.remove_reader(fd)
        os.close(fd)


if __name__ == "__main__":
    # The fixture process runs without root privileges.
    if os.geteuid() == 0:
        raise SystemExit("pass an open /dev/vhci descriptor to an unprivileged process")
    asyncio.run(run(int(sys.argv[1])))
