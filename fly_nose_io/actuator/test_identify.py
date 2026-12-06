import io
import json
import os
import pty
import threading
import tty
import unittest

import serial

from fly_nose_io.actuator.identify import record


class IdentityProbeTest(unittest.TestCase):
    def test_only_identity_query_is_sent(self):
        master, slave = pty.openpty()
        self.addCleanup(os.close, master)
        self.addCleanup(os.close, slave)
        tty.setraw(slave)
        with serial.Serial(os.ttyname(slave), 115200, timeout=.01) as port:
            sent = []

            def peer():
                sent.append(os.read(master, 256))
                os.write(master, b"Bittle X\r\nB10_260527\r\n?\r\n")

            worker = threading.Thread(target=peer, daemon=True)
            worker.start()
            log = io.StringIO()
            result = record(port, log, startup_s=.05, response_s=.2)
            self.assertEqual(result, ("Bittle X", "B10_260527"))
            worker.join(1)
            self.assertEqual(sent, [b"?\n"])
            rows = [json.loads(line) for line in log.getvalue().splitlines()]
            self.assertEqual(b"".join(bytes.fromhex(r["hex"]) for r in rows
                                      if r["direction"] == "rx"), b"Bittle X\r\nB10_260527\r\n?\r\n")


    def test_startup_chatter_does_not_count_as_identity(self):
        from unittest.mock import Mock
        port = Mock()
        port.read.side_effect = lambda _: b"Setup ESP32 PWM servo driver...\n"
        port.write.return_value = 2
        with self.assertRaisesRegex(ValueError, "missing model"):
            record(port, io.StringIO(), startup_s=0.001, response_s=0.001)
        port.write.assert_called_once_with(b"?\n")

    def test_no_query_during_recognized_unfinished_boot(self):
        from unittest.mock import Mock
        port = Mock()
        port.read.side_effect = lambda _: b"* Start *\nBittle X\n"
        with self.assertRaisesRegex(ValueError, "startup still in progress"):
            record(port, io.StringIO(), startup_s=0.001, response_s=0.001)
        port.write.assert_not_called()
