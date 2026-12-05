import io
import random
import subprocess
import tempfile
import unittest
import uuid
from pathlib import Path

from fly_nose_io.competition.edge.model_export import FIXTURE_PAIR, channels, generate
from fly_nose_io.competition.edge_enrollment.provision import (
    PREFIX,
    READY,
    REJECTED,
    protocol,
    provision,
)

HERE = Path(__file__).resolve().parent
TARGET, DECOY = FIXTURE_PAIR
FRAME, EXPECTED = protocol(TARGET, DECOY)


class NativeTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        out = Path(tmp.name)
        generate(out, FIXTURE_PAIR)
        cls.exe = out / "test"
        subprocess.run(
            [
                "c++",
                "-std=c++11",
                "-O2",
                "-ffp-contract=off",
                f"-I{out}",
                f"-I{HERE.parent / 'edge/src'}",
                str(HERE / "tests/native.cpp"),
                "-lcrypto",
                "-o",
                str(cls.exe),
            ],
            check=True,
        )

    def run_frames(self, data, *args):
        return subprocess.run(
            [self.exe, *args], input=data, check=True, capture_output=True
        ).stdout.splitlines()

    def test_firmware_pipeline_from_boot_frame_to_sparse_circuit(self):
        self.assertEqual(
            self.run_frames(FRAME, "circuit"),
            [EXPECTED.replace(PREFIX + b"ACCEPTED", b"A")],
        )

    def test_hash_matches_python_for_128_new_sessions(self):
        rng = random.Random(9393)
        frames, expected = [], []
        for _ in range(64):
            ids = [str(uuid.UUID(int=rng.getrandbits(128))) for _ in range(2)]
            frame, ack = protocol(*ids)
            frames.append(frame)
            expected.append(ack.replace(PREFIX + b"ACCEPTED", b"A"))
        self.assertEqual(self.run_frames(b"".join(frames)), expected)

    def test_missing_malformed_truncated_and_extra_inputs(self):
        self.assertEqual(self.run_frames(b""), [])
        self.assertEqual(self.run_frames(FRAME[:-1]), [])
        nil = b"00000000-0000-0000-0000-000000000000"
        t, d = (x.encode() for x in FIXTURE_PAIR)
        bad = [
            b"\n",
            b"ENROLL " + t + b"\n",
            FRAME[:-3] + b"\n",
            FRAME.replace(t, nil),
            FRAME.replace(d, nil),
            FRAME.replace(d, t),
            FRAME.replace(t[:2], b"AA", 1),
            FRAME.replace(t[:2], b"\0\t", 1),
            FRAME.replace(b" ", b"\r", 1),
            FRAME[:-1] + b" 1,2,3\n",
            b"x" * 400 + FRAME,
            b" " + FRAME,
        ]
        self.assertEqual(
            self.run_frames(b"".join(bad) + FRAME[:-1] + b"\r\n"),
            [b"R"] * len(bad) + [EXPECTED.replace(PREFIX + b"ACCEPTED", b"A")],
        )

    def test_two_different_ids_clamping_identical_glomeruli_are_rejected(self):
        seen = {}
        for i in range(1, 5000):
            session = str(uuid.UUID(int=i))
            key = tuple(sorted(channels(session)))
            if key in seen:
                other = seen[key]
                break
            seen[key] = session
        else:
            self.fail("expected deterministic channel collision")
        with self.assertRaises(ValueError):
            protocol(other, session)
        self.assertEqual(
            self.run_frames(f"ENROLL {other} {session}\n".encode()), [b"R"]
        )


class Link:
    def __init__(self, before, after, short=False):
        self.input = io.BytesIO(before)
        self.after = after
        self.short = short
        self.sent = []

    def read(self, size):
        return self.input.read(size)

    def write(self, data):
        self.sent.append(data)
        self.input = io.BytesIO(self.after)
        return len(data) - self.short


class HostTest(unittest.TestCase):
    def test_explicit_ready_and_single_verified_readback(self):
        bus = Link(
            b"noise\n" + EXPECTED + b"\n" + READY + b"\r\n",
            READY + b"\n" + EXPECTED + b"\r\n",
        )
        self.assertEqual(provision(bus, TARGET, DECOY), EXPECTED.decode())
        self.assertEqual(bus.sent, [FRAME])

    def test_no_write_to_other_firmware_or_truncated_ready(self):
        bus = Link(b"x" * 181 + READY + b"\n" + READY, b"")
        with self.assertRaises(TimeoutError):
            provision(bus, TARGET, DECOY, timeout_s=0.01)
        self.assertEqual(bus.sent, [])

    def test_wrong_readback_rejected(self):
        for ack in [REJECTED, EXPECTED[:-1] + b"X", protocol(DECOY, TARGET)[1]]:
            with self.subTest(ack=ack):
                bus = Link(READY + b"\n", ack + b"\n")
                with self.assertRaises(ValueError):
                    provision(bus, TARGET, DECOY)
                self.assertEqual(bus.sent, [FRAME])

    def test_lost_or_partial_response_is_unconfirmed(self):
        for response in (b"", EXPECTED):
            bus = Link(READY + b"\n", response)
            with self.assertRaises(TimeoutError):
                provision(bus, TARGET, DECOY, timeout_s=0.01)
            self.assertEqual(bus.sent, [FRAME])

    def test_invalid_id_and_partial_write(self):
        bus = Link(READY + b"\n", EXPECTED + b"\n", short=True)
        with self.assertRaises(ValueError):
            provision(bus, TARGET, TARGET)
        self.assertEqual(bus.sent, [])
        with self.assertRaises(OSError):
            provision(bus, TARGET, DECOY)
