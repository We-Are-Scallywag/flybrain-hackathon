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
                os.write(master, b"synthetic identity\n")

            worker = threading.Thread(target=peer, daemon=True)
            worker.start()
            log = io.StringIO()
            record(port, log, startup_s=.05, response_s=.2)
            worker.join(1)
            self.assertEqual(sent, [b"?\n"])
            rows = [json.loads(line) for line in log.getvalue().splitlines()]
            self.assertEqual(b"".join(bytes.fromhex(r["hex"]) for r in rows
                                      if r["direction"] == "rx"), b"synthetic identity\n")
