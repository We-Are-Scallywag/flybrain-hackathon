"""Build native and Xtensa executables directly from the shared controller headers."""

import argparse
import hashlib
import json
import os
import shutil
import subprocess
from pathlib import Path

HERE = Path(__file__).resolve().parent
COMPETITION = HERE.parents[1]
HEADERS = [
    COMPETITION / "biboard/ble_motion/active_search/plan.h",
    HERE.parent / "four_site_firmware/choose.h",
]


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("build", type=Path)
    a = p.parse_args()
    work = a.build.resolve()
    project = work / "pio"
    src = project / "src"
    src.mkdir(parents=True, exist_ok=True)
    shutil.copy2(HERE / "platformio.ini", project / "platformio.ini")
    shutil.copy2(HERE / "harness.cpp", src / "main.cpp")
    # Use real tracked source at build time. Do not maintain a guest copy of the firmware algorithms.
    for header in HEADERS:
        path = src / header.name
        if path.is_symlink():
            path.unlink()
        path.symlink_to(header)
    subprocess.run(
        [
            "c++",
            "-std=c++17",
            "-O0",
            "-fsanitize=undefined",
            "-Wall",
            "-Wextra",
            "-Werror",
            str(src / "main.cpp"),
            "-o",
            str(work / "native"),
        ],
        check=True,
    )
    subprocess.run(
        [
            "uv",
            "run",
            "--no-project",
            "--with",
            "platformio==6.1.18",
            "pio",
            "run",
            "-d",
            str(project),
        ],
        check=True,
    )
    artifacts = project / ".pio/build/emulated"
    contents = bytearray(b"\xff" * (4 * 1024 * 1024))
    pkg = (
        Path(os.environ.get("PLATFORMIO_CORE_DIR", Path.home() / ".platformio"))
        / "packages"
    )
    for offset, file in (
        (0x1000, artifacts / "bootloader.bin"),
        (0x8000, artifacts / "partitions.bin"),
        (0xE000, pkg / "framework-arduinoespressif32/tools/partitions/boot_app0.bin"),
        (0x10000, artifacts / "firmware.bin"),
    ):
        v = file.read_bytes()
        if offset + len(v) > len(contents):
            raise ValueError("image too large")
        contents[offset : offset + len(v)] = v
    (work / "flash.bin").write_bytes(contents)
    compiler = pkg / "toolchain-xtensa-esp32/bin/xtensa-esp32-elf-g++"
    elf = artifacts / "firmware.elf"
    build = {
        "sha256": {
            v.name: sha(v)
            for v in [
                HERE / "harness.cpp",
                *HEADERS,
                elf,
                artifacts / "firmware.bin",
                work / "native",
                work / "flash.bin",
            ]
        },
        "compiler": subprocess.check_output(
            [compiler, "--version"], text=True
        ).splitlines()[0],
        "elf": subprocess.check_output(["file", "-b", elf], text=True).strip(),
        "compiler_package": json.loads(
            (pkg / "toolchain-xtensa-esp32/package.json").read_text()
        )["version"],
        "arduino_package": json.loads(
            (pkg / "framework-arduinoespressif32/package.json").read_text()
        )["version"],
    }
    (work / "build.json").write_text(json.dumps(build, indent=2) + "\n")
    print(json.dumps(build, indent=2))


if __name__ == "__main__":
    main()
