"""Hermetic tests for the GNB sizing-sweep renderer
(``sim/output_stage_sweep/sweep.py``): the ``base`` control and the stimulus
time compression, on which every row of the sweep table depends.
"""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

SIM_DIR = Path(__file__).resolve().parents[1]
for path in (SIM_DIR, SIM_DIR / "output_stage_sweep"):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

import sweep  # noqa: E402
from harness import output_stage as ost  # noqa: E402

BENCH = SIM_DIR / "output_stage" / "testbench" / "output_stage_tb.spice"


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


if __name__ == "__main__":
    unittest.main()
