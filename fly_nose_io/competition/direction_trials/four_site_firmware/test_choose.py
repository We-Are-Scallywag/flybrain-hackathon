import random
import subprocess
import tempfile
import unittest
from pathlib import Path

from ..policy import select_target_direction

HERE = Path(__file__).parent


class Parity(unittest.TestCase):
    def test_fixed_point_matches_reference(self):
        rng = random.Random(240579)
        readings = []
        for _ in range(256):
            offsets = [rng.randint(-25, 25) for _ in range(4)]
            readings.append(
                [
                    [
                        (
                            -32768
                            if rng.random() < 0.25
                            else -110 + off + rng.randint(-8, 8)
                        )
                        for _ in range(12)
                    ]
                    for off in offsets
                ]
            )
        for k in range(4):
            readings.append([[-120 + 6 * (i == k)] * 12 for i in range(4)])
        with tempfile.TemporaryDirectory() as tmp:
            binary = Path(tmp) / "decide"
            subprocess.run(
                [
                    "c++",
                    "-std=c++11",
                    "-Wall",
                    "-Wextra",
                    "-Werror",
                    str(HERE / "driver.cpp"),
                    "-o",
                    str(binary),
                ],
                check=True,
            )
            stream = "".join(
                " ".join(str(v) for row in matrix for v in row) + "\n"
                for matrix in readings
            )
            got = list(
                map(
                    int,
                    subprocess.check_output(
                        [str(binary)], input=stream, text=True
                    ).splitlines(),
                )
            )
        expected = []
        for matrix in readings:
            rows = [
                [(v * 0.5 if v != -32768 else None, None) for v in row]
                for row in matrix
            ]
            chosen = select_target_direction(rows)
            expected.append(-1 if chosen is None else chosen)
        self.assertEqual(got, expected)
