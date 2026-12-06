"""Process-local native motion supervisor. It has no transport."""

import ctypes as c
from pathlib import Path
import subprocess
import tempfile


class Supervisor:
    def __init__(self):
        self.temp = tempfile.TemporaryDirectory()
        so = Path(self.temp.name) / "supervisor.so"
        subprocess.run(
            [
                "c++",
                "-std=c++11",
                "-O2",
                "-Wall",
                "-Wextra",
                "-Werror",
                "-fPIC",
                "-shared",
                str(Path(__file__).with_name("bridge.cpp")),
                "-o",
                str(so),
            ],
            check=True,
        )
        self.lib = c.CDLL(str(so))
        self.lib.ds_open.restype = c.c_void_p
        self.lib.ds_close.argtypes = [c.c_void_p]
        self.lib.ds_step.argtypes = (
            [c.c_void_p, c.c_uint32, c.c_int, c.c_int]
            + [c.c_uint64] * 4
            + [c.c_double] * 4
            + [c.POINTER(c.c_uint64), c.POINTER(c.c_int)]
        )
        self.ctx = self.lib.ds_open()
        if not self.ctx:
            raise MemoryError("could not allocate the motion supervisor")

    def step(self, seq, op, direction, now, stamps, pose):
        until, state = c.c_uint64(), c.c_int()
        move = self.lib.ds_step(
            self.ctx,
            seq,
            op,
            direction,
            now,
            *stamps,
            *pose,
            c.byref(until),
            c.byref(state),
        )
        return (
            ("stop", "forward", "back", "left", "right")[move],
            until.value,
            ("idle", "active", "reached", "halted")[state.value],
        )

    def close(self):
        if self.ctx:
            self.lib.ds_close(self.ctx)
            self.ctx = None
        self.temp.cleanup()
