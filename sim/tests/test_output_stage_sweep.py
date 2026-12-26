"""Hermetic tests for the GNB sizing sweep (``sim/output_stage_sweep/sweep.py``):
the ``base`` control and the stimulus time compression, on which every row of
the sweep tables depends, and the committed tables themselves, on which
``design/output_stage.md`` rests.
"""

from __future__ import annotations

import csv
import json
import re
import sys
import unittest
from pathlib import Path

SIM_DIR = Path(__file__).resolve().parents[1]
for path in (SIM_DIR, SIM_DIR / "output_stage_sweep"):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

import sweep  # noqa: E402
from harness import output_stage as ost  # noqa: E402
from harness.corners import build_grid, resolve_corners  # noqa: E402
from harness.testbench import load  # noqa: E402

BENCH = SIM_DIR / "output_stage" / "testbench" / "output_stage_tb.spice"
RESULTS = SIM_DIR / "output_stage_sweep" / "results"
#: The two records the design note cites for the committed design.
RECORDS = {
    "5.50": SIM_DIR / "output_stage" / "records" / "20261220-084952-ba4317e.md",
    "5.00": SIM_DIR / "output_stage" / "records" / "20261220-084914-385f0fa.md",
}


class BaseControlTest(unittest.TestCase):
    def test_base_is_the_committed_dut(self):
        # Fails after a schematic change: update BASE_WIDTHS (and the capacitor
        # handling in variant) so that "base" is still a meaningful control.
        committed = ost.read_dut()[0]
        self.assertEqual(sweep.variant(committed.decode(), "base").encode(), committed)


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
        for corner, temp, supply in (("tt", 27.0, 5.5), ("ff", -40.0, 5.5), ("ss", 125.0, 4.5)):
            point = build_grid(resolve_corners([corner]), [temp], [supply])[0]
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
                    sorted((r["point"], r["corner"], float(r["temp_c"]), float(r["vddh_v"])) for r in rows),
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
        # Every candidate that lowers the excursion while passing DT.1 at tt
        # fails it at a cold fast corner; the committed design passes at each.
        rows = {(r["point"], r["corner"]): r for r in _rows(_probe_table()) if r["temp_c"] == "-40"}
        self.assertEqual(sorted(rows), sorted((p, c) for p in ("base", "mpx4.5", "mpx6")
                                              for c in ("tt", "ff", "ss", "fs", "sf")))
        self.assertTrue(all("t_dt_min_s" not in r["fails"] for r in rows.values() if r["point"] == "base"))
        self.assertIn("t_dt_min_s", rows[("mpx4.5", "ff")]["fails"])
        self.assertTrue(all("t_dt_min_s" in r["fails"] for r in rows.values() if r["point"] == "mpx6"))
        self.assertLess(float(rows[("mpx4.5", "ff")]["worst_v"]), float(rows[("base", "ff")]["worst_v"]))


if __name__ == "__main__":
    unittest.main()
