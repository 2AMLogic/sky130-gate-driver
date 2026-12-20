"""Hermetic tests for the output-stage bench layer (``sim/harness/output_stage.py``).

No ngspice, no PDK, no ``klt``: the DT.1 extractor and the per-edge charge
helper are proven on synthetic traces with analytically known answers, the
SOA device table is checked against the committed DUT netlist, and every bench
manifest is loaded through the generic validator.
"""

from __future__ import annotations

import re
import sys
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
SIM_DIR = REPO_ROOT / "sim"
if str(SIM_DIR) not in sys.path:
    sys.path.insert(0, str(SIM_DIR))

from harness import corners as corners_mod  # noqa: E402
from harness import gate_driver as gd  # noqa: E402
from harness import output_stage as ost  # noqa: E402
from harness import report as report_mod  # noqa: E402
from harness import runner as runner_mod  # noqa: E402
from harness import testbench as tb_mod  # noqa: E402

DUT = REPO_ROOT / "design" / "output_stage.spice"
GND = "0"


def ramp(t, t_start, t_stop, v_from, v_to):
    """Piecewise-linear ramp from ``v_from`` to ``v_to`` between two times."""
    out = []
    for x in t:
        if x <= t_start:
            out.append(v_from)
        elif x >= t_stop:
            out.append(v_to)
        else:
            out.append(v_from + (v_to - v_from) * (x - t_start) / (t_stop - t_start))
    return out


def gate_traces(pairs):
    """Time axis and the two gate drives from ``((gn_or_gp, t_from, t_to), ...)``.

    Each entry toggles its drive over the window ``t_from`` .. ``t_to``. Both
    start at 5 V, the IN-low state (pull-down on, pull-up off).
    """
    t = [k * 1e-11 for k in range(0, 8001)]
    values = {"gn": [5.0] * len(t), "gp": [5.0] * len(t)}
    level = {"gn": 5.0, "gp": 5.0}
    for gate, t_from, t_to in pairs:
        start = level[gate]
        target = 5.0 - start
        level[gate] = target
        for index, x in enumerate(t):
            if x >= t_from:
                if x >= t_to:
                    values[gate][index] = target
                else:
                    values[gate][index] = start + (target - start) * (x - t_from) / (t_to - t_from)
    return t, values["gn"], values["gp"]


class GateDeadTime(unittest.TestCase):
    def test_break_before_make_both_edges(self):
        t, gn, gp = gate_traces([("gn", 10e-9, 11e-9), ("gp", 14e-9, 15e-9),
                                 ("gp", 50e-9, 51e-9), ("gn", 53e-9, 54e-9)])
        transitions = ost.gate_dead_time(t, gn, gp, vddh=5.0)
        self.assertEqual(len(transitions), 2)
        first, second = transitions
        self.assertEqual((first.off_gate, first.on_gate, first.direction), ("gn", "gp", "fall"))
        self.assertAlmostEqual(first.t_off, 10.5e-9)
        self.assertAlmostEqual(first.t_on, 14.5e-9)
        self.assertAlmostEqual(first.t_dt, 4.0e-9)
        self.assertFalse(first.overlaps)
        self.assertEqual((second.off_gate, second.on_gate, second.direction), ("gp", "gn", "rise"))
        self.assertAlmostEqual(second.t_off, 50.5e-9)
        self.assertAlmostEqual(second.t_on, 53.5e-9)
        self.assertAlmostEqual(second.t_dt, 3.0e-9)

    def test_levels_follow_the_supplied_rail(self):
        t, gn, gp = gate_traces([("gn", 10e-9, 11e-9), ("gp", 14e-9, 15e-9)])
        gn = [v * 1.1 for v in gn]
        gp = [v * 1.1 for v in gp]
        transitions = ost.gate_dead_time(t, gn, gp, vddh=5.5)
        self.assertAlmostEqual(transitions[0].t_dt, 4.0e-9)

    def test_make_before_break_is_a_negative_dead_time(self):
        t = [k * 1e-11 for k in range(0, 8001)]
        gn = ramp(t, 50e-9, 51e-9, 0.0, 5.0)
        gp = ramp(t, 53e-9, 54e-9, 0.0, 5.0)
        transitions = ost.gate_dead_time(t, gn, gp, vddh=5.0)
        self.assertEqual(len(transitions), 1)
        first = transitions[0]
        self.assertEqual((first.off_gate, first.on_gate, first.direction), ("gp", "gn", "rise"))
        self.assertAlmostEqual(first.t_dt, -3.0e-9)
        self.assertTrue(first.overlaps)

    def test_zero_dead_time_is_reported_as_zero(self):
        t = [k * 1e-11 for k in range(0, 8001)]
        gn = ramp(t, 50e-9, 51e-9, 0.0, 5.0)
        gp = ramp(t, 50e-9, 51e-9, 0.0, 5.0)
        self.assertAlmostEqual(ost.gate_dead_time(t, gn, gp, vddh=5.0)[0].t_dt, 0.0)

    def test_unpaired_crossings_are_refused(self):
        t, gn, gp = gate_traces([("gn", 10e-9, 11e-9), ("gp", 14e-9, 15e-9),
                                 ("gp", 50e-9, 51e-9), ("gp", 60e-9, 61e-9)])
        with self.assertRaises(gd.MissingCrossingError):
            ost.gate_dead_time(t, gn, gp, vddh=5.0)
        t, gn, gp = gate_traces([("gn", 10e-9, 11e-9)])
        with self.assertRaises(gd.MissingCrossingError):
            ost.gate_dead_time(t, gn, gp, vddh=5.0)
        with self.assertRaises(gd.MissingCrossingError):
            ost.gate_dead_time(t, [0.0] * len(t), [5.0] * len(t), vddh=5.0)

    def test_malformed_traces_are_refused(self):
        t, gn, gp = gate_traces([("gn", 10e-9, 11e-9), ("gp", 14e-9, 15e-9)])
        with self.assertRaises(gd.TraceError):
            ost.gate_dead_time(t, gn[:-1], gp, vddh=5.0)
        with self.assertRaises(gd.TraceError):
            ost.gate_dead_time(t, [float("nan")] + gn[1:], gp, vddh=5.0)
        with self.assertRaises(gd.TraceError):
            ost.gate_dead_time(t, gn, gp, vddh=0.0)


class EdgeCharge(unittest.TestCase):
    def setUp(self):
        self.t = [k * 1e-10 for k in range(0, 1001)]  # 0 .. 100 ns

    def test_load_charge_and_no_shoot_through(self):
        i_up = [1.0 if 20e-9 <= x <= 25e-9 else 0.0 for x in self.t]
        edge = gd.Edge("lh", 10e-9, 22.5e-9, 20e-9, 25e-9)
        q_st, q_load = ost.edge_charge(self.t, edge, i_up, [0.0] * len(self.t))
        self.assertAlmostEqual(q_st, 0.0)
        self.assertAlmostEqual(q_load, 5e-9)
        self.assertAlmostEqual(q_load / (ost.LOAD_F * 5.0), 1.0)

    def test_simultaneous_conduction_is_shoot_through(self):
        i_up = [1.0 if 20e-9 <= x <= 25e-9 else 0.0 for x in self.t]
        i_down = [0.5 if 21e-9 <= x <= 22e-9 else 0.0 for x in self.t]
        edge = gd.Edge("lh", 10e-9, 22.5e-9, 20e-9, 25e-9)
        q_st, _ = ost.edge_charge(self.t, edge, i_up, i_down)
        self.assertAlmostEqual(q_st, 0.5e-9)

    def test_falling_edge_reads_the_pull_down(self):
        i_down = [2.0 if 20e-9 <= x <= 22.5e-9 else 0.0 for x in self.t]
        edge = gd.Edge("hl", 10e-9, 21e-9, 20e-9, 22.5e-9)
        q_st, q_load = ost.edge_charge(self.t, edge, [0.0] * len(self.t), i_down)
        self.assertAlmostEqual(q_st, 0.0)
        self.assertAlmostEqual(q_load, 5e-9)

    def test_window_is_clamped_to_the_trace(self):
        edge = gd.Edge("lh", 95e-9, 97e-9, 96e-9, 99e-9)
        q_st, _ = ost.edge_charge(self.t, edge, [0.0] * len(self.t), [0.0] * len(self.t))
        self.assertEqual(q_st, 0.0)


class DeviceTable(unittest.TestCase):
    def cards(self, text):
        found = {}
        for match in re.finditer(r"^X(\S+) (\S+) (\S+) (\S+) (\S+) sky130_fd_pr__(n|p)fet_g5v0d10v5\b", text, re.M):
            found[match.group(1).upper()] = tuple(node.upper() for node in match.group(2, 3, 4, 5))
        return found

    def test_table_matches_the_committed_netlist(self):
        text = DUT.read_text()
        self.assertIn(".subckt output_stage IN EN VDDH GND OUT", text)
        cards = self.cards(text)
        self.assertEqual(len(cards), 22)
        self.assertEqual({ref: (d, g, s, b) for ref, g, d, s, b in ost.TRANSISTORS}, cards)
        self.assertTrue(all(body in ("GND", "VDDH") for _, _, _, _, body in ost.TRANSISTORS))

    def test_dut_has_no_sources_or_switches(self):
        text = DUT.read_text()
        body = text[text.index(".subckt"):text.index(".ends")]
        self.assertFalse(re.search(r"^[VIERGHK]", body, re.M))

    def test_every_terminal_is_exported(self):
        for slug in ost.INSTANCES:
            names = set(ost.node_names(slug))
            for instance in ost.INSTANCES[slug]:
                for device in ost.devices(slug, instance):
                    for _, a, b in device.terminal_pairs():
                        for node in (a, b):
                            self.assertTrue(node == GND or node in names, (slug, node))

    def test_nodes_are_mapped_once_per_instance(self):
        table = {d.name: d for d in ost.devices("output_stage", "xdrv")}
        self.assertEqual((table["xdrv.MNNA"].gate, table["xdrv.MNNA"].drain, table["xdrv.MNNA"].body),
                         ("indrv", "xdrv.n1", GND))
        self.assertEqual((table["xdrv.MP1"].gate, table["xdrv.MP1"].drain, table["xdrv.MP1"].source,
                          table["xdrv.MP1"].body), ("xdrv.gp", "outdrv", "vddh", "vddh"))
        self.assertEqual(table["xdrv.MNGA"].source, "xdrv.g1m")

    def test_soasummaries_use_supplied_limits(self):
        t = [0.0, 1e-9, 2e-9]
        traces = {"vddh": [5.0, 5.0, 5.0], GND: [0.0] * 3}
        for name in ost.node_names("output_stage_nc3"):
            traces.setdefault(name, [0.0] * 3)
        self.assertEqual(ost.soa_summary(t, traces, "output_stage_nc3", "xnc3"), (0, 0))
        traces["innc3"] = [0.0, 0.0, 6.0]
        violations, off_rail = ost.soa_summary(t, traces, "output_stage_nc3", "xnc3")
        self.assertGreater(violations, 0)
        self.assertGreater(off_rail, 0)


class Export(unittest.TestCase):
    def test_let_vectors(self):
        self.assertEqual(ost.let_vectors(("tran 1n 2n", "let a = 1", "let b_c = a + 1", "print x")), ["a", "b_c"])

    def test_export_appends_one_wrdata_line_after_the_lets(self):
        tb = tb_mod.load(SIM_DIR / "output_stage")
        deck_tb, count = ost.exporting(tb, Path("/tmp/x/traces"))
        self.assertEqual(count, 1)
        lines = deck_tb.analyses
        self.assertTrue(lines[-1].startswith("wrdata /tmp/x/traces/0.dat "))
        self.assertEqual(lines[-2].split()[0], "let")
        exported = lines[-1].split()[2:]
        for name in ost.node_names("output_stage") + ost.let_vectors(tb.analyses):
            self.assertIn(f"v({name})" if not name.startswith(("ip_", "in_")) else name, exported)

    def test_export_refuses_two_analyses(self):
        tb = tb_mod.load(SIM_DIR / "output_stage")
        two = tb.__class__(**{**tb.__dict__, "analyses": ("tran 1n 2n", "tran 2n 4n")})
        with self.assertRaises(ost.BenchError):
            ost.exporting(two, Path("/tmp/x/traces"))


class Manifests(unittest.TestCase):
    def test_every_manifest_loads(self):
        for slug in ost.INSTANCES:
            tb = tb_mod.load(SIM_DIR / slug)
            self.assertEqual(tb.nominal_supply_v, 5.0)
            self.assertEqual(tb.options, ("method=gear",))
            self.assertTrue(set(tb.checks) <= set(tb.measure), slug)
            self.assertTrue(all(expr == "0" for expr in tb.measure.values()), slug)
            self.assertTrue(all(name in tb.measure for name in ("soa_violations", "soa_rail_violations")))

    def test_nc3_declares_itself_a_variant(self):
        tb = tb_mod.load(SIM_DIR / "output_stage_nc3")
        self.assertTrue(tb.netlist_provenance.startswith("schematic ("))
        self.assertIn("expected to FAIL", tb.claim)

    def test_limits_are_the_spec_n0_column(self):
        checks = tb_mod.load(SIM_DIR / "output_stage").checks
        self.assertEqual(checks["t_pd_s"]["max"], 25e-9)
        self.assertEqual(checks["t_r_s"]["max"], 20e-9)
        self.assertEqual(checks["t_f_s"]["max"], 20e-9)
        self.assertEqual(checks["t_pd_mismatch_s"]["max"], 5e-9)
        self.assertEqual(checks["t_dt_min_s"]["min"], 2e-9)
        self.assertEqual(checks["q_st_lh_c"]["max"], 0.25e-9)
        self.assertEqual(checks["out_peak_en0_v"]["max"], 0.2)
        forced = tb_mod.load(SIM_DIR / "output_stage_forced").checks
        self.assertEqual(forced["i_peak_source_a"]["min"], 0.30)
        self.assertEqual(forced["i_peak_sink_a"]["min"], 0.25)
        self.assertEqual(forced["r_on_pullup_ohm"]["max"], 10)
        self.assertEqual(forced["r_on_pulldown_ohm"]["max"], 10)

    def test_a_zero_dead_time_fails_the_manifest_bounds(self):
        checks = tb_mod.load(SIM_DIR / "output_stage_nc3").checks
        point = corners_mod.PvtPoint(corner=corners_mod.CORNERS["tt"], temp_c=27.0, vdd=5.0)
        results = [runner_mod.PointResult(point=point, status="ok", measurements={
            "t_dt_min_s": -0.4e-9, "gate_overlap_count": 1.0, "q_st_hl_c": 0.6e-9, "q_st_lh_c": 0.0,
            "t_pd_s": 9e-9, "t_r_s": 9e-9, "t_f_s": 8e-9, "soa_violations": 0.0, "soa_rail_violations": 0.0,
        })]
        names = list(checks)
        summary = report_mod.summarize(results, names)
        failures = report_mod.evaluate_checks(checks, results, summary, {})
        self.assertEqual(sorted({f["measurement"] for f in failures}),
                         ["gate_overlap_count", "q_st_hl_c", "t_dt_min_s"])


if __name__ == "__main__":
    unittest.main()
