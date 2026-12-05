"""Compile and exercise the real model/window and head gate, without device I/O."""
from pathlib import Path
import json
import subprocess
import sys
import tempfile
import unittest

MODULE = Path(__file__).resolve().parents[1]
COMPETITION = MODULE.parents[1]
sys.path.insert(0, str(COMPETITION / "edge"))
from model_export import generate


class Native(unittest.TestCase):
    def test_circuit_and_head_lease(self):
        enrollment = COMPETITION.parent / "evidence/xiao-sense/stable-17-positive/enrollment.json"
        data = json.loads(enrollment.read_text())
        with tempfile.TemporaryDirectory() as tmp:
            dest = Path(tmp)
            generate(dest, (data["target"], data["decoy"]))
            binary = dest / "accept"
            subprocess.run(["c++", "-std=c++11", "-O2", "-Wall", "-Werror",
                            "-I", str(MODULE), "-I", str(COMPETITION / "edge/src"),
                            "-I", tmp, str(MODULE / "tests/accept.cpp"), "-o", str(binary)],
                           check=True)
            subprocess.run([binary], check=True)


if __name__ == "__main__":
    unittest.main()
