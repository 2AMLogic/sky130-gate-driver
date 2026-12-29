"""Hermetic tests for the GNB sizing sweep (``sim/output_stage_sweep/sweep.py``):
the ``base`` control and the stimulus time compression, on which every row of
the sweep tables depends, the tabulation of a unit's export, and the committed
tables themselves, on which ``design/output_stage.md`` rests.
"""

from __future__ import annotations

import csv
import hashlib
import json
import re
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

SIM_DIR = Path(__file__).resolve().parents[1]
for path in (SIM_DIR, SIM_DIR / "output_stage_sweep", SIM_DIR / "tests"):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

import sweep  # noqa: E402
from harness import output_stage as ost  # noqa: E402
from harness import gate_driver as gd  # noqa: E402
from harness.corners import build_grid, resolve_corners  # noqa: E402
from harness.testbench import load  # noqa: E402
from test_output_stage import timing_trace  # noqa: E402

BENCH = SIM_DIR / "output_stage" / "testbench" / "output_stage_tb.spice"
RESULTS = SIM_DIR / "output_stage_sweep" / "results"
#: The original records for the sweep's 320 um MPP2 control.
RECORDS = {
    "5.50": SIM_DIR / "output_stage" / "records" / "20261220-084952-ba4317e.md",
    "5.00": SIM_DIR / "output_stage" / "records" / "20261220-084914-385f0fa.md",
}


class BaseControlTest(unittest.TestCase):
    def test_base_recreates_the_dut_used_for_the_original_records(self):
        committed = ost.read_dut()[0]
        original = sweep.variant(committed.decode(), "base").encode()
        self.assertIn(hashlib.sha256(original).hexdigest(), RECORDS["5.50"].read_text())

    def test_selected_candidate_is_the_committed_dut(self):
        committed = ost.read_dut()[0]
        self.assertEqual(sweep.variant(committed.decode(), "p1_8_p2_240").encode(), committed)

    def test_selected_candidate_has_a_full_duration_cold_dead_time_record(self):
        stage = SIM_DIR / "output_stage"
        record = stage / "records" / "20261226-074108-56ba64a.md"
        corner = "ff_-40c_5.50v"
        deck = (stage / "corners" / record.stem / f"{corner}.spice").read_text()
        dut, digest = ost.read_dut()
        self.assertIn(dut.decode().rstrip("\n"), deck)
        self.assertIn("tran 0.2n 22u 0 0.2n", deck)
        body = record.read_text()
        self.assertIn(f"**DUT sha256**: {digest}", body)
        self.assertIn(f"`{corner}` ok:", body)
        measured = _record_summary(record)
        self.assertEqual(f"{float(measured['t_dt_min_s']) * 1e9:.3f}", "2.233")
        self.assertEqual(float(measured["gate_overlap_count"]), 0)


class CompressedStimulusTest(unittest.TestCase):
    def test_maps_edges_and_keeps_ramps(self):
        line = "V1 A GND PWL(0 0 1u 0 1.001u {v} 3.5u {v} 3.501u 0)"
        self.assertEqual(
            sweep.compressed(line), "V1 A GND PWL(0 0 40n 0 41n {v} 140n {v} 141n 0)"
        )

    def test_committed_bench_compresses(self):
        out = sweep.compressed(BENCH.read_text())
        self.assertIn("22u", BENCH.read_text())
        self.assertIn("880n", out)

    def test_off_grid_time_raises(self):
        for time in ("2.25u", "2.2u", "1.999u"):
            with self.subTest(time=time), self.assertRaisesRegex(ValueError, "off the 0.5 us grid"):
                sweep.compressed(f"V1 A GND PWL(0 0 1u 0 {time} 1)")

    def test_non_increasing_times_raise(self):
        for times in ("2u 0 1u 1", "1u 0 1u 1"):
            with self.subTest(times=times), self.assertRaisesRegex(ValueError, "strictly increasing"):
                sweep.compressed(f"V1 A GND PWL({times})")


class UnitIdTest(unittest.TestCase):
    def test_round_trips_every_grid_axis(self):
        for corner, temp, supply in (("tt", "27", "5.50"), ("ff", "-40", "5.497"), ("ss", "125", "4.50")):
            point = build_grid(resolve_corners([corner]), [float(temp)], [float(supply)])[0]
            for name in ("base", "mpx1.5", "p1_8_p2_160"):
                with self.subTest(name=name, corner_id=point.corner_id):
                    unit = sweep.unit_id(name, point)
                    self.assertEqual(sweep.parse_unit(unit), (name, corner, temp, supply))


class FailedChecksTest(unittest.TestCase):
    CHECKS = {
        "t_dt_min_s": {"min": 2e-9},
        "t_pd_mismatch_s": {"max": 5e-9},
        "i_peak_source_a": {"min": 0.3},
    }

    def test_names_the_measured_checks_that_fail(self):
        measured = {"t_dt_min_s": 1.989e-9, "t_pd_mismatch_s": 4.1e-9}
        self.assertEqual(sweep.failed_checks(self.CHECKS, measured), ["t_dt_min_s"])
        self.assertEqual(sweep.failed_checks(self.CHECKS, {"t_dt_min_s": 2.766e-9}), [])

    def test_a_check_the_deck_does_not_measure_is_not_judged(self):
        # DRV.2 lives on the forced-output bench: absent here, neither passed nor failed.
        self.assertEqual(sweep.failed_checks(self.CHECKS, {}), [])


def _rows(table: Path) -> list[dict[str, str]]:
    with table.open(newline="") as handle:
        return list(csv.DictReader(handle))


class TabulateTest(unittest.TestCase):
    def test_only_matching_passing_report_units_can_use_existing_traces(self):
        old_id = "base__5.50v"
        measured_id = "base__tt_27c_5.497v"
        stale_id = "base__tt_27c_5.498v"
        cases = (
            ("no report", None, "unit missing from"),
            ("absent unit", [], "unit missing from"),
            ("missing status", [{"id": stale_id}], "status missing"),
            ("unit failed", [{"id": stale_id, "status": "error"}], "status error"),
            ("missing hash", [{"id": stale_id, "status": "pass"}], "SHA-256"),
            ("changed deck", [{"id": stale_id, "status": "pass", "deck_sha256": "0" * 64}], "SHA-256"),
        )
        for case, stale_results, failure in cases:
            with self.subTest(case=case), tempfile.TemporaryDirectory() as scratch:
                out = Path(scratch)
                decks = []
                passing = []
                for unit in (old_id, measured_id, stale_id):
                    deck = out / f"{unit}.spice"
                    deck.write_text(f"* {unit}\n.end\n")
                    decks.append({"id": unit, "deck": deck.name})
                    traces = out / "out" / unit / "traces"
                    traces.mkdir(parents=True)
                    (traces / "0.dat").write_text("leftover trace\n")
                    if unit != stale_id:
                        passing.append({"id": unit, "status": "pass",
                                        "deck_sha256": hashlib.sha256(deck.read_bytes()).hexdigest()})
                (out / "request.json").write_text(json.dumps({"decks": decks}))
                if stale_results is not None:
                    (out / "report.json").write_text(json.dumps({"units": passing + stale_results}))

                table = out / "table.csv"
                with mock.patch.object(sweep, "measure", return_value={"worst_v": "5.6271"}) as measure:
                    sweep.tabulate(out, table)
                legacy, measured, stale = _rows(table)
                self.assertEqual((legacy["corner"], legacy["temp_c"], legacy["vddh_v"]), ("tt", "27", "5.50"))
                self.assertEqual((measured["vddh_v"], stale["vddh_v"]), ("5.497", "5.498"))
                self.assertEqual(stale["worst_v"], "")
                self.assertTrue(stale["worst_at"].startswith("FAILED:"))
                self.assertIn(failure, stale["worst_at"])
                if stale_results is None:
                    measure.assert_not_called()
                    self.assertEqual(measured["worst_v"], "")
                else:
                    self.assertEqual([legacy["worst_v"], measured["worst_v"]], ["5.6271"] * 2)
                    self.assertEqual([call.args[0].parent.name for call in measure.call_args_list],
                                     [old_id, measured_id])


class MeasureTest(unittest.TestCase):
    def test_each_row_parses_the_units_export_once(self):
        """Every measurement column of the timing fixture's row, as the
        two-read tabulation wrote it.

        No node leaves the rails but the enable path's planted 100 mV, so the
        base and the capacitor points read alike and only the four charge
        tails fail.
        """
        row = {
            "worst_v": "5.1000", "worst_at": "xenr.MP1 V_gd", "worst_node": "OUTENR", "over_5v5_count": 0,
            "soa1_violations": 0, "soa3_violations": 0, "soa1_nodes": "", "gnb_peak_v": "0.0000",
            "t_pd_ns": "5.000", "t_pd_lh_ns": "4.000", "t_pd_hl_ns": "5.000", "t_r_ns": "0.800",
            "t_f_ns": "0.800", "t_pd_mismatch_ns": "1.000", "dt_min_ns": "3.000", "dt_lh_min_ns": "3.000",
            "dt_hl_min_ns": "3.000", "q_st_max_pc": "0.00000",
            "fails": "q_rise_frac_min q_rise_frac_max q_fall_frac_min q_fall_frac_max",
            "node_excess_mv": "OUT:100",
        }
        self.assertEqual(set(row), set(sweep.FIELDS[4:]))
        checks = load(SIM_DIR / "output_stage").checks
        table = ost.TRANSISTORS
        with tempfile.TemporaryDirectory() as scratch:
            traces = Path(scratch) / "traces"
            traces.mkdir()
            (traces / "0.dat").write_text(timing_trace())
            for name, rail in (("base", None), ("cvddh40", "vddh"), ("cgnd160", ost.GND)):
                with self.subTest(point=name):
                    with (
                        mock.patch.object(ost, "read_wrdata", wraps=ost.read_wrdata) as read,
                        mock.patch.object(gd, "terminal_stresses", wraps=gd.terminal_stresses) as stresses
                    ):
                        self.assertEqual(sweep.measure(traces, name, 5.0, checks), row)
                    read.assert_called_once_with(traces / "0.dat")
                    self.assertIs(ost.TRANSISTORS, table)
                    capacitors = {d.name: (d.gate, d.drain) for call in stresses.call_args_list
                                  for d in call.args[2] if "MCGNB" in d.name}
                    self.assertEqual(capacitors, {} if rail is None else {
                        f"{instance}.MCGNB": (f"{instance}.gnb", rail)
                        for instance in ost.INSTANCES["output_stage"]
                    })

    def test_an_overlapping_capacitor_row_does_not_change_the_base_row(self):
        """A ``base`` row measured while a capacitor row is mid-measurement
        counts only its own devices. ``xdrv.gnb`` is planted at -1 V so that
        the capacitor's extra terminals would add SOA.1 violations."""
        lines = timing_trace().splitlines()
        fields = lines[31].split()
        fields[lines[0].split().index("v(xdrv.gnb)")] = "-1.0"
        lines[31] = " ".join(fields)
        checks = load(SIM_DIR / "output_stage").checks
        read_wrdata = ost.read_wrdata
        with tempfile.TemporaryDirectory() as scratch:
            traces = Path(scratch)
            (traces / "0.dat").write_text("\n".join(lines) + "\n")
            alone = {name: sweep.measure(traces, name, 5.0, checks) for name in ("base", "cvddh40")}
            overlapping = []

            def read_after_base(path):
                # Runs the base row in the middle of the capacitor row.
                with mock.patch.object(ost, "read_wrdata", read_wrdata):
                    overlapping.append(sweep.measure(traces, "base", 5.0, checks))
                return read_wrdata(path)

            with mock.patch.object(ost, "read_wrdata", read_after_base):
                capacitor = sweep.measure(traces, "cvddh40", 5.0, checks)
        self.assertGreater(alone["cvddh40"]["soa1_violations"], alone["base"]["soa1_violations"])
        self.assertEqual(overlapping, [alone["base"]])
        self.assertEqual(capacitor, alone["cvddh40"])

    def test_a_malformed_sample_fails_the_row_and_leaves_the_device_table(self):
        unit = "cvddh40__tt_27c_5.00v"
        lines = timing_trace().splitlines()
        fields = lines[30].split()
        fields[2] = "nan"
        lines[30] = " ".join(fields)
        table = ost.TRANSISTORS
        with tempfile.TemporaryDirectory() as scratch:
            out = Path(scratch)
            deck = out / f"{unit}.spice"
            deck.write_text(f"* {unit}\n.end\n")
            traces = out / "out" / unit / "traces"
            traces.mkdir(parents=True)
            (traces / "0.dat").write_text("\n".join(lines) + "\n")
            (out / "request.json").write_text(json.dumps({"decks": [{"id": unit, "deck": deck.name}]}))
            (out / "report.json").write_text(json.dumps({"units": [
                {"id": unit, "status": "pass", "deck_sha256": hashlib.sha256(deck.read_bytes()).hexdigest()}
            ]}))
            with mock.patch.object(ost, "read_wrdata", wraps=ost.read_wrdata) as read:
                sweep.tabulate(out, out / "table.csv")
            (row,) = _rows(out / "table.csv")
        self.assertEqual((row["point"], row["corner"], row["temp_c"], row["vddh_v"]), ("cvddh40", "tt", "27", "5.00"))
        self.assertRegex(row["worst_at"], r"^FAILED: 0\.dat:31: non-finite v\(\w+\) sample 'nan'$")
        self.assertEqual({column for column, value in row.items() if not value},
                         set(sweep.FIELDS) - {"point", "corner", "temp_c", "vddh_v", "worst_at"})
        read.assert_called_once()
        self.assertIs(ost.TRANSISTORS, table)


def _table(where) -> Path:
    """The one committed table whose rows satisfy ``where``."""
    found = [table for table in sorted(RESULTS.glob("*/table.csv")) if where(_rows(table))]
    if len(found) != 1:
        raise AssertionError(f"expected one table, found {[t.parent.name for t in found]}")
    return found[0]


def _main_table() -> Path:
    return _table(lambda rows: rows and all(r["corner"] == "tt" and r["temp_c"] == "27" for r in rows))


def _probe_table() -> Path:
    return _table(lambda rows: any(r["temp_c"] == "-40" for r in rows))


def _record_summary(path: Path) -> dict[str, str]:
    """``measure -> value`` from a record's per-measure ``min`` columns."""
    summary = {}
    for line in path.read_text().splitlines():
        found = re.match(r"^- `(\w+)`: min (-?[\d.]+e-?\d+|-?[\d.]+) \(@", line)
        if found:
            summary[found.group(1)] = found.group(2)
    return summary


class CommittedTablesTest(unittest.TestCase):
    def test_every_table_covers_its_request_with_measured_rows(self):
        tables = sorted(RESULTS.glob("*/table.csv"))
        self.assertTrue(tables, "no committed sweep table")
        dead_time_min = load(SIM_DIR / "output_stage").checks["t_dt_min_s"]["min"]
        for table in tables:
            request = json.loads((table.parent / "request.json").read_text())
            planned = sorted(sweep.parse_unit(deck["id"]) for deck in request["decks"])
            rows = _rows(table)
            with self.subTest(table=table.parent.name):
                self.assertEqual(
                    sorted((r["point"], r["corner"], r["temp_c"], r["vddh_v"]) for r in rows),
                    planned,
                )
                self.assertFalse([r["point"] for r in rows if r["worst_at"].startswith("FAILED")])
                self.assertEqual(
                    json.loads((table.parent / "report.json").read_text())["status"], "pass"
                )
                # The fails column must agree with the columns it summarizes.
                for r in rows:
                    failed = r["fails"].split()
                    self.assertEqual(
                        "t_dt_min_s" in failed, float(r["dt_min_ns"]) * 1e-9 < dead_time_min, r["point"]
                    )
                    self.assertEqual("soa_violations" in failed, int(r["soa1_violations"]) > 0, r["point"])

    def test_main_sweep_is_every_point_at_both_supplies(self):
        rows = _rows(_main_table())
        self.assertEqual(
            sorted((r["point"], r["vddh_v"]) for r in rows),
            sorted((name, f"{supply:.2f}") for name in sweep.POINTS for supply in sweep.SUPPLIES),
        )

    def test_base_control_reads_as_the_recorded_bench(self):
        # The compressed stimulus is only a comparison if its base control is
        # the recorded bench: same readings, to the table's printed precision.
        base = {r["vddh_v"]: r for r in _rows(_main_table()) if r["point"] == "base"}
        for supply, record in RECORDS.items():
            recorded = _record_summary(record)
            row = base[supply]
            with self.subTest(supply=supply):
                self.assertEqual(row["soa1_violations"], str(int(float(recorded["soa_violations"]))))
                self.assertEqual(row["over_5v5_count"], str(int(float(recorded["soa_violations"]))))
                self.assertEqual(row["soa3_violations"], str(int(float(recorded["soa_rail_violations"]))))
                self.assertEqual(row["worst_node"], "GNB")
                self.assertAlmostEqual(float(row["worst_v"]), float(row["gnb_peak_v"]), delta=5e-5)
                for column, measure in (
                    ("t_pd_ns", "t_pd_s"), ("t_r_ns", "t_r_s"), ("t_f_ns", "t_f_s"),
                    ("dt_min_ns", "t_dt_min_s"), ("t_pd_mismatch_ns", "t_pd_mismatch_s"),
                ):
                    self.assertEqual(row[column], f"{float(recorded[measure]) * 1e9:.3f}", column)

    def test_soa1_is_a_miss_at_however_low_the_reading_falls(self):
        # No point of the sweep brings SOA.1 at 5.50 V to zero: the count never
        # drops, and the worst reading stays above the 5.5 V limit.
        high = [r for r in _rows(_main_table()) if r["vddh_v"] == "5.50"]
        self.assertEqual({r["point"] for r in high}, set(sweep.POINTS))
        self.assertTrue(all(int(r["over_5v5_count"]) >= 111 for r in high))
        self.assertGreater(min(float(r["worst_v"]) for r in high), 5.5)
        self.assertTrue(all("soa_violations" in r["fails"] for r in high))
        nominal = [r for r in _rows(_main_table()) if r["vddh_v"] == "5.00" and r["point"] == "base"]
        self.assertEqual([r["fails"] for r in nominal], [""])

    def test_probe_backs_the_dead_time_the_design_note_cites(self):
        # This probe compared the original control against two MPX-only variants.
        probe = _rows(_probe_table())
        self.assertEqual(len(probe), 18)
        self.assertEqual(len({(r["corner"], r["temp_c"], r["vddh_v"]) for r in probe}), 6)
        rows = {(r["point"], r["corner"]): r for r in probe if r["temp_c"] == "-40"}
        self.assertEqual(set(rows), {
            (point, corner) for point in ("base", "mpx4.5", "mpx6")
            for corner in ("tt", "ff", "ss", "fs", "sf")
        })
        self.assertTrue(all("t_dt_min_s" not in r["fails"] for r in rows.values() if r["point"] == "base"))
        self.assertIn("t_dt_min_s", rows[("mpx4.5", "ff")]["fails"])
        self.assertTrue(all("t_dt_min_s" in r["fails"] for r in rows.values() if r["point"] == "mpx6"))
        self.assertLess(float(rows[("mpx4.5", "ff")]["worst_v"]), float(rows[("base", "ff")]["worst_v"]))


if __name__ == "__main__":
    unittest.main()
