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
        # Each path switches once in each direction. The ideal 5 nC edges
        # carry 1 A for 5 ns. Plant one excess and one deficit on each path.
        slug = "output_stage"
        tb = tb_mod.load(SIM_DIR / slug)
        nodes = ost.node_names(slug)
        currents = ost.let_vectors(tb.analyses)
        with tempfile.TemporaryDirectory() as tmp:
            trace_dir = Path(tmp)
            with (trace_dir / "0.dat").open("w") as f:
                print("time", *(f"v({node})" for node in nodes), *currents, file=f)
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
                    print(ns * 1e-9, *(samples[name] for name in nodes + currents), file=f)
            return ost.evaluate(slug, trace_dir, 5.0)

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


if __name__ == "__main__":
    unittest.main()
