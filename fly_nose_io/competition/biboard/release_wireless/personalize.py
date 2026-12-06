"""Create a private per-dog application and matching host key. Never opens a device."""
import argparse
import hashlib
import os
from pathlib import Path
import secrets
import struct
import zlib

PACK = Path(__file__).with_name("bittle-b10-profile.fnpack")
PACK_SHA = "4d55086297f1f2b9c38f08caa4d90cda71734d252f0e8e6185f47d88d6f9c7cf"
PROFILES = {
    "v1": (PACK, PACK_SHA, 389284, 1608543),
    "v2": (PACK.with_name("bittle-b10-soft-stand.fnpack"),
           "56e9e8f010304b9696070b5ef2c86a6a2a7a3aee1f575b883b5e057482d9415c", 389292, 1610527),
    "active-search": (PACK.with_name("bittle-b10-active-search.fnpack"),
                      "515decee3bc17737f106409c64826997a44c76f776bd0b73f85dd72655b328fa",
                      389324, 1613023),
    "stand-trace": (PACK.with_name("bittle-b10-stand-trace.fnpack"),
                    "8b39c6c68a8d5c71943c2c6b2d9f18d0dfbd72518786ddc81aa5e9600b5bd5ac",
                    389360, 1613535),
    "demo": (PACK.with_name("bittle-b10-demo.fnpack"),
             "468c56f67462de1a41dd094eb7eebf25e5b718504d407b3a81dfa9de790dac90", 389324, 1613727),
    "demo-walk": (PACK.with_name("bittle-b10-demo-walk.fnpack"),
                  "b14676212141c08b1aa9736225c87e74f2332a87dffd8d9558e3e2963d9a5bef", 389292, 1614623),
    "demo-slew": (PACK.with_name("bittle-b10-demo-slew.fnpack"),
                  "611acbf00cb5354173dac87f3c19a4b8aad6182657e8e4bb2e2e727ba2eb4da1", 389292, 1615247),
}
MAGIC = b"FLYNOSE-WIRELESS-PACK-1\n"


def application(pack, key, profile="v1"):
    _, digest, key_offset, checksum_offset = PROFILES[profile]
    if len(key) != 32 or len(set(key)) < 2:
        raise ValueError("expected a provisioned 256-bit key")
    if hashlib.sha256(pack).hexdigest() != digest or not pack.startswith(MAGIC):
        raise ValueError("release pack digest mismatch")
    offset, checksum_at = struct.unpack_from("<II", pack, len(MAGIC))
    body = zlib.decompress(pack[len(MAGIC)+8:])
    if len(body) + 32 != checksum_at or (offset, checksum_at) != (key_offset, checksum_offset):
        raise ValueError("unexpected release layout")
    image = bytearray(body[:offset] + key + body[offset:])
    if image[0] != 0xe9 or image[23] != 1 or not 1 <= image[1] <= 16:
        raise ValueError("invalid ESP32 image header")
    pos = 24
    checksum = 0xef
    contains_key = False
    for _ in range(image[1]):
        _, size = struct.unpack_from("<II", image, pos)
        pos += 8
        end = pos + size
        if end > len(image):
            raise ValueError("segment exceeds image")
        contains_key |= pos <= offset and offset + 32 <= end
        for b in image[pos:end]:
            checksum ^= b
        pos = end
    if not contains_key or (pos | 15) != checksum_at or any(image[pos:]):
        raise ValueError("invalid segment alignment")
    image.append(checksum)
    image.extend(hashlib.sha256(image).digest())
    return bytes(image)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=Path, help="new private directory, must not already exist")
    parser.add_argument("--profile", choices=PROFILES, default="v1")
    args = parser.parse_args()
    os.umask(0o077)
    key = secrets.token_bytes(32)
    image = application(PROFILES[args.profile][0].read_bytes(), key, args.profile)
    args.destination.mkdir(mode=0o700, exist_ok=False)
    for name, value in (("control.key", key), ("firmware.bin", image),
                        ("SHA256SUMS", (hashlib.sha256(image).hexdigest()+"  firmware.bin\n").encode())):
        with (args.destination / name).open("xb") as output:
            output.write(value)
    print(f"Created {len(image)}-byte application and private control.key in {args.destination}")


if __name__ == "__main__":
    main()
