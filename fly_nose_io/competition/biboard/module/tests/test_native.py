"""Compile and exercise the real model/window and head gate, without device I/O."""
from pathlib import Path
import json
import shutil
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
            # Stage the BiBoard-only 1 s reducer with its real relative include path.
            staged = dest / "competition/edge/src"
            shutil.copytree(COMPETITION / "edge/src", staged)
            shutil.copytree(COMPETITION.parent / "scanner/src", dest / "scanner/src")
            w = staged / "window.h"
            original = w.read_text()
            needle = "constexpr unsigned windowMs = 500, capacity = 128;"
            self.assertEqual(original.count(needle), 1)
            for interval, source in [(1000,"slow_gate.cpp"),(1500,"floor_interval.cpp")]:
                w.write_text(original.replace(needle, needle.replace("500", str(interval))))
                subprocess.run(["c++", "-std=c++11", "-O2", "-Wall", "-Werror",
                                f"-DFLYNOSE_DOG_WINDOW_MS={interval}", "-I", str(MODULE),
                                "-I", str(staged), "-I", tmp, str(MODULE / "tests" / source),
                                "-o", str(binary)], check=True)
                subprocess.run([binary], check=True)


if __name__ == "__main__":
    unittest.main()
