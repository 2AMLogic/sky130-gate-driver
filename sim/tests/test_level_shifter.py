"""Hermetic regressions for the level-shifter benches and extraction."""

import contextlib
import hashlib
import io
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from harness import level_shifter as ls
from harness.corners import CORNERS, PvtPoint
from harness.pdk import Pdk
from harness.runner import PointResult


class ComponentTests(unittest.TestCase):
    def test_settled_windows_reject_a_short_high_at_the_high_supply(self):
        t = [us * 1e-6 for us in (0, 1, 1.001, 1.1, 1.2, 3, 5.99, 6, 6.001, 6.1, 8, 10)]
        v = {
            "in": [0, 0, 1.62, 1.62, 1.62, 1.62, 1.62, 1.62, 0, 0, 0, 0],
            "out": [0, 0, 0.1, 5.49, 4.5, 4.5, 4.5, 4.5, 4.4, 0, 0, 0],
            "outb": [5.4, 5.4, 5.3, 0, 0, 0.3, 0.3, 0.3, 0.4, 5.4, 5.4, 5.4],
        }
        for node in ("i(vh)", "i(vl)", "i(vi)", "out_f"):
            v[node] = [0] * len(t)
        result = ls.powered(t, v, 1.62, 5.5)
        self.assertAlmostEqual(result["out_high_fraction"], 4.5 / 5.5)
        self.assertAlmostEqual(result["outb_low_v"], 0.3)
        self.assertEqual(result["out_low_v"], 0)
        self.assertAlmostEqual(result["outb_high_fraction"], 5.4 / 5.5)

    def test_off_rail_solution_is_reported_when_extraction_fails(self):
        with (
            patch.object(ls, "read_trace", return_value=([0, 1], {})),
            patch.object(ls, "powered", side_effect=ValueError("lh edges do not pair")),
        ):
            exports = [(Path("unused"), False, "logic")]
            for counts, message in (((0, 0, 42), "off-rail.*42 rail.*do not pair"), ((0, 0, 0), "^lh edges")):
                with patch.object(ls, "stress", return_value=counts):
                    with self.assertRaisesRegex(ValueError, message):
                        ls.evaluate(ls.LOGIC, exports, [], 1.8, 5.0, "")

    def test_independent_input_is_never_a_rail_tracking_exception(self):
        mos = ls.gd.Device("m", "in", "vddl", "0", "0")
        pins = {"vddl": "vddl", "vddh": "vddh"}
        groups = [(pins, [(mos, "nfet_01v8")], set())]
        v = {"0": [0, 0], "in": [0, 1.97], "vddl": [1.98, 1.98], "vddh": [5, 5]}
        # GD peaks at 1.98 on the independent input, GS at 1.97.
        # Only DS is wired directly across VDDL and ground.
        self.assertEqual(ls.stress([0, 1], v, groups), (2, 1, 0))
        v["vddl"] = [2, 2]
        self.assertEqual(ls.stress([0, 1], v, groups), (3, 0, 0))

    def test_signed_body_limits_follow_model_polarity_at_dc(self):
        # PMOS source/body can both be internal nodes. A body bias may fail
        # even when all four terminal differences have small magnitudes.
        pins = {"vddl": "vddl", "vddh": "vddh", "gnd": "0"}
        for model, body_v in (("nfet_g5v0d10v5", 0.05), ("pfet_g5v0d10v5", -0.05),
                              ("nfet_01v8", 0.31), ("pfet_01v8", -0.11)):
            with self.subTest(model=model):
                dut = f"XM GND GND GND WELL sky130_fd_pr__{model}"
                group = ls.terminals(dut, "xdut", pins)
                voltages = {"0": [0], "xdut.well": [body_v], "vddh": [5]}
                self.assertEqual(ls.stress([0], voltages, [(pins, group, set())], op=True), (1, 0, 0))

    def test_rail_check_grades_high_domain_nodes_only(self):
        tb = ls.load(ls.SIM_DIR / ls.LOGIC)
        groups = ls.instances(tb, ls.DUT_PATH.read_text())[:1]
        pins, devices, low = groups[0]
        self.assertEqual(low, {"vddl", "xdut.inb"})
        names = {pin for dev, _ in devices for _, a, b in dev.terminal_pairs() for pin in (a, b)}
        v = {name: [0.0] for name in names | {pins["vddh"], "0"}}
        # Settled .op with VDDL present and VDDH absent: INB follows VDDL.
        v["vddl"] = v["xdut.inb"] = [1.8]
        self.assertEqual(ls.stress([0], v, groups, op=True), (0, 0, 0))
        v["xdut.latb"] = [0.37]
        self.assertEqual(ls.stress([0], v, groups, op=True), (0, 0, 1))
        # INB still gets the terminal-stress check.
        v["xdut.latb"], v["xdut.inb"] = [0.0], [6.0]
        violations, _, rail = ls.stress([0], v, groups, op=True)
        self.assertGreater(violations, 0)
        self.assertEqual(rail, 0)

    def test_power_down_grades_the_whole_fall_through_its_endpoint(self):
        tb = ls.load(ls.SIM_DIR / ls.POWERDOWN)
        groups = ls.instances(tb, ls.DUT_PATH.read_text())
        deck, _ = ls.exporting(tb, groups, Path("unused"))
        names = next(x for x in deck.analyses if x.startswith("wrdata")).split()[2:]
        t = [0, ls.FALL_START_S, ls.FALL_END_S]
        v = {name.removeprefix("v(").removesuffix(")"): [0.0] * 3 for name in names}
        v["0"] = [0.0] * 3
        v["vddh"] = [0, ls.FALL_PEAK_V, 0]
        v["xdut.latb"] = [0, 5.4, 0.37]
        v["xlow.mid"] = [0, 0, -0.3]
        result = ls.power_down(t, v, groups)
        self.assertAlmostEqual(result["latb_fall_over_v"], 0.37)
        self.assertAlmostEqual(result["fall_under_v"], 0.3)
        self.assertEqual(set(result) - set(tb.measure), set())
        with self.assertRaisesRegex(ValueError, "intended fall"):
            ls.power_down(t[:2], v, groups)

    def test_cross_supplies_and_captured_bias_ports(self):
        for vh, vl in ((4.5, 1.98), (5.5, 1.62)):
            point = PvtPoint(CORNERS["tt"], 27, vh)
            self.assertEqual(ls.supply_pair(point, True), vl)
            self.assertNotEqual(ls.supply_pair(point, False), vl)
        tb = ls.load(ls.SIM_DIR / ls.FAILSAFE)
        groups = ls.instances(tb, ls.DUT_PATH.read_text())
        self.assertEqual([pins["in"] for pins, _, _ in groups], ["in", "in_f", "in_dc"])
        self.assertTrue(all(pins["vddl"] == "0" for pins, _, _ in groups))
        self.assertTrue(all(len(group) == 9 for _, group, _ in groups))

    def test_op_and_transient_trace_shapes(self):
        with tempfile.TemporaryDirectory() as tmp:
            trace = Path(tmp, "test.dat")
            trace.write_text("v(vddh) v(vddh) i(vh)\n5 5 -1e-6\n")
            self.assertEqual(ls.read_trace(trace, True)[1]["i(vh)"], [-1e-6])
            with self.assertRaises(ValueError):
                ls.read_trace(trace, False)
            trace.write_text("time v(out) i(vh)\n0 0 1e-6\n1e-9 0\n")
            with self.assertRaisesRegex(ValueError, "incomplete"):
                ls.read_trace(trace, False)
            # Unequally spaced samples require a time-weighted current.
            self.assertEqual(ls.mean_current([0, 2, 8], [-4, 0, 0]), 0.5)

    def test_a_local_grid_is_refused(self):
        with patch.dict(ls.os.environ, clear=True):
            with self.assertRaisesRegex(ValueError, "batch fleet"):
                ls.run(ls.LOGIC, write=False)

    def test_vddh_is_exported_without_a_mos_terminal_on_it(self):
        tb = ls.load(ls.SIM_DIR / ls.FAILSAFE)
        groups = ls.instances(tb, ls.DUT_PATH.read_text())
        deck, _ = ls.exporting(tb, groups, Path("unused"))
        writes = [line for line in deck.analyses if line.startswith("wrdata")]
        self.assertTrue(writes)
        self.assertTrue(all("v(vddh)" in line.split() for line in writes))

    def test_each_bench_initializes_vhi_for_every_level_shifter_instance(self):
        dut = ls.DUT_PATH.read_text()
        for slug, rail in ((ls.LOGIC, "{vdd_val}"), (ls.FAILSAFE, "{ls_target}"), (ls.POWERDOWN, "0")):
            with self.subTest(bench=slug):
                tb = ls.load(ls.SIM_DIR / slug)
                instances = {
                    device.name.split(".", 1)[0]
                    for _, devices, _ in ls.instances(tb, dut)
                    for device, _ in devices
                }
                guesses = []
                for line in tb.captured_netlist().decode().lower().splitlines():
                    if line.lstrip().startswith(".nodeset "):
                        guesses.extend(word for word in line.split()[1:] if ".vhi)=" in word)
                self.assertCountEqual(guesses, [f"v({instance}.vhi)={rail}" for instance in instances])

    def test_disposable_and_written_runs_grade_the_same_failed_limit(self):
        def simulated(tb, pdk, point, work, *, num_threads, log_dir, extra_subckts):
            work.mkdir()
            log = (log_dir or work) / "nominal.log"
            log.write_text("successful simulation")
            return PointResult(point, "ok", log_path=log)

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            bench = root / ls.LOGIC
            shutil.copytree(ls.SIM_DIR / ls.LOGIC / "testbench", bench / "testbench")
            pdk = Pdk("sky130", root, "sky130A", "fixture", "library.spice")
            pdk.model_lib.write_text("dummy library")
            measurements = dict.fromkeys(ls.load(bench).measure, 0.0)
            measurements.update(out_high_fraction=1, outb_high_fraction=1, soa_rail_violations=42)
            common = io.StringIO()
            with (
                patch.object(ls, "SIM_DIR", root),
                patch.object(ls, "find_pdk", return_value=pdk),
                patch.object(ls, "ngspice_version", return_value="ngspice-47"),
                patch.object(ls, "run_point", side_effect=simulated),
                patch.object(ls, "evaluate", return_value=measurements),
                contextlib.redirect_stdout(io.StringIO()),
                contextlib.redirect_stderr(common),
            ):
                self.assertEqual(ls.run(ls.LOGIC, write=False, nominal=True), 1)
                self.assertFalse((bench / "records").exists())
                self.assertEqual(ls.run(ls.LOGIC, write=True, nominal=True), 1)
            self.assertEqual(common.getvalue().count("soa_rail_violations max=0 (got 42)"), 2)
            (record,) = (bench / "records").glob("*.md")
            md = record.read_text()
            for field in (
                "**Status**: fail",
                "library.spice",
                "**Sections**: tt",
                "**Seed**:",
                hashlib.sha256(pdk.model_lib.read_bytes()).hexdigest(),
                hashlib.sha256(ls.DUT_PATH.read_bytes()).hexdigest(),
            ):
                self.assertIn(field, md)


if __name__ == "__main__":
    unittest.main()
