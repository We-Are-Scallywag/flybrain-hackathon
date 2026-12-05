"""Pure fixtures for edge USB collection and window auditing; no serial device calls."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from . import readout


def packet(ms, role=0, level=-54):
    return {"type": "packet", "ms": ms, "role": role, "rssi_dbm": level}


def diag(end, counts=(0, 0), medians=(None, None), *, drops=0, selected="none", us=400, heap=32000):
    return {"type": "diagnostic", "end_ms": end, "counts": list(counts), "medians_dbm": list(medians),
            "scores": [1.0 if selected=="target" else 0.0, 0.0], "selected": selected,
            "intent": "forward" if selected=="target" else "stop",
            "compute_us": us, "heap_min": heap, "usb_drops": drops}


class CapturePort:
    def __init__(self, chunks):
        self.chunks = list(chunks)
        self.ns = 0
        self.closed = False
        self.open_state = None

    def __enter__(self):
        self.open_state = self.dtr, self.rts, self.port
        return self

    def __exit__(self, *_):
        self.closed = True

    @property
    def in_waiting(self):
        return len(self.chunks[0]) if self.chunks else 0

    def read(self, size):
        self.ns += 10_000_000
        return self.chunks.pop(0) if self.chunks else b""


class ReadoutTests(unittest.TestCase):
    def test_boundary_median_and_missing_semantics(self):
        rows=[packet(0,level=-53),packet(499,level=-58),diag(500,(2,0),(-55.5,None),selected="teaching"),
              packet(500,1,-45),diag(1000,(0,1),(None,-45),selected="decoy",heap=30500),
              diag(1500,us=280,heap=30500),diag(2000,us=300,heap=30400)]
        result=readout.audit(rows)
        self.assertEqual(result["verified_raw_windows"],4)
        self.assertEqual(result["retained_packets_by_role"],[2,1])
        self.assertEqual(result["compute_us_by_selection"]["none"],{"n":2,"min":280,"median":290,"max":300})
        self.assertEqual(result["minimum_reported_internal_free_heap_bytes"],30400)
        self.assertEqual(result["consistency_errors"],[])

    def test_join_fragment_drop_gap_and_trailing_unknown(self):
        rows=[packet(101),packet(700),diag(1000,(2,0),(-55,None),drops=11),
              packet(1100),packet(1700,1,-62),diag(2000,(0,2),(None,-60),drops=13),
              packet(2020),diag(2500,(2,0),(-54,None),drops=13),packet(2500)]
        r=readout.audit(rows)
        self.assertEqual(r["missing_internal_diagnostics"],1)
        self.assertEqual(r["gaps"],[{"first_missing_end_ms":1500,"last_missing_end_ms":1500,"count":1}])
        self.assertEqual([o["position"] for o in r["raw_without_diagnostic"]],
                         ["before_first","internal_gap","after_last"])
        self.assertEqual(r["usb_drops_between_retained_diagnostics"],2)
        self.assertEqual(r["usb_drops_at_first"],11)
        self.assertEqual(r["retained_packets_by_role"],[5,1])
        self.assertEqual(r["firmware_packets_in_retained_diagnostics"],[4,2])
        self.assertEqual([w["incomplete_raw_context"] for w in r["windows"]],
                         ["first_window_or_missing_output","raw_incomplete_with_firmware_output_drops",
                          "raw_incomplete_without_firmware_counter_increase"])
        self.assertEqual(r["verified_raw_windows"],0)

    def test_inconsistent_median_and_missing_data_are_reported(self):
        d=diag(1000,(0,0),(-127,None),selected="target")
        r=readout.audit([packet(200),diag(500,(1,0),(-53,None)),d])
        self.assertEqual(r["verified_raw_windows"],0)
        self.assertEqual(len(r["consistency_errors"]),3)
        self.assertIn("LED only",r["intent_scope"])

    def test_fault_does_not_close_last_window(self):
        fault={"type":"fault","intent":"stop","reason":"inference_overrun"}
        r=readout.audit([packet(50),fault,fault])
        self.assertEqual(r["faults"],{"inference_overrun":2})
        self.assertEqual(r["retained_diagnostics"],0)
        self.assertEqual(r["raw_without_diagnostic"],[{"end_ms":500,"retained_counts":[1,0],
                                                       "position":"no_diagnostic"}])
        with self.assertRaisesRegex(ValueError,"after latched"):
            readout.audit([fault,diag(500)])

    def test_counter_and_clock_regressions_rejected(self):
        for rows in ([diag(1000),diag(500)],[diag(500,drops=7),diag(1000,drops=1)],
                     [diag(1000),packet(250)],
                     [{"host_monotonic_ns":9,"device":diag(500)},{"host_monotonic_ns":8,"device":diag(1000)}]):
            with self.assertRaises(ValueError):
                readout.audit(rows)

    def test_split_line_limits_and_unenrolled_console_excluded(self):
        line=json.dumps(packet(77)).encode()+b"\r\n"
        raw=CapturePort([line[:9],line[9:]+b"arbitrary console text\n", b"z"*1200,
                         b"\n"+json.dumps(dict(packet(91),address="private")).encode()+b"\n{"])
        rows=[]
        readout.capture(raw,.055,rows.append,lambda:raw.ns)
        self.assertEqual([r["device"] for r in rows if "device" in r],[packet(77)])
        self.assertEqual([r.get("reason") for r in rows if "type" in r],
                         ["discarded_line"]*3+["partial_final_line"])
        self.assertFalse(any("private" in str(r) for r in rows))
        self.assertEqual(sorted(r['host_monotonic_ns'] for r in rows),[r['host_monotonic_ns'] for r in rows])

    def test_capture_exclusive_and_side_effect_free(self):
        from unittest.mock import Mock
        p=CapturePort([])
        constructor=Mock(return_value=p)
        def read_stub(port, seconds, emit):
            emit({"device":diag(500),"host_monotonic_ns":readout.time.monotonic_ns()})
        with TemporaryDirectory() as temp, patch.dict("sys.modules",{"serial":SimpleNamespace(Serial=constructor)}), \
                patch.object(readout,"capture",read_stub):
            output=Path(temp)/"capture.jsonl"
            args=SimpleNamespace(port="/fixture/only",seconds=1,output=output)
            readout.capture_file(args)
            self.assertEqual(p.open_state,(False,False,"/fixture/only"))
            self.assertTrue(p.closed)
            self.assertIs(constructor.call_args.kwargs["exclusive"],True)
            self.assertEqual(constructor.call_args.kwargs["baudrate"],115200)
            self.assertIsNone(constructor.call_args.kwargs["port"])
            with self.assertRaises(FileExistsError):
                readout.capture_file(args)
            constructor.assert_called_once()
            with output.open() as f:
                r=readout.audit(map(json.loads,f))
            self.assertEqual(r["capture_end"],"finished")
            self.assertEqual(r["verified_raw_windows"],1)
