"""Hermetic tests for the output-stage bench layer (``sim/harness/output_stage.py``).

No ngspice, no PDK, no ``klt``: the DT.1 extractor and the per-edge charge
helper are proven on synthetic traces with analytically known answers, the
SOA device table is checked against the committed DUT netlist, and every bench
manifest is loaded through the generic validator.
"""

from __future__ import annotations

import datetime
import hashlib
import io
import json
import re
import shutil
import sys
import tempfile
import unittest
from contextlib import contextmanager, redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import patch

REPO_ROOT = Path(__file__).resolve().parents[2]
SIM_DIR = REPO_ROOT / "sim"
if str(SIM_DIR) not in sys.path:
    sys.path.insert(0, str(SIM_DIR))

from harness import corners as corners_mod  # noqa: E402
from harness import gate_driver as gd  # noqa: E402
from harness import output_stage as ost  # noqa: E402
from harness.pdk import Pdk  # noqa: E402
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


def timing_trace(overlap_on_enable=False) -> str:
    """A ``wrdata`` export of the synthetic 5 V timing bench, one sample per ns.

    Each path switches once in each direction. The ideal 5 nC edges carry 1 A
    for 5 ns. One excess and one deficit are planted on each path.
    """
    slug = "output_stage"
    tb = tb_mod.load(SIM_DIR / slug)
    nodes = ost.node_names(slug)
    currents = ost.let_vectors(tb.analyses)
    lines = [" ".join(["time", *(f"v({node})" for node in nodes), *currents])]
    for ns in range(101):
        samples = dict.fromkeys(nodes, 0.0)
        samples.update({
            "vddh": 5.0, "indrv": 5.0 * (20 <= ns < 70), "enenr": 5.0 * (20 <= ns < 70),
            "outdrv": 5.0 * (24 <= ns < 75), "outenr": 5.1 if 28 <= ns < 83 else -0.1,
            "xdrv.gn": 0.0 if 20 <= ns < 74 else 5.0, "xdrv.gp": 0.0 if 23 <= ns < 71 else 5.0,
            "xenr.gn": 0.0 if 24 <= ns < 81 else 5.0, "xenr.gp": 0.0 if 29 <= ns < 77 else 5.0,
            "ip_xdrv": 1.10 * (24 <= ns < 29), "in_xdrv": 0.95 * (75 <= ns < 80),
            "ip_xenr": 0.90 * (28 <= ns < 33), "in_xenr": 1.05 * (83 <= ns < 88),
        })
        if overlap_on_enable:
            samples["xenr.gn"], samples["xenr.gp"] = samples["xenr.gp"], samples["xenr.gn"]
        lines.append(" ".join([str(ns * 1e-9), *(str(samples[name]) for name in nodes + currents)]))
    return "\n".join(lines) + "\n"


class GateDeadTime(unittest.TestCase):
    def test_break_before_make_both_edges(self):
        t, gn, gp = gate_traces([("gn", 10e-9, 11e-9), ("gp", 14e-9, 15e-9),
                                 ("gp", 50e-9, 51e-9), ("gn", 53e-9, 54e-9)])
        transitions = ost.gate_dead_time(t, gn, gp, vddh=5.0)
        self.assertEqual(len(transitions), 2)
        first, second = transitions
        self.assertEqual((first.off_gate, first.on_gate, first.direction), ("gn", "gp", "fall"))
        self.assertAlmostEqual(first.t_off * 1e9, 10.5)
        self.assertAlmostEqual(first.t_on * 1e9, 14.5)
        self.assertAlmostEqual(first.t_dt * 1e9, 4.0)
        self.assertFalse(first.overlaps)
        self.assertEqual((second.off_gate, second.on_gate, second.direction), ("gp", "gn", "rise"))
        self.assertAlmostEqual(second.t_off * 1e9, 50.5)
        self.assertAlmostEqual(second.t_on * 1e9, 53.5)
        self.assertAlmostEqual(second.t_dt * 1e9, 3.0)

    def test_levels_follow_the_supplied_rail(self):
        t, gn, gp = gate_traces([("gn", 10e-9, 11e-9), ("gp", 14e-9, 15e-9)])
        gn = [v * 1.1 for v in gn]
        gp = [v * 1.1 for v in gp]
        transitions = ost.gate_dead_time(t, gn, gp, vddh=5.5)
        self.assertAlmostEqual(transitions[0].t_dt * 1e9, 4.0)

    def test_make_before_break_is_a_negative_dead_time(self):
        t = [k * 1e-11 for k in range(0, 8001)]
        gn = ramp(t, 50e-9, 51e-9, 0.0, 5.0)
        gp = ramp(t, 53e-9, 54e-9, 0.0, 5.0)
        transitions = ost.gate_dead_time(t, gn, gp, vddh=5.0)
        self.assertEqual(len(transitions), 1)
        first = transitions[0]
        self.assertEqual((first.off_gate, first.on_gate, first.direction), ("gp", "gn", "rise"))
        self.assertAlmostEqual(first.t_dt * 1e9, -3.0)
        self.assertTrue(first.overlaps)

    def test_zero_dead_time_is_reported_as_zero(self):
        t = [k * 1e-11 for k in range(0, 8001)]
        gn = ramp(t, 50e-9, 51e-9, 0.0, 5.0)
        gp = ramp(t, 50e-9, 51e-9, 0.0, 5.0)
        self.assertEqual(ost.gate_dead_time(t, gn, gp, vddh=5.0)[0].t_dt, 0.0)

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
        i_up = [float(200 <= k < 250) for k in range(len(self.t))]
        edge = gd.Edge("lh", 10e-9, 22.5e-9, 20e-9, 25e-9)
        q_st, q_load = ost.edge_charge(self.t, edge, i_up, [0.0] * len(self.t))
        self.assertEqual(q_st, 0.0)
        self.assertAlmostEqual(q_load * 1e12, 5000.0)
        self.assertAlmostEqual(q_load / (ost.LOAD_F * 5.0), 1.0)

    def test_simultaneous_conduction_is_shoot_through(self):
        i_up = [float(200 <= k < 250) for k in range(len(self.t))]
        i_down = [0.5 if 210 <= k < 220 else 0.0 for k in range(len(self.t))]
        edge = gd.Edge("lh", 10e-9, 22.5e-9, 20e-9, 25e-9)
        q_st, _ = ost.edge_charge(self.t, edge, i_up, i_down)
        self.assertAlmostEqual(q_st * 1e12, 500.0)

    def test_falling_edge_reads_the_pull_down(self):
        i_down = [2.0 if 200 <= k < 225 else 0.0 for k in range(len(self.t))]
        edge = gd.Edge("hl", 10e-9, 21e-9, 20e-9, 22.5e-9)
        q_st, q_load = ost.edge_charge(self.t, edge, [0.0] * len(self.t), i_down)
        self.assertEqual(q_st, 0.0)
        self.assertAlmostEqual(q_load * 1e12, 5000.0)

    def test_window_is_clamped_to_the_trace(self):
        edge = gd.Edge("lh", 95e-9, 97e-9, 96e-9, 99e-9)
        q_st, _ = ost.edge_charge(self.t, edge, [0.0] * len(self.t), [0.0] * len(self.t))
        self.assertEqual(q_st, 0.0)


class DeviceTable(unittest.TestCase):
    def cards(self, text):
        found = {}
        for match in re.finditer(r"^X(\S+) (\S+) (\S+) (\S+) (\S+) sky130_fd_pr__(n|p)fet_g5v0d10v5\b", text, re.M):
            found[match.group(1).upper()] = tuple(node.upper() for node in match.group(2, 3, 4, 5))
            self.assertEqual(match.group(5).upper(), "GND" if match.group(6) == "n" else "VDDH")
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

    def test_soasummary_detects_forward_body_bias_within_rail_margin(self):
        t = [0.0, 1e-9, 2e-9]
        traces = dict.fromkeys(ost.node_names("output_stage"), [0.0] * 3)
        traces.update({"vddh": [5.0] * 3, GND: [0.0] * 3})
        self.assertEqual(ost.soa_summary(t, traces, "output_stage", "xdrv"), (0, 0))
        traces["xdrv.n1m"] = [0.0, -0.125, 0.0]
        self.assertEqual(ost.soa_summary(t, traces, "output_stage", "xdrv"), (1, 0))


class Export(unittest.TestCase):
    def test_malformed_nonblank_rows_are_rejected_at_the_source_line(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "0.dat"
            for bad in ("1e-9 6", "1e-9 6 5 0", "1e-9 6 invalid", "1e-9 nan 5", "inf 6 5"):
                with self.subTest(row=bad):
                    path.write_text(f"time v(out) v(vddh)\n0 0 5\n\n{bad}\n2e-9 0 5\n")
                    with self.assertRaisesRegex(ost.BenchError, r"0\.dat:4:"):
                        ost.read_wrdata(path)

    def test_let_vectors(self):
        self.assertEqual(ost.let_vectors(("tran 1n 2n", "let a = 1", "let b_c = a + 1", "print x")), ["a", "b_c"])

    def test_export_appends_one_wrdata_line_after_the_lets(self):
        tb = tb_mod.load(SIM_DIR / "output_stage")
        deck_tb, count = ost.exporting(tb, "traces")
        self.assertEqual(count, 1)
        lines = deck_tb.analyses
        self.assertTrue(lines[-1].startswith("wrdata traces/0.dat "))
        self.assertEqual(lines[-2].split()[0], "let")
        exported = lines[-1].split()[2:]
        for name in ost.node_names("output_stage") + ost.let_vectors(tb.analyses):
            self.assertIn(f"v({name})" if not name.startswith(("ip_", "in_")) else name, exported)

    def test_export_path_is_one_argument_even_in_a_spaced_checkout(self):
        tb = tb_mod.load(SIM_DIR / "output_stage")
        self.assertEqual(ost.exporting(tb, "traces")[0].analyses[-1].split()[1], "traces/0.dat")
        with self.assertRaises(ost.BenchError):
            ost.exporting(tb, "gate driver/traces")

    def test_dut_is_captured_once_for_deck_and_digest(self):
        with tempfile.TemporaryDirectory() as tmp:
            dut = Path(tmp) / "dut.spice"
            dut.write_text(".subckt a b\n.ends\n")
            with patch.object(ost, "DUT_PATH", dut):
                data, digest = ost.read_dut()
                lines = ost.dut_lines_from(data)
                dut.write_text(".subckt a b\nR1 a b 1\n.ends\n")
            self.assertEqual(lines(None), [".subckt a b\n.ends"])
            self.assertEqual(digest, hashlib.sha256(data).hexdigest())
            self.assertNotEqual(digest, hashlib.sha256(dut.read_bytes()).hexdigest())

    def test_export_refuses_two_analyses(self):
        tb = tb_mod.load(SIM_DIR / "output_stage")
        two = tb.__class__(**{**tb.__dict__, "analyses": ("tran 1n 2n", "tran 2n 4n")})
        with self.assertRaises(ost.BenchError):
            ost.exporting(two, "traces")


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
            "q_rise_frac_min": 1.0, "q_rise_frac_max": 1.0, "q_fall_frac_min": 1.0, "q_fall_frac_max": 1.0,
            "t_pd_s": 9e-9, "t_r_s": 9e-9, "t_f_s": 8e-9, "soa_violations": 0.0, "soa_rail_violations": 0.0,
        })]
        names = list(checks)
        summary = report_mod.summarize(results, names)
        failures = report_mod.evaluate_checks(checks, results, summary, {})
        self.assertEqual(sorted({f["measurement"] for f in failures}),
                         ["gate_overlap_count", "q_st_hl_c", "t_dt_min_s"])


class ComponentBench(unittest.TestCase):
    def test_same_second_runs_keep_their_traces_and_apply_limits_in_both_modes(self):
        slug = "output_stage_forced"
        paths = []
        passing = {"i_peak_source_a": 0.6, "i_peak_sink_a": 0.6, "r_on_pullup_ohm": 4.5,
                   "r_on_pulldown_ohm": 4.4, "soa_violations": 0.0, "soa_rail_violations": 0.0}

        def simulate(deck_tb, pdk, point, workdir, **kwargs):
            self.assertEqual((point.corner.name, point.temp_c, point.vdd), ("tt", 27, 5.0))
            exported = deck_tb.analyses[-1].split()[1]
            self.assertEqual(exported, "traces/0.dat")  # relative to ngspice's cwd
            path = workdir / exported
            paths.append(path)
            path.write_text(str(len(paths)))
            return runner_mod.PointResult(point, status="ok")

        instant = datetime.datetime(2026, 1, 1, tzinfo=datetime.timezone.utc)
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            shutil.copytree(SIM_DIR / slug / "testbench", root / slug / "testbench")
            (root / "model.lib").touch()
            pdk = Pdk("fixture", root, "fixture", "test", "model.lib")
            with (
                patch.object(ost, "SIM_DIR", root),
                patch.object(ost, "find_pdk", return_value=pdk),
                patch.object(ost.cli, "ngspice_version", return_value="ngspice-47"),
                patch.object(ost, "run_point", side_effect=simulate),
                patch.object(ost, "evaluate") as evaluate,
                patch.object(datetime, "datetime", wraps=datetime.datetime) as clock,
                redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()) as errors,
            ):
                clock.now.return_value = instant
                for write in (False, True):
                    for violations in (0, 1):
                        evaluate.return_value = {**passing, "soa_violations": float(violations)}
                        self.assertEqual(ost.run(slug, write=write, subset_reason="fixture"), violations)
                    if not write:
                        self.assertFalse((root / slug / "corners").exists())
                        self.assertFalse((root / slug / "records").exists())
            self.assertEqual(errors.getvalue().count("FAIL: soa_violations"), 2)
            self.assertEqual([path.read_text() for path in paths], ["1", "2", "3", "4"])
            self.assertEqual(len(list((root / slug / "records").glob("*.md"))), 2)

    def test_pdk_revision_is_pinned_and_a_switch_blocks_the_record(self):
        slug = "output_stage_forced"
        passing = {"i_peak_source_a": 0.6, "i_peak_sink_a": 0.6, "r_on_pullup_ohm": 4.5,
                   "r_on_pulldown_ohm": 4.4, "soa_violations": 0.0, "soa_rail_violations": 0.0}
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            shutil.copytree(SIM_DIR / slug / "testbench", root / slug / "testbench")
            real_a, real_b = root / "pdk_a", root / "pdk_b"
            for real, rev in ((real_a, "open_pdks aaa"), (real_b, "open_pdks bbb")):
                real.mkdir()
                (real / "model.lib").write_text("same bytes")  # identical library bytes
                (real / "SOURCES").write_text(rev + "\n")
            link = root / "sky130A"
            link.symlink_to(real_a)
            pdk = Pdk("fixture", link, "fixture", "test", "model.lib")
            seen = []

            def simulate(deck_tb, pdk_used, point, workdir, **kwargs):
                seen.append(pdk_used)
                (workdir / "traces/0.dat").write_text("x")
                # the install changes after preflight, library bytes unchanged
                link.unlink()
                link.symlink_to(real_b)
                return runner_mod.PointResult(point, status="ok")

            def run_once():
                with (
                    patch.object(ost, "SIM_DIR", root), patch.object(ost, "find_pdk", return_value=pdk),
                    patch.object(ost.cli, "ngspice_version", return_value="ngspice-47"),
                    patch.object(ost, "run_point", side_effect=simulate),
                    patch.object(ost, "evaluate", return_value=passing),
                    redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()) as errors,
                ):
                    return ost.run(slug, subset_reason="fixture"), errors.getvalue()

            # a retargeted link: the run, digest and record stay on the preflight install
            code, _ = run_once()
            self.assertEqual(code, 0)
            self.assertEqual(seen[0].path, real_a)
            self.assertEqual(seen[0].version, "open_pdks aaa")
            record = next((root / slug / "records").glob("*.md")).read_text()
            self.assertIn("open_pdks aaa", record)
            self.assertNotIn("open_pdks bbb", record)
            # SOURCES edited in place during the run: no passing record is published
            link.unlink()
            link.symlink_to(real_a)
            before = len(list((root / slug / "records").glob("*.md")))

            def edit_in_place(deck_tb, pdk_used, point, workdir, **kwargs):
                (workdir / "traces/0.dat").write_text("x")
                (real_a / "SOURCES").write_text("open_pdks ccc\n")
                return runner_mod.PointResult(point, status="ok")

            simulate = edit_in_place
            code, errors = run_once()
            self.assertEqual(code, 1)
            self.assertIn("SOURCES revision changed", errors)
            self.assertEqual(len(list((root / slug / "records").glob("*.md"))), before)

    def test_multipoint_requests_stop_before_preflight_or_reservation(self):
        for axes in ({"corners": "mos"}, {"temps": "-40,27"}, {"supplies": "5,5.5"}):
            with self.subTest(axes=axes), patch.object(ost, "find_pdk") as pdk, \
                    patch.object(report_mod, "reserve_record_id") as reserve:
                self.assertEqual(ost.run("output_stage", subset_reason="grid test", **axes), 2)
                pdk.assert_not_called()
                reserve.assert_not_called()

    @contextmanager
    def bench(self, slug, pins=None, records=()):
        """A throwaway ``sim/`` holding ``slug``'s bench over a PDK fixture,
        ``toolchain.json`` holding ``pins`` (``None``: no pin file) and
        ``records`` as this experiment's finished record ids; yields ``(root, pdk)``."""
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            shutil.copytree(SIM_DIR / slug / "testbench", root / slug / "testbench")
            (root / "model.lib").touch()
            if pins is not None:
                (root / "toolchain.json").write_text(json.dumps(pins))
            for record_id in records:
                (root / slug / "records").mkdir(exist_ok=True)
                (root / slug / "records" / f"{record_id}.md").write_text("finished record")
            yield root, Pdk("fixture", root, "fixture", "test", "model.lib")

    def refusal(self, slug, pins, *flags, records=()):
        """``(exit code, stderr)`` of the CLI's ``run`` on a :meth:`bench` with
        ngspice 47 mocked. The run must stop before any point is simulated,
        scratch workspace allocated or evidence bundle reserved."""
        errors = io.StringIO()
        with self.bench(slug, pins, records) as (root, pdk):
            with (
                patch.object(ost, "SIM_DIR", root),
                patch.object(ost, "find_pdk", return_value=pdk),
                patch.object(ost.cli, "ngspice_version", return_value="ngspice-47"),
                patch.object(ost, "run_point") as simulate,
                patch.object(report_mod, "reserve_record_id") as reserve,
                redirect_stdout(io.StringIO()), redirect_stderr(errors),
            ):
                code = ost.main(["run", slug, *flags])
            simulate.assert_not_called()
            reserve.assert_not_called()
            self.assertFalse((root / slug / "_build").exists())
            self.assertFalse((root / slug / "corners").exists())
        return code, errors.getvalue()

    def test_malformed_pins_exit_one_with_a_diagnostic_before_anything_runs(self):
        code, errors = self.refusal("output_stage", {"ngspice_min_major": "bad"}, "--no-write")
        self.assertEqual(code, 1)
        self.assertIn("error: invalid toolchain pins:", errors)
        self.assertIn("'ngspice_min_major' must be a positive integer, got 'bad'", errors)

    def test_drift_exits_three_before_anything_runs(self):
        code, errors = self.refusal("output_stage", {"ngspice_min_major": 48})
        self.assertEqual(code, 3)
        self.assertIn("toolchain drift:", errors)
        self.assertIn("older than the validated engine", errors)

    def test_recorded_subset_without_justification_names_the_gaps(self):
        code, errors = self.refusal("output_stage", {"ngspice_min_major": 47})
        self.assertEqual(code, 2)
        self.assertIn("error: this run is a subset of the mandated PVT matrix (", errors)
        self.assertIn("temperature: missing -40 C, 125 C", errors)
        self.assertIn("supply: missing 4.50 V, 5.50 V", errors)
        self.assertIn("process: only 1 corner(s) (tt)", errors)
        self.assertIn("--subset-reason", errors)

    def test_unknown_supersedes_id_exits_two_naming_the_nearest_records(self):
        code, errors = self.refusal(
            "output_stage", {"ngspice_min_major": 47},
            "--subset-reason", "fixture", "--supersedes", "20260101-000000-beee",
            records=("20260101-000000-beef",),
        )
        self.assertEqual(code, 2)
        self.assertIn("error: --supersedes '20260101-000000-beee' does not name an existing record in",
                      errors)
        self.assertIn("nearest existing records: 20260101-000000-beef", errors)

    def test_supersedes_naming_a_finished_record_is_recorded_against_it(self):
        slug = "output_stage_forced"
        prior = "20260101-000000-beef"
        passing = {"i_peak_source_a": 0.6, "i_peak_sink_a": 0.6, "r_on_pullup_ohm": 4.5,
                   "r_on_pulldown_ohm": 4.4, "soa_violations": 0.0, "soa_rail_violations": 0.0}

        def simulate(deck_tb, pdk, point, workdir, **kwargs):
            (workdir / "traces/0.dat").write_text("x")
            return runner_mod.PointResult(point, status="ok")

        with self.bench(slug, records=(prior,)) as (root, pdk):
            with (
                patch.object(ost, "SIM_DIR", root), patch.object(ost, "find_pdk", return_value=pdk),
                patch.object(ost.cli, "ngspice_version", return_value="ngspice-47"),
                patch.object(ost, "run_point", side_effect=simulate),
                patch.object(ost, "evaluate", return_value=passing),
                redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()),
            ):
                code = ost.main(["run", slug, "--subset-reason", "fixture", "--supersedes", f" {prior} "])
                self.assertEqual(code, 0)
            written = [path for path in (root / slug / "records").glob("*.md") if path.stem != prior]
            self.assertEqual(len(written), 1)
            record = written[0].read_text()
            self.assertIn(f"**Supersedes**: {prior}\n", record)
            self.assertIn("Justification: fixture", record)

    def test_forced_peaks_use_only_the_corresponding_input_edge(self):
        slug = "output_stage_forced"
        nodes = ost.node_names(slug)
        with tempfile.TemporaryDirectory() as tmp:
            trace_dir = Path(tmp)
            with (trace_dir / "0.dat").open("w") as f:
                print("time", *(f"v({node})" for node in nodes), "i_o0 i_oh i_ohm", file=f)
                for ns in range(101):
                    samples = dict.fromkeys(nodes, 0.0)
                    samples.update(vddh=5.0, oh=5.0, ohm=2.5, en=5.0)
                    samples["in"] = 5.0 * (10 < ns <= 60)
                    # Each opposite-edge spike would mask a below-limit peak.
                    source = {11: 0.28, 61: 0.9}.get(ns, 0.0)
                    sink = {11: -0.8, 61: -0.21}.get(ns, 0.0)
                    print(ns * 1e-9, *(samples[n] for n in nodes), source, sink,
                          0.5 if 10 < ns <= 60 else -0.5, file=f)
            measured = ost.evaluate(slug, trace_dir, 5.0)
        self.assertEqual(measured["i_peak_source_a"], 0.28)
        self.assertEqual(measured["i_peak_sink_a"], 0.21)
        self.assertEqual(self.failed_checks(slug, measured), {"i_peak_source_a", "i_peak_sink_a"})

    @staticmethod
    def failed_checks(slug, measured):
        point = corners_mod.PvtPoint(corners_mod.CORNERS["tt"], 27.0, 5.0)
        result = runner_mod.PointResult(point=point, status="ok", measurements=measured)
        analysis = report_mod.analyze_results(tb_mod.load(SIM_DIR / slug), [point], [result])
        return {failure["measurement"] for failure in analysis["failures"]}

    def timing_measurements(self, overlap_on_enable=False):
        with tempfile.TemporaryDirectory() as tmp:
            trace_dir = Path(tmp)
            (trace_dir / "0.dat").write_text(timing_trace(overlap_on_enable))
            return ost.evaluate("output_stage", trace_dir, 5.0)

    def test_data_and_enable_paths_and_both_charge_tails(self):
        slug = "output_stage"
        tb = tb_mod.load(SIM_DIR / slug)
        measured = self.timing_measurements()
        self.assertAlmostEqual(measured["t_dt_min_s"] * 1e9, 3.0)
        self.assertEqual(measured["gate_overlap_count"], 0.0)
        self.assertEqual(set(measured), set(tb.measure))
        self.assertAlmostEqual(measured["t_pd_s"] * 1e9, 5.0)
        self.assertAlmostEqual(measured["t_pd_mismatch_s"] * 1e9, 1.0)
        self.assertAlmostEqual(measured["en_t_pd_s"] * 1e9, 13.0)
        self.assertAlmostEqual(measured["en_t_pd_mismatch_s"] * 1e9, 5.0)
        self.assertEqual((measured["out_low_v"], measured["out_high_v"]), (0.0, 5.0))
        self.assertEqual((measured["en_out_low_v"], measured["en_out_high_v"]), (-0.1, 5.1))
        tails = {"q_rise_frac_min": 0.90, "q_rise_frac_max": 1.10,
                 "q_fall_frac_min": 0.95, "q_fall_frac_max": 1.05}
        for name, expected in tails.items():
            self.assertAlmostEqual(measured[name], expected)
        self.assertEqual(self.failed_checks(slug, measured), set(tails))

    def test_enable_only_overlap_fails_dead_time_and_overlap_checks(self):
        measured = self.timing_measurements(overlap_on_enable=True)
        self.assertAlmostEqual(measured["t_dt_min_s"] * 1e9, -5.0)
        self.assertEqual(measured["gate_overlap_count"], 2.0)
        self.assertTrue({"t_dt_min_s", "gate_overlap_count"} <= self.failed_checks("output_stage", measured))

    def test_parsed_traces_measure_as_the_directory_entry_point(self):
        with tempfile.TemporaryDirectory() as tmp:
            trace_dir = Path(tmp)
            (trace_dir / "0.dat").write_text(timing_trace())
            t, traces = ost.read_wrdata(trace_dir / "0.dat")
            self.assertNotIn(GND, traces)
            measured = ost.evaluate_traces("output_stage", t, traces, 5.0)
        self.assertEqual(measured, self.timing_measurements())
        self.assertEqual(traces[GND], [0.0] * len(t))


def grid_results(slug, **at_n0):
    """45 ``ok`` results that pass every check, with ``at_n0`` applied at N0."""
    tb = tb_mod.load(SIM_DIR / slug)
    passing = dict.fromkeys(tb.measure, 1.0)
    passing.update({
        "t_pd_s": 1e-8, "t_pd_lh_s": 9e-9, "t_pd_hl_s": 1e-8, "t_r_s": 9e-9, "t_f_s": 8e-9,
        "t_dt_min_s": 3e-9, "gate_overlap_count": 0.0, "q_st_lh_c": 0.0, "q_st_hl_c": 0.0,
        "soa_violations": 0.0, "soa_rail_violations": 0.0, "out_low_v": 0.0, "hold_low_violations": 0.0,
        "out_peak_en0_v": 0.0, "i_peak_sink_a": 0.3, "r_on_pullup_ohm": 5.0, "r_on_pulldown_ohm": 5.0,
        "out_high_v": 5.0, "en_out_high_v": 5.0, "en_out_low_v": 0.0,
    })
    results = []
    for point in gd.p45_grid():
        measured = {**passing, **(at_n0 if ost.is_n0(point, tb.nominal_supply_v) else {})}
        results.append(runner_mod.PointResult(point, status="ok", measurements=measured))
    return tb, results


class GridP45(unittest.TestCase):
    """The grid path: the two-column grading, the fleet deck, render and collect."""

    def test_every_point_column_replaces_only_the_rows_with_two_columns(self):
        for slug in ost.INSTANCES:
            tb = tb_mod.load(SIM_DIR / slug)
            every = ost.every_point_checks(tb)
            with self.subTest(slug=slug):
                self.assertEqual(list(every), list(tb.checks))
                for name, check in tb.checks.items():
                    if name not in ost.EVERY_POINT[slug]:
                        self.assertEqual(every[name], check, name)  # one bound at every point
                        continue
                    self.assertEqual(set(every[name]), set(check), name)
                    for kind in ("min", "max"):
                        if kind in check:
                            looser = 2 * check[kind] if kind == "max" else 0.5 * check[kind]
                            self.assertAlmostEqual(every[name][kind], looser, delta=0.006, msg=name)
                            self.assertIn("every point", every[name]["description"])
        every = ost.every_point_checks(tb_mod.load(SIM_DIR / "output_stage"))
        self.assertEqual((every["t_pd_s"]["max"], every["t_r_s"]["max"], every["t_f_s"]["max"],
                          every["t_pd_mismatch_s"]["max"]), (5e-8, 4e-8, 4e-8, 1e-8))
        forced = ost.every_point_checks(tb_mod.load(SIM_DIR / "output_stage_forced"))
        self.assertEqual((forced["i_peak_source_a"]["min"], forced["i_peak_sink_a"]["min"],
                          forced["r_on_pullup_ohm"]["max"], forced["r_on_pulldown_ohm"]["max"]),
                         (0.15, 0.12, 20, 20))

    def test_grade_reads_n0_against_the_n0_column_and_the_rest_against_every_point(self):
        tb = tb_mod.load(SIM_DIR / "output_stage")
        _, results = grid_results("output_stage")
        for result in results:
            result.measurements["t_pd_mismatch_s"] = 6e-9  # inside 10 ns, outside the 5 ns N0 bound
        results[7].measurements["t_dt_min_s"] = 1.9e-9  # DT.1 has one bound at every point
        n0 = [r for r in results if ost.is_n0(r.point, tb.nominal_supply_v)]
        self.assertEqual([r.point.corner_id for r in n0], ["tt_27c_5.00v"])
        self.assertEqual(results[7].point.corner_id, "tt_125c_5.00v")
        summary = report_mod.summarize(results, list(tb.measure))
        failures = ost.grade(tb, results, summary, {})
        self.assertEqual(
            sorted((f["measurement"], f["at"]) for f in failures),
            [("t_dt_min_s", "tt_125c_5.00v"), ("t_pd_mismatch_s", "tt_27c_5.00v")],
        )
        # The same grid read against the N0 column everywhere would be 45 misses.
        self.assertEqual(len(report_mod.evaluate_checks(tb.checks, results, summary, {})), 46)

    def test_is_n0_is_the_nominal_point_only(self):
        points = {(p.corner.name, p.temp_c, p.vdd): p for p in gd.p45_grid()}
        self.assertTrue(ost.is_n0(points[("tt", 27.0, 5.0)], 5.0))
        for key in (("ff", 27.0, 5.0), ("tt", -40.0, 5.0), ("tt", 27.0, 5.5)):
            self.assertFalse(ost.is_n0(points[key], 5.0), key)

    @contextmanager
    def fixture(self, slug):
        """A throwaway ``sim/`` holding ``slug``'s bench over a PDK fixture,
        with the grid already rendered into ``run``; yields ``(root, pdk, run)``."""
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            shutil.copytree(SIM_DIR / slug / "testbench", root / slug / "testbench")
            (root / "model.lib").write_text("library bytes")
            (root / "SOURCES").write_text("open_pdks aaa\n")
            dut = root / "design" / "output_stage.spice"
            dut.parent.mkdir()
            shutil.copy(DUT, dut)
            pdk = Pdk("fixture", root, "fixture", "test", "model.lib")
            run = root / slug / "_build" / "grid"
            with (
                patch.object(ost, "SIM_DIR", root), patch.object(ost, "REPO_ROOT", root),
                patch.object(ost, "DUT_PATH", dut), patch.object(ost, "find_pdk", return_value=pdk),
                patch.object(ost.cli, "ngspice_version", return_value="ngspice-47"),
                redirect_stdout(io.StringIO()),
            ):
                self.assertEqual(ost.render_grid(slug, run), 0)
                yield root, pdk, run

    def test_fleet_deck_is_self_contained(self):
        with self.fixture("output_stage") as (root, pdk, run):
            tb = tb_mod.load(root / "output_stage")
            point = gd.p45_grid()[4]
            deck = (run / "tt_27c_5.00v.spice").read_text()
            self.assertEqual(deck, ost.fleet_deck(tb, pdk, point, ost.read_dut()[0]))
            self.assertIn('.lib "$PDK_ROOT/fixture/model.lib" tt', deck)
            self.assertNotIn(str(root), deck)
            self.assertNotIn(".include", deck)
            fragment = tb.captured_netlist().decode().rstrip("\n")
            self.assertIn(fragment, deck)  # inlined where the local deck would include it
            self.assertEqual(deck.count("wrdata traces/0.dat"), 1)
            self.assertLess(deck.index("tran 0.2n 22u 0 0.2n"), deck.index("wrdata traces/0.dat"))
            self.assertIn(".subckt output_stage IN EN VDDH GND OUT", deck)
            self.assertIn(ost.read_dut()[0].decode().rstrip("\n"), deck)

    def test_render_covers_the_grid_and_names_what_ran(self):
        with self.fixture("output_stage_forced") as (root, pdk, run):
            grid = [point.corner_id for point in gd.p45_grid()]
            self.assertEqual(sorted(path.stem for path in run.glob("*.spice")), sorted(grid))
            request = json.loads((run / "request.json").read_text())
            self.assertEqual([deck["id"] for deck in request["decks"]], grid)
            self.assertEqual(request["backend"], "batch")
            self.assertEqual(request["models"], {"pdk": "fixture"})
            self.assertTrue(all(deck["outputs"] == ["traces/0.dat"] for deck in request["decks"]))
            self.assertEqual({deck["timeout_s"] for deck in request["decks"]}, {ost.FLEET["output_stage_forced"][0]})
            rendered = json.loads((run / "rendered.json").read_text())
            self.assertEqual(rendered["grid"], grid)
            self.assertEqual(rendered["dut_sha256"], hashlib.sha256(ost.read_dut()[0]).hexdigest())
            self.assertEqual(rendered["library_sha256"], hashlib.sha256(b"library bytes").hexdigest())
            self.assertEqual((rendered["sources_line"], rendered["experiment"]), ("open_pdks aaa", "output_stage_forced"))
            self.assertFalse((root / "output_stage_forced" / "records").exists())

    def fleet_run(self, run, report_units_overrides=None, failing=()):
        """Write the report and unit directories of a fleet run in which every
        unit passed except the ids in ``failing`` (status ``error``)."""
        request = json.loads((run / "request.json").read_text())
        units = []
        for deck in request["decks"]:
            unit_dir = run / "out" / deck["id"]
            unit_dir.mkdir(parents=True)
            (unit_dir / "traces").mkdir()
            (unit_dir / "traces" / "0.dat").write_text("trace\n")
            (unit_dir / "stdout.bin").write_bytes(f"* {deck['id']}\n".encode())
            (unit_dir / "unit.json").write_text(json.dumps(
                {"output_sha256": {"traces/0.dat": hashlib.sha256(b"trace\n").hexdigest()}}))
            status = "error" if deck["id"] in failing else "pass"
            units.append({
                "id": deck["id"], "status": status, "duration_s": 1.5,
                "deck_sha256": hashlib.sha256((run / deck["deck"]).read_bytes()).hexdigest(),
                "missing_outputs": [],
            })
        for unit_id, override in (report_units_overrides or {}).items():
            next(u for u in units if u["id"] == unit_id).update(override)
        report = {
            "mode": "decks", "engine_version": "47", "status": "pass", "units": units,
            "environment": {"remote": {
                "job_id": "klt-sim-fixture", "state": "done", "instance_type": "m6i.4xlarge",
                "elapsed_seconds": 12.0, "runner_klt_version": "0.10.0",
                "worker_environment": {"pdk": {"stamp_text": "open_pdks aaa"},
                                       "pdk_stamp_comparison": {"status": "match"}},
            }},
        }
        (run / "report.json").write_text(json.dumps(report))
        return report

    def collect(self, slug, root, measured):
        errors = io.StringIO()
        with (
            patch.object(ost, "evaluate", side_effect=lambda s, d, v: dict(measured)),
            patch.object(ost, "find_pdk", return_value=Pdk("fixture", root, "fixture", "test", "model.lib")),
            patch.object(ost.cli, "ngspice_version", return_value="ngspice-47"),
            redirect_stdout(io.StringIO()), redirect_stderr(errors),
        ):
            code = ost.main(["collect", slug, str(root / slug / "_build" / "grid")])
        records = root / slug / "records"
        return code, errors.getvalue(), sorted(records.glob("*.md")) if records.exists() else []

    def test_collect_writes_one_record_with_every_point_and_the_two_column_grading(self):
        slug = "output_stage"
        tb, results = grid_results(slug)
        passing = results[0].measurements
        with self.fixture(slug) as (root, pdk, run):
            self.fleet_run(run, failing=("ff_27c_5.00v",))
            report = json.loads((run / "report.json").read_text())
            for unit in report["units"]:
                if unit["id"] == "ss_27c_5.00v":
                    unit["deck_sha256"] = "0" * 64
            (run / "report.json").write_text(json.dumps(report))
            shutil.rmtree(run / "out" / "fs_27c_5.00v")  # a unit the fleet never returned
            # a trace that is not the file the worker hashed
            (run / "out" / "sf_27c_5.00v" / "traces" / "0.dat").write_text("another trace\n")
            measured = {**passing, "t_pd_mismatch_s": 6e-9}
            code, errors, records = self.collect(slug, root, measured)
            self.assertEqual(code, 1)  # four points did not complete: an error record, exit 1
            self.assertEqual(len(records), 1)
            text = records[0].read_text()
            head, rest = text.split("## Points\n", 1)
            points, tail = rest.split("## Raw evidence", 1)
            self.assertIn("**Status**: error", head)
            self.assertIn("**Experiment**: output_stage", head)
            self.assertIn("Full PVT matrix.", head)
            self.assertIn("Component evidence for the output stage alone over grid P45", head)
            self.assertIn("**SOURCES line**: open_pdks aaa", head)
            self.assertIn("Fleet job**: klt-sim-fixture (done, m6i.4xlarge, 12.0 s); runner klt 0.10.0", head)
            self.assertIn("Worker PDK**: open_pdks aaa; klt stamp comparison match", head)
            self.assertIn("Grading**: Every point against the every-point column", head)
            self.assertIn("t_pd_s max 5e-08 every point, max 2.5e-08 at N0", head)
            self.assertIn(f"Library sha256**: {hashlib.sha256(b'library bytes').hexdigest()}", head)
            self.assertIn("**DUT sha256**: " + hashlib.sha256(ost.read_dut()[0]).hexdigest(), head)
            self.assertIn("- ngspice: ngspice-47 (batch worker)", tail)
            self.assertEqual(points.count(" ok: "), 41)
            self.assertIn("- `tt_27c_5.00v` ok: t_pd_s=1e-08 t_pd_lh_s=9e-09", points)
            digest = hashlib.sha256(b"trace\n").hexdigest()
            self.assertIn(f" [trace sha256 {digest}]", points)
            self.assertIn("t_pd_mismatch_s=6e-09", points)
            for unit_id, why in (
                ("ff_27c_5.00v", "klt sim unit status error"),
                ("ss_27c_5.00v", "deck SHA-256 does not match the klt sim report"),
                ("fs_27c_5.00v", "trace export missing"),
                ("sf_27c_5.00v", "trace is not the file the worker hashed"),
            ):
                self.assertIn(f"- `{unit_id}` failed: {why}", head)  # the ERROR section
                self.assertIn(f"- `{unit_id}` failed — {why}", points)
            # N0's 6 ns misses the 5 ns N0 bound; the other 40 measured points pass against 10 ns
            miss = "t_pd_mismatch_s max=5.000000e-09 (got 6.000000e-09)"
            self.assertEqual(head.count(miss), 1)
            self.assertNotIn("t_dt_min_s", head)
            self.assertIn("### Misses by point\n\n- `tt_27c_5.00v`: " + miss + "\n", points)
            informational = points.split("### N0 column away from N0 (informational, not a spec miss)", 1)[1]
            self.assertIn("- " + miss + " at 40 point(s): tt_-40c_4.50v, ", informational)
            self.assertNotIn("tt_27c_5.00v", informational.split("\n", 3)[3])
            self.assertNotIn("grid P45 and mismatch Monte Carlo evidence is downstream", head)
            self.assertIn("each point names the SHA-256 the worker recorded for its trace", head)
            bundle = root / slug / "corners" / records[0].stem
            self.assertFalse((bundle / "INCOMPLETE").exists())
            self.assertTrue((bundle / "frozen" / "tb.json").is_file())
            self.assertEqual((bundle / "tt_27c_5.00v.log").read_text(), "* tt_27c_5.00v\n\n")
            self.assertEqual((bundle / "tt_27c_5.00v.spice").read_text(), (run / "tt_27c_5.00v.spice").read_text())
            self.assertEqual(len(list((bundle / "frozen").iterdir())), 2)
            # append-only: the same record id is never rewritten
            with self.assertRaises(report_mod.RecordExists):
                ost.write_grid_record({"record_id": records[0].stem}, root / slug)

    def test_collect_refuses_a_bench_that_changed_since_render(self):
        with self.fixture("output_stage_forced") as (root, pdk, run):
            self.fleet_run(run)
            (root / "design" / "output_stage.spice").write_text(".subckt output_stage IN EN VDDH GND OUT\n.ends\n")
            code, errors, records = self.collect("output_stage_forced", root, {"i_peak_source_a": 0.6})
            self.assertEqual(code, 1)
            self.assertIn("the bench changed since the decks were rendered (DUT", errors)
            self.assertEqual(records, [])
            self.assertFalse((root / "output_stage_forced" / "corners").exists())

    def test_collect_refuses_a_worker_on_another_pdk_revision(self):
        with self.fixture("output_stage_forced") as (root, pdk, run):
            report = self.fleet_run(run)
            report["environment"]["remote"]["worker_environment"]["pdk"]["stamp_text"] = "open_pdks zzz"
            (run / "report.json").write_text(json.dumps(report))
            code, errors, records = self.collect("output_stage_forced", root, {"i_peak_source_a": 0.6})
            self.assertEqual(code, 1)
            self.assertIn("ran another PDK revision ['open_pdks zzz'], not 'open_pdks aaa'", errors)
            self.assertEqual(records, [])

    def test_collect_stops_before_reserving_when_the_run_is_incomplete(self):
        with self.fixture("output_stage_forced") as (root, pdk, run):
            code, errors, _ = self.collect("output_stage_forced", root, {})
            self.assertEqual(code, 1)
            self.assertIn("report.json is missing", errors)
            self.assertFalse((root / "output_stage_forced" / "corners").exists())
            shutil.rmtree(run)
            code, errors, _ = self.collect("output_stage_forced", root, {})
            self.assertEqual(code, 2)
            self.assertIn("holds no rendered request", errors)

    def test_control_checks_are_pointwise_with_one_bound_at_every_point(self):
        tb = tb_mod.load(SIM_DIR / "output_stage_nc3")
        every = ost.every_point_checks(tb)
        whole_grid = set(tb_mod.LIMIT_KEYS) - {"min", "max"}
        for name in ost.CONTROL_CHECKS:
            self.assertIn(name, tb.checks, name)
            self.assertEqual(every[name], tb.checks[name], name)
            self.assertTrue({"min", "max"} & set(tb.checks[name]), name)
            self.assertFalse(whole_grid & set(tb.checks[name]), name)

    def test_nc3_record_names_the_points_where_the_control_does_not_fail(self):
        slug = "output_stage_nc3"
        tb = tb_mod.load(SIM_DIR / slug)
        behaving = {**dict.fromkeys(tb.measure, 0.0), "t_pd_s": 6e-9, "t_r_s": 9e-9, "t_f_s": 9e-9,
                    "t_dt_min_s": 3e-9, "q_rise_frac_min": 1.0, "q_rise_frac_max": 1.0,
                    "q_fall_frac_min": 1.0, "q_fall_frac_max": 1.0}
        tripping = {**behaving, "t_dt_min_s": -3e-9, "gate_overlap_count": 2.0, "q_st_hl_c": 0.7e-9}
        silent = {
            "sf_125c_5.50v": behaving,
            "fs_125c_5.50v": {**behaving, "soa_violations": 3.0},
        }
        alone = {
            "sf_125c_5.00v": ({**behaving, "t_dt_min_s": 1e-9}, "t_dt_min_s min=2.000000e-09 (got 1.000000e-09)"),
            "sf_125c_4.50v": ({**behaving, "gate_overlap_count": 1.0}, "gate_overlap_count max=0 (got 1)"),
            "fs_125c_4.50v": ({**behaving, "q_st_lh_c": 0.3e-9}, "q_st_lh_c max=2.500000e-10 (got 3.000000e-10)"),
            "fs_125c_5.00v": ({**behaving, "q_st_hl_c": 0.3e-9}, "q_st_hl_c max=2.500000e-10 (got 3.000000e-10)"),
        }
        measured_by_corner = {**silent, **{corner: values for corner, (values, _) in alone.items()}}

        def measured(_slug, traces_dir, _vdd):
            return measured_by_corner.get(traces_dir.parent.name, tripping)

        with self.fixture(slug) as (root, pdk, run):
            self.fleet_run(run, failing=("sf_27c_4.50v",))
            errors = io.StringIO()
            with (
                patch.object(ost, "evaluate", side_effect=measured),
                patch.object(ost, "find_pdk", return_value=pdk),
                patch.object(ost.cli, "ngspice_version", return_value="ngspice-47"),
                redirect_stdout(io.StringIO()), redirect_stderr(errors),
            ):
                code = ost.collect_grid(slug, run)
            record = next((root / slug / "records").glob("*.md")).read_text()
            self.assertEqual(code, 1)
            head, rest = record.split("## Points\n", 1)
            points, tail = rest.split("### Misses by point\n", 1)
            misses = tail.split("\n### ", 1)[0]
            control = tail.split("### NC-3 control\n\n", 1)[1].split("\n## ", 1)[0]
            self.assertIn("**Status**: error", head)
            self.assertIn("**ERROR** — 1 of 45 simulation points did not complete successfully", head)
            self.assertIn("- `sf_27c_4.50v` failed: klt sim unit status error", head)
            self.assertIn("- `sf_27c_4.50v` failed — klt sim unit status error\n", points)
            self.assertIn("Known-bad control over grid P45", head)
            self.assertNotIn("N0 column away from N0", rest)
            dt = "t_dt_min_s min=2.000000e-09 (got -3.000000e-09)"
            self.assertEqual(head.count(dt), 38)
            self.assertEqual(len(misses.strip().splitlines()), 43)
            self.assertIn("- `tt_27c_5.00v`: " + dt + "; gate_overlap_count max=0 (got 2)", misses)
            self.assertIn("- `fs_125c_5.50v`: soa_violations max=0 (got 3)\n", misses)
            self.assertNotIn("sf_125c_5.50v", misses)
            self.assertNotIn("sf_27c_4.50v", misses)
            for corner, (_, miss) in alone.items():
                self.assertIn(f"- `{corner}`: {miss}\n", misses)
            self.assertEqual(
                control,
                "The known-bad variant fails DT.1, the overlap check or ST.1 at 42 of 44 measured points. "
                "Points where it does not: fs_125c_5.50v, sf_125c_5.50v.\n",
            )


#: The single-point records of the committed netlist that the grid must read as.
SINGLE = {
    ("output_stage", "tt_27c_5.00v"): "20261226-071909-37886bd",
    ("output_stage", "tt_27c_5.50v"): "20261226-071910-37886bd",
    ("output_stage", "ff_-40c_5.50v"): "20261226-074108-56ba64a",
    ("output_stage_forced", "tt_27c_5.00v"): "20261226-071909-37886bd",
    ("output_stage_nc3", "tt_27c_5.00v"): "20261226-071909-37886bd",
}
#: Grid values that are numerical floor rather than signal: compared with an
#: absolute tolerance scaled to the row's bound, not relatively.
FLOOR = {"q_st_lh_c": 1e-13, "q_st_hl_c": 1e-13, "out_peak_en0_v": 1e-4, "out_low_v": 1e-3, "en_out_low_v": 1e-3}
COUNTS = ("soa_violations", "soa_rail_violations", "gate_overlap_count", "hold_low_violations")


def single_path(slug: str, corner: str) -> Path:
    """The single-point record of ``slug`` at ``corner`` named by :data:`SINGLE`."""
    return SIM_DIR / slug / "records" / f"{SINGLE[(slug, corner)]}.md"


def grid_record(slug: str) -> Path:
    """The one committed 45-point record of ``slug``."""
    found = [path for path in sorted((SIM_DIR / slug / "records").glob("*.md")) if "## Points\n" in path.read_text()]
    if len(found) != 1:
        raise AssertionError(f"{slug}: expected one 45-point record, found {[p.stem for p in found]}")
    return found[0]


def point_values(text: str) -> dict[str, dict[str, float]]:
    """``corner id -> {measure: value}`` from a grid record's Points section."""
    section = text.split("## Points\n", 1)[1].split("\n### ", 1)[0]
    out = {}
    for line in section.splitlines():
        found = re.match(r"^- `([\w.-]+)` ok: (.*?)(?: \[trace sha256 \w+\])?$", line)
        if found:
            out[found.group(1)] = {k: float(v) for k, v in (item.split("=") for item in found.group(2).split())}
    return out


def pretty(corner: str) -> str:
    """A corner id the way the design note spells it: ``ss_125c_4.50v`` ->
    `` `ss`, 125 C, 4.50 V``."""
    process, temp, supply = corner.split("_")
    return f"`{process}`, {int(temp.rstrip('c')):g} C, {float(supply.rstrip('v')):.2f} V"


def summary_values(text: str) -> dict[str, tuple[float, str, float, str]]:
    """``measure -> (min, min at, max, max at)`` from a record's Summary."""
    out = {}
    for line in text.splitlines():
        found = re.match(r"^- `(\w+)`: min (-?[\d.e+-]+) \(@([\w.-]+)\), max (-?[\d.e+-]+) \(@([\w.-]+)\)", line)
        if found:
            out[found.group(1)] = (float(found.group(2)), found.group(3), float(found.group(4)), found.group(5))
    return out


class CommittedGridRecords(unittest.TestCase):
    """The three committed 45-point records, on which the design note's grid
    table rests."""

    def test_each_bench_has_one_full_grid_record_of_the_committed_netlist(self):
        grid = [point.corner_id for point in gd.p45_grid()]
        single_library = re.search(r"\*\*Library sha256\*\*: (\w+)", single_path("output_stage", "tt_27c_5.00v").read_text()).group(1)
        pins = json.loads((SIM_DIR / "toolchain.json").read_text())
        for slug in ost.INSTANCES:
            with self.subTest(slug=slug):
                path = grid_record(slug)
                text = path.read_text()
                self.assertIn("**Experiment**: " + slug, text)
                self.assertIn("Full PVT matrix.", text)
                self.assertIn("Requested matrix coverage: 45 points requested", text)
                self.assertIn(ost.GRID_CLAIM[slug][:60], text)
                self.assertIn("**DUT sha256**: " + hashlib.sha256(ost.read_dut()[0]).hexdigest(), text)
                self.assertIn(f"**Library sha256**: {single_library}", text)
                self.assertIn(f"**SOURCES line**: {pins['pdk_version']}", text)
                self.assertIn("(batch worker)", text)
                self.assertIn("Fleet job**: klt-sim-", text)
                if slug == "output_stage":
                    # the first shard ran in an earlier job; the record says so
                    self.assertIn("Resumed units**: klt sim --resume reused 23 finished units", text)
                points = point_values(text)
                self.assertEqual(sorted(points), sorted(grid))  # no point missing
                self.assertEqual(sorted(points[grid[0]]), sorted(tb_mod.load(SIM_DIR / slug).measure))
                # every point's deck and log are retained beside the record
                bundle = SIM_DIR / slug / "corners" / path.stem
                self.assertFalse((bundle / "INCOMPLETE").exists())
                for corner in grid:
                    self.assertTrue((bundle / f"{corner}.spice").is_file(), corner)
                    self.assertTrue((bundle / f"{corner}.log").is_file(), corner)
                for corner in (grid[0], grid[-1]):
                    deck = (bundle / f"{corner}.spice").read_text()
                    self.assertIn(".subckt output_stage", deck)
                    self.assertIn('wrdata traces/0.dat', deck)
                    self.assertIn(".lib \"$PDK_ROOT/sky130A/libs.tech/combined/sky130.lib.spice\"", deck)
                snapshot = (SIM_DIR / slug / "netlist-snapshots" / f"{path.stem}.spice").read_text()
                self.assertIn(hashlib.sha256(tb_mod.load(SIM_DIR / slug).captured_netlist()).hexdigest(), snapshot)

    def test_grid_points_read_as_the_single_point_records(self):
        for (slug, corner), record_id in SINGLE.items():
            single = summary_values(single_path(slug, corner).read_text())
            point = point_values(grid_record(slug).read_text())[corner]
            with self.subTest(slug=slug, corner=corner):
                self.assertEqual(set(point), set(single))
                for name, (lo, lo_at, hi, hi_at) in single.items():
                    was = lo if lo_at == corner else hi
                    self.assertIn(corner, (lo_at, hi_at))
                    now = point[name]
                    if name in COUNTS:
                        self.assertEqual(now, was, name)
                    elif name in FLOOR:
                        self.assertLessEqual(abs(now - was), FLOOR[name], name)
                    else:
                        self.assertAlmostEqual(now, was, delta=2e-3 * abs(was), msg=name)

    def test_nc3_fails_the_control_at_every_point(self):
        text = grid_record("output_stage_nc3").read_text()
        self.assertIn("**Status**: fail", text)
        self.assertIn("It fails at every point.", text)
        self.assertEqual(len(point_values(text)), 45)

    def test_soa1_misses_at_hh_and_nowhere_else(self):
        text = grid_record("output_stage").read_text()
        misses = text.split("### Misses by point\n", 1)[1].split("\n### ", 1)[0]
        self.assertEqual(len(misses.strip().splitlines()), 15)
        hh = sorted(re.findall(r"^- `([\w.-]+)`: soa_violations max=0 \(got 111\)$", misses, re.M))
        self.assertEqual(len(hh), 15)
        self.assertEqual(hh, sorted(p.corner_id for p in gd.p45_grid() if p.vdd == 5.5))
        forced = grid_record("output_stage_forced").read_text().split("### Misses by point\n", 1)[1]
        self.assertEqual(len(re.findall(r"^- `[\w.-]+`: soa_violations max=0 \(got 119\)$", forced, re.M)), 15)
        # Every other row passes at every point: the only N0-column reading
        # away from N0 is TIM.4 at 125 C, recorded as information.
        informational = text.split("### N0 column away from N0", 1)[1].split("\n### ", 1)[0]
        self.assertEqual(len(re.findall(r"^- t_pd_mismatch_s max=5\.000000e-09", informational, re.M)), 12)
        self.assertEqual(len(re.findall(r"^- t_", informational, re.M)), 12)

    NOTE_ROWS = (
        ("TIM.1 `t_pd`, worst data edge", "output_stage", "t_pd_s", "max", lambda v: f"{v * 1e9:.3f} ns"),
        ("TIM.2 `t_r` into 1.0 nF", "output_stage", "t_r_s", "max", lambda v: f"{v * 1e9:.3f} ns"),
        ("TIM.3 `t_f` into 1.0 nF", "output_stage", "t_f_s", "max", lambda v: f"{v * 1e9:.3f} ns"),
        ("TIM.4 data delay mismatch", "output_stage", "t_pd_mismatch_s", "max", lambda v: f"{v * 1e9:.3f} ns"),
        ("DT.1 minimum dead time", "output_stage", "t_dt_min_s", "min", lambda v: f"{v * 1e9:.3f} ns"),
        ("ST.1 `Q_ST`, larger direction", "output_stage", "q_st_hl_c", "max", lambda v: f"{v * 1e12:.5f} pC"),
        ("Hold-low, `OUT` peak with `EN` at 0 V", "output_stage", "out_peak_en0_v", "max", lambda v: f"{v:.2e} V"),
        ("SOA.1 readings above the limits", "output_stage", "soa_violations", "max", lambda v: f"{v:g}"),
        ("SOA.3 readings outside the rails", "output_stage", "soa_rail_violations", "max", lambda v: f"{v:g}"),
        ("DRV.2 `I_PK,SRC`", "output_stage_forced", "i_peak_source_a", "min", lambda v: f"{v:.6f} A"),
        ("DRV.3 `I_PK,SNK`", "output_stage_forced", "i_peak_sink_a", "min", lambda v: f"{v:.6f} A"),
        ("DRV.4 `R_ON,P`", "output_stage_forced", "r_on_pullup_ohm", "max", lambda v: f"{v:.2f} ohm"),
        ("DRV.5 `R_ON,N`", "output_stage_forced", "r_on_pulldown_ohm", "max", lambda v: f"{v:.2f} ohm"),
    )

    def test_design_note_grid_tables_read_as_the_records(self):
        note = (REPO_ROOT / "design" / "output_stage.md").read_text()
        table = note.split("| Row | Bound, every point | N0 | Worst over P45 | At |", 1)[1].split("\n\n", 1)[0]
        rows = {cells[0]: cells for cells in (
            [c.strip() for c in line.strip("|").split("|")] for line in table.splitlines() if line.startswith("| ")
        )}
        self.assertEqual(list(rows), [label for label, *_ in self.NOTE_ROWS])
        for label, slug, name, kind, fmt in self.NOTE_ROWS:
            lo, lo_at, hi, hi_at = summary_values(grid_record(slug).read_text())[name]
            worst, at = (hi, hi_at) if kind == "max" else (lo, lo_at)
            with self.subTest(row=label):
                self.assertEqual(rows[label][3], fmt(worst))
                self.assertTrue(rows[label][4].startswith("every") or rows[label][4] == pretty(at), rows[label][4])
        ratios = note.split("| Timing row | N0 | Worst over P45 | Worst / N0 |", 1)[1].split("\n\n", 1)[0]
        lines = [line for line in ratios.splitlines() if line.startswith("| TIM")]
        for (label, slug, name, _, _), line in zip(self.NOTE_ROWS[:4], lines):
            cells = [c.strip() for c in line.strip("|").split("|")]
            lo, lo_at, hi, hi_at = summary_values(grid_record(slug).read_text())[name]
            n0 = point_values(grid_record(slug).read_text())["tt_27c_5.00v"][name]
            with self.subTest(row=label):
                self.assertEqual(cells[1], f"{n0 * 1e9:.3f} ns")
                self.assertEqual(cells[2], f"{hi * 1e9:.3f} ns ({pretty(hi_at)})")
                self.assertEqual(cells[3], f"{hi / n0:.2f}")


if __name__ == "__main__":
    unittest.main()
