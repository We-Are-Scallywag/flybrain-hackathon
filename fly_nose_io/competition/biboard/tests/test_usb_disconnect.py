"""Reproduce loss of the serial link while sniff is running, without hardware."""
import io
import json
import unittest
from contextlib import redirect_stdout
from unittest.mock import patch

from fly_nose_io.competition.biboard.control import session


class Disconnect:
    def __init__(self):
        self.replies = iter([b"Bittle X", b"B10_250717", b"Voltage: 2.27 V",
                             b"FN bench accepted", b"d", b"FN sniff accepted"])
        self.connected = True

    def reset_input_buffer(self):
        pass

    def readline(self):
        try:
            return next(self.replies)
        except StopIteration:
            self.connected = False
            raise OSError("USB disappeared")

    def write(self, frame):
        if not self.connected:
            raise OSError("Port is gone")
        return len(frame)

    def flush(self):
        pass


class TestSerialDisconnect(unittest.TestCase):
    def test_unconfirmed_rest_preserves_original_failure(self):
        log = io.StringIO()
        with patch("fly_nose_io.competition.biboard.control.time.sleep"), redirect_stdout(io.StringIO()):
            with self.assertRaisesRegex(OSError, "USB disappeared"):
                session(Disconnect(), log, "sniff")
        records = [json.loads(line) for line in log.getvalue().splitlines()]
        self.assertEqual([r["tx"] for r in records if "tx" in r],
                         ["?", "P~", "?bench", "d", "?sniff"])
        self.assertTrue(any(r.get("tx_unconfirmed") == "d: Port is gone" for r in records))

