"""Hermetic tests for the UVLO-supervisor bench layer (``sim/harness/uvlo.py``).

No ngspice, no PDK, no ``klt``: these prove the parts of the bench that
decide what a record says. The device table is tied to the DUT netlist that
actually ships, the derived measurements are read against synthetic traces
with known answers, the fleet request is checked for the shape the batch
contract needs, and the offset-gain table is recomputed from the models'
mismatch coefficients and held under the spec's budget.
"""

import math
import sys
import unittest
from pathlib import Path

SIM_DIR = Path(__file__).resolve().parents[1]
if str(SIM_DIR) not in sys.path:
    sys.path.insert(0, str(SIM_DIR))

from harness import gate_driver as gd  # noqa: E402
from harness import report, runner, testbench, uvlo  # noqa: E402
from harness.corners import CORNERS, Corner, PvtPoint  # noqa: E402
from harness.pdk import Pdk  # noqa: E402

REPO_ROOT = SIM_DIR.parent
DUT = REPO_ROOT / "design" / "uvlo.spice"
DUT_CAPTURES = ((b"* DUT\n.subckt d a b\n.ends", "sha-dut"), (b"* load\n.subckt l a b\n.ends", "sha-load"))


def ramp(out_rising=3.95, out_falling=3.75, glitch=None, **overrides):
    """Synthetic uvlo-bench traces: VDDH 0 -> 5.5 V -> 0 at 1 V/ms, 1 us samples,
    OUT following EN below the release level and above it."""
    times = [i * 1e-6 for i in range(11001)]
    rail = [min(t * 1e3, 5.5) if t <= 5.5e-3 else max(0.0, 5.5 - (t - 5.5e-3) * 1e3) for t in times]
    rising_half = [t <= 5.5e-3 for t in times]
    out = [
        (r if up and r >= out_rising else r if (not up and r >= out_falling) else 0.0)
        for r, up in zip(rail, rising_half)
    ]
    if glitch is not None:
        at, height = glitch
        out[at] = height
    traces = {name: [0.0] * len(times) for name in uvlo.node_names()}
    clamped = lambda v: [min(v, r) for r in rail]  # noqa: E731  a node never above its rail
    traces.update({"vddh": rail, "out": out, "en": out, "i_p1": [3.15e-6] * len(times),
                   "i_p2": [3.15e-6] * len(times), "i_p3": [3.15e-6] * len(times),
                   "i_vddh": [22e-6] * len(times), "xu.vr": clamped(1.2433),
                   "xu.a": clamped(0.78), "xu.e2": clamped(0.69), "xu.e3": clamped(0.78)})
    for name, values in overrides.items():
        traces[name] = values if isinstance(values, list) else [float(values)] * len(times)
    return times, traces


class DeviceTable(unittest.TestCase):
    def test_mosfets_match_the_dut_netlist(self):
        """Every MOSFET card of design/uvlo.spice is the table's device, same nodes."""
        cards = {}
        for line in DUT.read_text().splitlines():
            fields = line.split()
            if line.startswith("XM") and "sky130_fd_pr__" in line:
                cards[fields[0][2:]] = tuple(fields[1:5])
        expected = {ref: (drain, gate, source, body) for ref, gate, drain, source, body in uvlo.TRANSISTORS}
        self.assertEqual(cards, expected)

    def test_every_terminal_is_exported_and_unique(self):
        uvlo_devices, load_devices = uvlo.devices()
        names = [d.name for d in uvlo_devices + load_devices]
        self.assertEqual(len(names), len(set(names)))
        exported = set(uvlo.node_names())
        self.assertEqual(len(exported), len(uvlo.node_names()))
        for device in uvlo_devices + load_devices:
            for _, a, b in device.terminal_pairs():
                for node in (a, b):
                    self.assertTrue(node == "0" or node in exported, f"{device.name}: {node} not exported")

    def test_internal_nodes_are_the_schematic_nodes(self):
        """The internal-node list is exactly the DUT's non-port nodes."""
        nodes = set()
        for line in DUT.read_text().splitlines():
            fields = line.split()
            if line.startswith("X") and len(fields) > 3:
                end = next(i for i, f in enumerate(fields) if f.startswith("sky130"))
                nodes.update(fields[1:end])
        ports = {"VDDH", "GND", "EN"}
        self.assertEqual(nodes - ports, set(uvlo.INTERNAL_NODES))


class Evaluate(unittest.TestCase):
    def test_clean_ramp_reads_both_thresholds(self):
        t, traces = ramp()
        result = uvlo.evaluate(t, traces, 5.0)
        self.assertAlmostEqual(result["v_uvlo_rising_v"], 3.95, delta=2e-3)
        self.assertAlmostEqual(result["v_uvlo_falling_v"], 3.75, delta=2e-3)
        self.assertAlmostEqual(result["v_hysteresis_v"], 0.2, delta=4e-3)
        self.assertEqual(result["out_peak_below_release_v"], 0.0)
        self.assertEqual(result["hold_low_violations"], 0.0)
        self.assertGreaterEqual(result["out_at_low_line_v"], 4.5)
        self.assertEqual(result["low_line_violations"], 0.0)
        self.assertAlmostEqual(result["i_vddh_at_point_a"], 22e-6)
        self.assertAlmostEqual(result["pnp_veb_peak_v"], 0.78)
        self.assertAlmostEqual(result["pnp_j_min_a_um2"], 3.15e-6 / (48 * uvlo.PNP_EMITTER_UM2), delta=1e-15)
        self.assertAlmostEqual(result["pnp_j_max_a_um2"], 3.15e-6 / (2 * uvlo.PNP_EMITTER_UM2), delta=1e-15)
        self.assertEqual(result["soa_violations"], 0.0)
        self.assertEqual(result["soa_rail_violations"], 0.0)
        self.assertEqual(result["soa_rail_tail_excursion_v"], 0.0)
        self.assertEqual(result["load_soa_rail_violations"], 0.0)

    def test_point_level_at_the_ramp_peak_is_reached(self):
        """The 5.50 V supply point reads its current at the peak sample, which
        the simulator writes a hair under 5.5 V."""
        t, traces = ramp()
        traces["vddh"] = [v - 1e-7 for v in traces["vddh"]]
        result = uvlo.evaluate(t, traces, 5.5)
        self.assertEqual(result["i_vddh_at_point_a"], 22e-6)

    def test_glitch_below_release_is_a_violation_and_fails_the_manifest_bound(self):
        t, traces = ramp(glitch=(3945, 0.3))  # 5 mV below release
        result = uvlo.evaluate(t, traces, 5.0)
        self.assertAlmostEqual(result["v_uvlo_rising_v"], 3.95, delta=2e-3)
        self.assertAlmostEqual(result["out_peak_below_release_v"], 0.3)
        self.assertEqual(result["hold_low_violations"], 1.0)
        tb = testbench.load(SIM_DIR / "uvlo")
        point = PvtPoint(CORNERS["tt"], 27.0, 5.0)
        results = [runner.PointResult(point=point, status="ok", measurements=result)]
        analysis = report.analyze_results(tb, [point], results, allow_unswept_axes=True)
        failed = {f["measurement"] for f in analysis["failures"]}
        self.assertIn("out_peak_below_release_v", failed)
        self.assertIn("hold_low_violations", failed)

    def test_finite_edges_and_clamp_faults_are_independent_of_trace_resolution(self):
        # A 1 V/ms triangle, with 2 ns output transitions on each half.
        # The 0.3 V samples lie on the straight edges of the coarse trace.
        clean = [(0, 0), (3998, 0), (4000, 0), (4000.002, 1), (4500, 4.5),
                 (5500, 5.5), (7200, 1), (7200.002, 0), (7202, 0), (11000, 0)]
        for name, fault in (
            ("clean", []),
            ("strict clamp", [(3998.5, 0.2), (3998.6, 0)]),
            ("pre-release glitch inside 1 mV", [(3999.8, 0.3), (3999.9, 0)]),
            ("false first trip", [(3999.8, 0.7), (3999.9, 0)]),
            ("post-trip rebound inside 1 mV", [(7200.3, 0.3), (7200.4, 0)]),
        ):
            for refinement in ([], [(4000.0006, 0.3), (7200.0014, 0.3)]):
                points = sorted(clean + fault + refinement)
                t = [us * 1e-6 for us, _ in points]
                rail = [min(us, 11000 - us) * 1e-3 for us, _ in points]
                out = [value for _, value in points]
                traces = {node: [0.0] * len(t) for node in uvlo.node_names()}
                traces.update(vddh=rail, out=out, en=out)
                traces.update({branch: [0.0] * len(t) for branch in ("i_vddh", "i_p1", "i_p2", "i_p3")})
                with self.subTest(name=name, refined=bool(refinement)):
                    result = uvlo.evaluate(t, traces, 5.5)
                    self.assertEqual(result["hold_low_violations"] > 0, bool(fault))
                    if name == "clean":
                        self.assertAlmostEqual(result["v_uvlo_rising_v"], 4.000001, places=9)
                        self.assertAlmostEqual(result["v_uvlo_falling_v"], 3.799999, places=9)

    def test_clamp_boundary_is_interpolated_even_when_no_sample_lands_there(self):
        t, traces = ramp()
        # Spread the falling edge over 20 us: OUT is still above 0.2 V
        # at the guaranteed clamp boundary 1 mV below the 0.5 V trip.
        for i in range(7240, 7261):
            traces["out"][i] = (7260 - i) * 0.1
        # Keeping just the ends of this linear edge leaves the next raw
        # clamped sample at 0 V. Its interpolated boundary is still 0.4 V.
        for skip in (range(0), range(7241, 7260)):
            keep = [i for i in range(len(t)) if i not in skip]
            signals = {name: [v[i] for i in keep] for name, v in traces.items()}
            result = uvlo.evaluate([t[i] for i in keep], signals, 5.0)
            self.assertAlmostEqual(result["out_peak_below_release_v"], 0.4, places=8)
            self.assertGreater(result["hold_low_violations"], 0)

    def test_pnp_density_limits_in_both_manifests(self):
        point = PvtPoint(CORNERS["tt"], 27.0, 5.0)
        t, traces = ramp()
        nominal = uvlo.evaluate(t, traces, point.vdd)
        for experiment in ("uvlo", "uvlo_deadstart"):
            tb = testbench.load(SIM_DIR / experiment)
            for name, limit, outside in (
                ("pnp_j_min_a_um2", 1e-8, math.nextafter(1e-8, 0.0)),
                ("pnp_j_max_a_um2", 1e-5, math.nextafter(1e-5, math.inf)),
            ):
                for density, expected in ((limit, []), (outside, [name])):
                    with self.subTest(experiment=experiment, measurement=name, density=density):
                        result = runner.PointResult(point=point, status="ok", measurements={**nominal, name: density})
                        analysis = report.analyze_results(tb, [point], [result], allow_unswept_axes=True)
                        self.assertEqual([failure["measurement"] for failure in analysis["failures"]], expected)

    def test_release_above_the_low_line_is_a_lockout(self):
        t, traces = ramp(out_rising=4.55)
        result = uvlo.evaluate(t, traces, 5.0)
        self.assertGreaterEqual(result["low_line_violations"], 1.0)
        self.assertLess(result["out_at_low_line_v"], 0.9 * uvlo.LOW_LINE_V)

    def test_soa3_counts_in_the_window_and_reports_the_collapse_tail(self):
        t, traces = ramp()
        rail = traces["vddh"]
        kicks = [v + 0.5 if 2.9 <= v <= 3.1 else 0.0 for v in rail]
        traces["xu.n1"] = kicks
        result = uvlo.evaluate(t, traces, 5.0)
        self.assertGreater(result["soa_rail_violations"], 0.0)
        self.assertEqual(result["soa_violations"], 0.0)
        traces["xu.n1"] = [0.6 if v <= 0.1 else 0.0 for v in rail]
        result = uvlo.evaluate(t, traces, 5.0)
        self.assertEqual(result["soa_rail_violations"], 0.0)
        self.assertAlmostEqual(result["soa_rail_tail_excursion_v"], 0.4)

    def test_terminal_overstress_is_counted_for_both_blocks(self):
        t, traces = ramp()
        traces["xu.x"] = [v + 5.6 for v in traces["vddh"]]
        result = uvlo.evaluate(t, traces, 5.0)
        self.assertGreater(result["soa_violations"], 0.0)
        traces["xu.x"] = [0.0] * len(t)
        traces["xd.gn"] = [v + 5.6 for v in traces["vddh"]]
        result = uvlo.evaluate(t, traces, 5.0)
        self.assertGreater(result["soa_violations"], 0.0)

    def test_never_releasing_or_missing_traces_are_refused(self):
        t, traces = ramp(out_rising=99.0)
        with self.assertRaises(gd.MissingCrossingError):
            uvlo.evaluate(t, traces, 5.0)
        t, traces = ramp()
        del traces["xu.tap"]
        with self.assertRaises(gd.TraceError):
            uvlo.evaluate(t, traces, 5.0)
        del traces["i_p1"]
        with self.assertRaises(KeyError):
            uvlo.evaluate(t, traces, 5.0)


class FleetRequest(unittest.TestCase):
    def test_portable_deck_rewrites_exactly_the_two_host_paths(self):
        tb = testbench.load(SIM_DIR / "uvlo")
        pdk = Pdk(name="sky130", path=Path("/nonexistent/pdk/sky130A"), variant="sky130A", source="test",
                  model_lib_rel="libs.tech/combined/sky130.lib.spice")
        point = PvtPoint(CORNERS["sf"], -40.0, 4.5)
        deck = uvlo.portable_deck(tb, pdk, point, uvlo.duts_from(DUT_CAPTURES))
        self.assertIn('.lib "$PDK_ROOT/sky130A/libs.tech/combined/sky130.lib.spice" sf', deck)
        self.assertIn('.include "uvlo_tb.spice"', deck)
        self.assertNotIn(str(SIM_DIR), deck)
        self.assertNotIn("/nonexistent", deck)
        self.assertIn(".subckt d a b", deck)

    def test_portable_deck_refuses_a_deck_it_cannot_make_portable(self):
        tb = testbench.load(SIM_DIR / "uvlo")
        pdk = Pdk(name="sky130", path=Path("/nonexistent/pdk/sky130A"), variant="sky130A", source="test",
                  model_lib_rel="libs.tech/combined/sky130.lib.spice")
        two_sections = PvtPoint(Corner("two", ("tt", "ff")), 27.0, 5.0)
        with self.assertRaises(uvlo.BenchError):
            uvlo.portable_deck(tb, pdk, two_sections, uvlo.duts_from(DUT_CAPTURES))

    def test_batch_request_declares_every_unit_and_the_pdk_gate(self):
        request = uvlo.batch_request(["tt_27c_5.00v", "sf_-40c_4.50v"], 900)
        self.assertEqual(request["backend"], "batch")
        self.assertEqual(request["models"], {"pdk": "sky130A"})
        self.assertEqual([d["id"] for d in request["decks"]], ["tt_27c_5.00v", "sf_-40c_4.50v"])
        for deck in request["decks"]:
            self.assertEqual(deck["deck"], f"decks/{deck['id']}.spice")
            self.assertEqual(deck["outputs"], ["traces/0.dat"])
            self.assertEqual(deck["timeout_s"], 900)
        self.assertTrue(request["options"]["require_pdk_match"])
        self.assertEqual(request["batch"]["capacity_wait_s"], uvlo.BATCH_CAPACITY_WAIT_S)


class OffsetBudget(unittest.TestCase):
    def test_every_source_under_the_spec_budget(self):
        rss = uvlo.offset_rss_v()
        self.assertLessEqual(rss, 0.067, f"offset RSS {rss * 1e3:.1f} mV exceeds the 67 mV budget")
        self.assertGreater(rss, 0.0)

    def test_gains_follow_from_the_sizing(self):
        """The dominant gains are the PTAT ratio M (R2/R1) for everything inside
        the reference loop and the divider ratio for the comparator."""
        sources = dict((name, gain) for name, _, gain in uvlo.offset_sources())
        m_ptat = uvlo.R2_OHMS / uvlo.R1_OHMS * uvlo.TRIP_RISING_NOMINAL_V / uvlo.VREF_NOMINAL_V
        self.assertAlmostEqual(sources["amplifier pair PA/PB threshold"], m_ptat, places=6)
        to_trip = uvlo.TRIP_RISING_NOMINAL_V / uvlo.VREF_NOMINAL_V
        self.assertAlmostEqual(sources["comparator pair NC1/NC2 threshold"], to_trip, places=6)
        self.assertAlmostEqual(sources["divider ratio (RT1 + RT2) / RB"], uvlo.TRIP_RISING_NOMINAL_V - uvlo.VREF_NOMINAL_V, places=6)
        self.assertAlmostEqual(sources["Q3 Vbe Is"], uvlo.VT_NOMINAL_V * to_trip, places=6)
        for name, sigma, gain in uvlo.offset_sources():
            self.assertGreater(sigma, 0.0, name)
            self.assertGreater(gain, 0.0, name)
            self.assertTrue(math.isfinite(sigma * gain), name)


if __name__ == "__main__":
    unittest.main()
