"""Provenance and terminal identification for the issue #34 readout."""

import csv
import hashlib
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from output_stage_sweep import high_line as hl


class HighLineTest(unittest.TestCase):
    def test_replay_uses_the_fifteen_archived_decks_byte_for_byte(self):
        for bench, record in hl.RECORDS.items():
            with self.subTest(bench=bench), tempfile.TemporaryDirectory() as tmp:
                work = Path(tmp) / "request"
                hl.render(bench, work)
                request = json.loads((work / "request.json").read_text())
                decks = request["decks"]
                self.assertEqual(request["backend"], "batch")
                self.assertEqual(len(decks), 15)
                expected = {f"{p}_{t}c_5.50v" for p in ("tt", "ff", "ss", "fs", "sf") for t in (-40, 27, 125)}
                self.assertEqual({d["id"] for d in decks}, expected)
                source = hl.ost.SIM_DIR / bench / "corners" / record
                for d in decks:
                    self.assertEqual((work / d["deck"]).read_bytes(), (source / f"{d['id']}.spice").read_bytes())

    def test_peak_is_a_simultaneous_difference_with_a_separate_drain_rating(self):
        dev = hl.gd.Device("x.m", "g", "d", "s", "b")
        # VDS reaches 7 V. The device exceeds a 5.5 V bound only on VGD.
        traces = {"vddh": [5.5, 5.5], "g": [3, 0.05], "d": [7, 5.7], "s": [0, 0.1], "b": [0, 0]}
        with patch.object(hl.ost, "devices", return_value=[dev]), patch.dict(hl.ost.INSTANCES, {"bench": {"x": {}}}):
            count, peak = hl.soa1_readout("bench", [0., 1.], traces)
        self.assertEqual(count, 1)
        self.assertAlmostEqual(peak["peak_5v5_v"], 5.65)
        self.assertEqual((peak["device"], peak["terminal"], peak["time_s"]), ("x.m", "gd", 1.))
        self.assertEqual((peak["node_a"], peak["node_b"], peak["node_b_v"]), ("g", "d", 5.7))
        self.assertEqual(peak["excursion_node"], "d")
        self.assertEqual(peak["max_abs_vds_v"], 7.)

    def _collection_fixture(self, root, bench, *, incorrect_point=None, soa_limits=None):
        points = hl.high_line_points()
        names = hl.ost.node_names(bench)
        header = "time " + " ".join(f"v({n})" for n in names)
        body = " " + " ".join("5.6" if n == "xf0.gnb" else "0" for n in names)
        waveform = f"{header}\n0{body}\n1{body}\n".encode()
        digest = hashlib.sha256(waveform).hexdigest()
        record = root / "source.md"
        if soa_limits is None:
            archived = hl.ost.SIM_DIR / bench / "records" / f"{hl.RECORDS[bench]}.md"
            soa_limits = next(line for line in archived.read_text().splitlines() if line.startswith("- **SOA limits**:"))
        record.write_text(
            f"**Experiment**: {bench}\n- **DUT sha256**: {hl.ost.read_dut()[1]}\n{soa_limits}\n"
            + "".join(
                f"- `{point}` ok: soa_violations={0 if point == incorrect_point else 6} [trace sha256 {digest}]\n"
                for point in points
            )
        )
        for point in points:
            trace = root / point / hl.ost.TRACE
            trace.parent.mkdir(parents=True)
            trace.write_bytes(waveform)
        return record

    def test_collection_verifies_each_trace_before_creating_the_table(self):
        bench = "output_stage_forced"
        points = hl.high_line_points()
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            record = self._collection_fixture(root, bench)
            trace = root / points[-1] / hl.ost.TRACE
            waveform = trace.read_bytes()
            table = root / "record.csv"
            trace.write_bytes(waveform + b"\n")
            with self.assertRaisesRegex(ValueError, "SHA-256 differs"):
                hl.collect(bench, root, table, record)
            self.assertFalse(table.exists())
            trace.write_bytes(waveform)
            hl.collect(bench, root, table, record)
            with table.open() as f:
                rows = list(csv.DictReader(f))
            self.assertEqual([r["point"] for r in rows], points)
            self.assertTrue(all(r["soa1"] == "miss" and r["soa1_readings"] == "6" and float(r["peak_5v5_v"]) == 5.6 for r in rows))
            with self.assertRaises(FileExistsError):
                hl.collect(bench, root, table, record)

    def test_collection_rejects_a_recorded_pass_with_above_bound_stress(self):
        bench = "output_stage_forced"
        point = "tt_27c_5.50v"
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            record = self._collection_fixture(root, bench, incorrect_point=point)
            table = root / "record.csv"
            with self.assertRaisesRegex(ValueError, rf"{point}: .*recorded 0, measured 6"):
                hl.collect(bench, root, table, record)
            self.assertFalse(table.exists())

    def test_collection_rejects_a_different_soa1_rule(self):
        bench = "output_stage_forced"
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            record = self._collection_fixture(root, bench, soa_limits="- **SOA limits**: signed VBS")
            table = root / "record.csv"
            with self.assertRaisesRegex(ValueError, "expected the P45 magnitude-based SOA.1 rule"):
                hl.collect(bench, root, table, record)
            self.assertFalse(table.exists())


if __name__ == "__main__":
    unittest.main()
