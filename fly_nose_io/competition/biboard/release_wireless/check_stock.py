"""Validate the two matching-device backups and the personalized image before app0 upload."""
import argparse
import hashlib
from pathlib import Path
from personalize import application, PROFILES


def check(backup, private, profile="v1"):
    first = (backup / "first.bin").read_bytes()
    second = (backup / "second.bin").read_bytes()
    def require(condition, name):
        if not condition:
            raise ValueError(name)
    require(len(first) == 0x400000 and first == second, "4 MiB backup copies differ or are incomplete")
    require(hashlib.sha256(first[0x8000:0x8c00]).hexdigest() ==
            "0a8b5720e7b77ff11f1462458c3a509dee79224e5279898f26d6a2e3ae0517b7", "partition mismatch")
    require(first[0xe000:0xe020].hex() ==
            "01000000ffffffffffffffffffffffffffffffffffffffffffffffff9a984347", "first boot selection mismatch")
    require(first[0xf000:0xf020].hex() ==
            "00000000ffffffffffffffffffffffffffffffffffffffffffffffffffffffff", "second boot selection mismatch")
    slot = first[0x10000:0x1f0000]
    require(slot[:4] == bytes.fromhex("e905022f") and
            b"FN contact start" not in slot and b"FN bench accepted" not in slot, "stock app0 profile mismatch")
    expected = application(PROFILES[profile][0].read_bytes(), (private / "control.key").read_bytes(), profile)
    require(len(expected) <= len(slot) and
            (private / "firmware.bin").read_bytes() == expected, "incorrect personalized application")
    path = backup / "stock-app0.bin"
    if path.exists():
        require(path.read_bytes() == slot, "saved rollback app disagrees")
    else:
        with path.open("xb") as out:
            out.write(slot)
    print("Confirmed original active slot, rollback image and locally provisioned application.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("backup", type=Path)
    parser.add_argument("private", type=Path)
    parser.add_argument("--profile", choices=PROFILES, default="v1")
    args = parser.parse_args()
    check(args.backup, args.private, args.profile)
