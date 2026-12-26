"""Hermetic tests for the gate-driver measurement extractors (issue #2).

    python3 -m unittest discover -s sim/tests -v

Standard-library ``unittest`` only, and deliberately **PDK-free and
ngspice-free**: every waveform here is synthetic, built from breakpoints so
each answer is known analytically, and the suite runs on a bare runner with
nothing but ``python3``. It follows the harness's import convention -- put
``sim/`` on ``sys.path`` and import the ``harness`` package -- rather than
requiring the repo to be installed.

What this suite establishes, and what it does not
-------------------------------------------------

Each extractor in ``harness/gate_driver.py`` is proven on a trace whose
crossings, charges and peaks are computed by hand, in both polarities, at
each supply point of the 45-point grid. Each planted fault is proven to be
*rejected*:

- a cold-lockout UVLO threshold (``4.55 V``, above the ``4.50 V`` low line)
  fails the operating-supply gate, and a threshold *at* the line fails too;
- a ``1.2 V`` power-up glitch fails the ``0.2 V`` hold-low bound although
  the trace settles low;
- a shoot-through overlap of ``0.3 nC`` fails the ``0.25 nC`` bound, and a
  terminal overvoltage fails the SOA check;
- a missing or incomplete crossing (an output edge that never starts or
  never completes) is refused, never timed.

A control whose known-bad variant passes is a broken control, so each
negative test also pins what a *lazy* checker would have done -- read the
settled value, infer every terminal's limit from the device's supply rating,
time an edge against a nominal rail -- and shows the extractor does not.

Limits in this file are fixture values. They coincide with rows of
``spec/target-spec.md`` where that was convenient, but that document is
*proposed*: nothing here ratifies a bound, and nothing here is physical
evidence. The suite proves the extractors read a waveform correctly; the
block's own signoff comes from recorded PDK-backed runs (issue #3).
"""

from __future__ import annotations

import sys
import unittest
from bisect import bisect_right
from pathlib import Path
from typing import ClassVar

SIM_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SIM_DIR))

from harness import gate_driver as gd  # noqa: E402
from harness import report  # noqa: E402
from harness.corners import (  # noqa: E402
    DEFAULT_TEMPERATURES_C,
    DuplicateArtifactError,
    PvtPoint,
    build_grid,
    check_unique_artifact_ids,
    resolve_corners,
    supply_points,
)
from harness.gate_driver import Device  # noqa: E402
from harness.runner import PointResult  # noqa: E402

NS = 1e-9

#: Fixture bounds, in the units the spec rows use. Fixture values, not limits.
Q_ST_MAX_C = 0.25e-9
HOLD_LOW_MAX_V = 0.20
T_PD_MAX_S = 25e-9
I_PK_SRC_MIN_A = 0.30
I_PK_SNK_MIN_A = 0.25

CORNERS = ("tt", "ff", "ss", "fs", "sf")


def n0():
    """Grid point N0: typical, 27 degC, nominal supply."""
    return next(p for p in gd.p45_grid() if (p.corner.name, p.temp_c, p.vdd) == ("tt", 27.0, 5.0))


def evaluated(measurements, checks):
    """``report.evaluate_checks`` over one nominal point -- the generic bound evaluator."""
    result = PointResult(point=n0(), status="ok", measurements=measurements)
    return report.evaluate_checks(checks, [result], report.summarize([result], list(checks)))


def pwl(times, points):
    """Piecewise-linear waveform through ``points`` ``[(t, v), ...]``, flat beyond the ends."""
    xs = [x for x, _ in points]
    ys = [y for _, y in points]
    out = []
    for x in times:
        if x <= xs[0]:
            out.append(ys[0])
        elif x >= xs[-1]:
            out.append(ys[-1])
        else:
            index = bisect_right(xs, x) - 1
            out.append(ys[index] + (ys[index + 1] - ys[index]) * (x - xs[index]) / (xs[index + 1] - xs[index]))
    return out


def pulse(times, level, t_start, t_stop):
    """``level`` between ``t_start`` (inclusive) and ``t_stop`` (exclusive), else zero."""
    return [level if t_start <= t < t_stop else 0.0 for t in times]


class TimeAssertions(unittest.TestCase):
    def assert_ns(self, seconds, ns):
        self.assertAlmostEqual(seconds, ns * NS, delta=1e-18)

    def assert_measurement_set(self, measured, expected):
        self.assertEqual(set(measured), set(expected))
        for name in expected:
            self.assertAlmostEqual(measured[name], expected[name], delta=1e-18)


# ---------------------------------------------------------------------------
# TIM.1-3: propagation delay and 10-90 % transition times
# ---------------------------------------------------------------------------

PERIOD_NS = 10_000
IN_EDGE_NS = 1
DELAY_LH_NS, RISE_NS = 10.0, 25.0
DELAY_HL_NS, FALL_NS = 8.0, 20.0
END_NS = 21_000
T_PD_LH_NS = DELAY_LH_NS + 0.5 * RISE_NS - 0.5 * IN_EDGE_NS
T_PD_HL_NS = DELAY_HL_NS + 0.5 * FALL_NS - 0.5 * IN_EDGE_NS
T_R_NS = 0.8 * RISE_NS
T_F_NS = 0.8 * FALL_NS


def edge_traces(vddl, vddh, *, stop_ns=END_NS):
    """Two 100 kHz periods: IN with 1 ns edges, OUT answering with linear ramps."""
    times = [n * NS for n in range(int(stop_ns) + 1)]
    in_points, out_points = [], []
    for period in range(2):
        rise_at = 5_000 + period * PERIOD_NS
        fall_at = 10_000 + period * PERIOD_NS
        in_points += [
            (rise_at * NS, 0.0), ((rise_at + IN_EDGE_NS) * NS, vddl),
            (fall_at * NS, vddl), ((fall_at + IN_EDGE_NS) * NS, 0.0),
        ]
        out_points += [
            ((rise_at + DELAY_LH_NS) * NS, 0.0), ((rise_at + DELAY_LH_NS + RISE_NS) * NS, vddh),
            ((fall_at + DELAY_HL_NS) * NS, vddh), ((fall_at + DELAY_HL_NS + FALL_NS) * NS, 0.0),
        ]
    return times, pwl(times, in_points), pwl(times, out_points)


class TimingTests(TimeAssertions):
    def test_both_polarities_match_analytic_crossings_at_every_supply_point(self):
        for vddl, vddh in gd.SUPPLY_POINTS_V:
            with self.subTest(vddl=vddl, vddh=vddh):
                times, v_in, v_out = edge_traces(vddl, vddh)
                result = gd.timing(times, v_in, v_out, vddl=vddl, vddh=vddh)
                self.assertEqual([e.direction for e in result.lh], ["lh", "lh"])
                self.assertEqual([e.direction for e in result.hl], ["hl", "hl"])
                for period, edge in enumerate(result.lh):
                    base = period * PERIOD_NS
                    self.assert_ns(edge.t_in, 5_000.5 + base)
                    self.assert_ns(edge.t_out, 5_000.5 + T_PD_LH_NS + base)
                    self.assert_ns(edge.t_start, 5_000 + DELAY_LH_NS + 0.1 * RISE_NS + base)
                    self.assert_ns(edge.t_stop, 5_000 + DELAY_LH_NS + 0.9 * RISE_NS + base)
                    self.assert_ns(edge.t_pd, T_PD_LH_NS)
                    self.assert_ns(edge.t_edge, T_R_NS)
                for period, edge in enumerate(result.hl):
                    self.assert_ns(edge.t_in, 10_000.5 + period * PERIOD_NS)
                    self.assert_ns(edge.t_pd, T_PD_HL_NS)
                    self.assert_ns(edge.t_edge, T_F_NS)
                self.assert_measurement_set(
                    result.summary(),
                    {"t_pd_lh_s": T_PD_LH_NS * NS, "t_pd_hl_s": T_PD_HL_NS * NS, "t_r_s": T_R_NS * NS,
                     "t_f_s": T_F_NS * NS, "t_pd_s": T_PD_LH_NS * NS},
                )

    def test_crossings_are_interpolated_between_samples(self):
        times, v_in, v_out = edge_traces(1.8, 5.0)
        edge = gd.timing(times, v_in, v_out, vddl=1.8, vddh=5.0).lh[0]
        for value in (edge.t_in, edge.t_out, edge.t_start, edge.t_stop):
            self.assertNotAlmostEqual(value / NS, round(value / NS), places=9)
        self.assert_ns(edge.t_out, 5_022.5)

    def test_levels_come_from_the_trace_s_own_supplies_not_from_nominal(self):
        times, v_in, v_out = edge_traces(1.98, 5.50)
        right = gd.timing(times, v_in, v_out, vddl=1.98, vddh=5.50)
        self.assert_ns(right.lh[0].t_pd, T_PD_LH_NS)
        self.assert_ns(right.lh[0].t_edge, T_R_NS)
        wrong = gd.timing(times, v_in, v_out, vddl=1.80, vddh=5.00)
        self.assert_ns(wrong.lh[0].t_pd, DELAY_LH_NS + RISE_NS * 2.5 / 5.5 - IN_EDGE_NS * 0.9 / 1.98)
        self.assert_ns(wrong.lh[0].t_edge, RISE_NS * 0.8 * 5.0 / 5.5)
        self.assertNotAlmostEqual(wrong.lh[0].t_pd, right.lh[0].t_pd, places=15)
        self.assertNotAlmostEqual(wrong.lh[0].t_edge, right.lh[0].t_edge, places=15)

    def test_a_nominal_level_above_the_trace_s_swing_is_a_missing_crossing(self):
        times, v_in, v_out = edge_traces(1.62, 4.50)
        self.assert_ns(gd.timing(times, v_in, v_out, vddl=1.62, vddh=4.50).lh[0].t_pd, T_PD_LH_NS)
        with self.assertRaises(gd.MissingCrossingError):
            gd.timing(times, v_in, v_out, vddl=1.80, vddh=5.00)

    def test_summary_feeds_the_generic_spec_evaluator(self):
        times, v_in, v_out = edge_traces(1.8, 5.0)
        measured = gd.timing(times, v_in, v_out, vddl=1.8, vddh=5.0).summary()
        checks = {"t_pd_s": {"max": T_PD_MAX_S}, "t_r_s": {"max": 20e-9}, "t_f_s": {"max": 20e-9}}
        self.assertEqual(evaluated(measured, checks), [])

    def test_planted_slow_edge_fails_the_delay_bound_in_the_generic_evaluator(self):
        failures = evaluated({"t_pd_s": 30e-9}, {"t_pd_s": {"max": T_PD_MAX_S}})
        self.assertEqual([(f["measurement"], f["kind"]) for f in failures], [("t_pd_s", "max")])


class TimingNegativeControls(TimeAssertions):
    def test_output_stuck_low_is_a_missing_crossing(self):
        times, v_in, _ = edge_traces(1.8, 5.0)
        with self.assertRaisesRegex(gd.MissingCrossingError, "lh edges do not pair"):
            gd.timing(times, v_in, [0.0] * len(times), vddl=1.8, vddh=5.0)

    def test_truncated_edge_never_reaching_90_percent_is_refused(self):
        times, v_in, v_out = edge_traces(1.8, 5.0, stop_ns=15_000 + 10 + 17)
        self.assertGreater(v_out[-1], 0.5 * 5.0)
        self.assertLess(v_out[-1], 0.9 * 5.0)
        with self.assertRaisesRegex(gd.MissingCrossingError, "OUT crosses 10% / 50% / 90% of VDDH 2 / 2 / 1"):
            gd.timing(times, v_in, v_out, vddl=1.8, vddh=5.0)

    def test_input_that_never_moves_has_nothing_to_time(self):
        times, _, v_out = edge_traces(1.8, 5.0)
        with self.assertRaisesRegex(gd.MissingCrossingError, "IN never crosses 50 % of VDDL"):
            gd.timing(times, [0.0] * len(times), v_out, vddl=1.8, vddh=5.0)

    def test_non_finite_sample_is_refused_before_any_crossing_is_read(self):
        for bad in (float("nan"), float("inf"), True, "0.5"):
            with self.subTest(bad=bad):
                times, v_in, v_out = edge_traces(1.8, 5.0)
                v_out[5_020] = bad
                with self.assertRaises(gd.TraceError) as caught:
                    gd.timing(times, v_in, v_out, vddl=1.8, vddh=5.0)
                self.assertNotIsInstance(caught.exception, gd.MissingCrossingError)
                self.assertIn("trace 'v_out', sample 5020", str(caught.exception))

    def test_malformed_traces_are_refused(self):
        times, v_in, v_out = edge_traces(1.8, 5.0)
        with self.assertRaisesRegex(gd.TraceError, "has 100 samples; the time axis has"):
            gd.timing(times, v_in[:100], v_out, vddl=1.8, vddh=5.0)
        with self.assertRaisesRegex(gd.TraceError, "not strictly increasing"):
            gd.timing([0.0, 1e-9, 1e-9, 2e-9], [0, 1, 1, 0], [0, 0, 1, 1], vddl=1.8, vddh=5.0)
        with self.assertRaisesRegex(gd.TraceError, "at least two"):
            gd.timing([0.0], [0.0], [0.0], vddl=1.8, vddh=5.0)
        with self.assertRaisesRegex(gd.TraceError, "vddh must be greater than zero"):
            gd.timing(times, v_in, v_out, vddl=1.8, vddh=0.0)


# ---------------------------------------------------------------------------
# DRV.2-5: peak source / sink current and effective on-resistance
# ---------------------------------------------------------------------------

def current_traces():
    times = [n * NS for n in range(101)]
    i_out = pwl(times, [
        (0, 0.0), (10 * NS, 0.0), (12 * NS, 0.40), (20 * NS, 0.40), (24 * NS, 0.0),
        (50 * NS, 0.0), (52 * NS, -0.30), (60 * NS, -0.30), (64 * NS, 0.0),
    ])
    return times, i_out


I_PK_CHECKS = {"i_peak_source_a": {"min": I_PK_SRC_MIN_A}, "i_peak_sink_a": {"min": I_PK_SNK_MIN_A}}


class PeakCurrentTests(unittest.TestCase):
    def test_source_is_positive_sink_is_negative_and_both_report_as_amplitudes(self):
        times, i_out = current_traces()
        peak = gd.peak_currents(times, i_out)
        self.assertAlmostEqual(peak.source_a, 0.40, places=12)
        self.assertAlmostEqual(peak.sink_a, 0.30, places=12)
        self.assertEqual(peak.t_source, 12 * NS)
        self.assertEqual(peak.t_sink, 52 * NS)
        self.assertEqual(peak.as_dict(), {"i_peak_source_a": peak.source_a, "i_peak_sink_a": peak.sink_a})
        self.assertEqual(evaluated(peak.as_dict(), I_PK_CHECKS), [])

    def test_reversed_probe_swaps_source_and_sink(self):
        times, i_out = current_traces()
        reversed_probe = gd.peak_currents(times, [-value for value in i_out])
        self.assertAlmostEqual(reversed_probe.source_a, 0.30, places=12)
        self.assertAlmostEqual(reversed_probe.sink_a, 0.40, places=12)

    def test_sink_only_trace_reports_no_source_current_and_fails_its_bound(self):
        times, _ = current_traces()
        peak = gd.peak_currents(times, pulse(times, -0.5, 10 * NS, 20 * NS))
        self.assertEqual(peak.source_a, 0.0)
        self.assertAlmostEqual(peak.sink_a, 0.5, places=12)
        failures = evaluated(peak.as_dict(), I_PK_CHECKS)
        self.assertEqual([(f["measurement"], f["kind"]) for f in failures], [("i_peak_source_a", "min")])

    def test_non_finite_current_is_refused(self):
        times, i_out = current_traces()
        i_out[15] = float("nan")
        with self.assertRaises(gd.TraceError):
            gd.peak_currents(times, i_out)


class OnResistanceTests(unittest.TestCase):
    def test_each_pull_is_voltage_across_over_current_through(self):
        self.assertAlmostEqual(gd.pullup_resistance(vddh=5.0, v_out=2.5, i_out=0.5), 5.0, places=12)
        self.assertAlmostEqual(gd.pulldown_resistance(v_out=2.5, i_out=-0.625), 4.0, places=12)

    def test_wrong_sign_current_is_an_error_not_a_resistance(self):
        with self.assertRaisesRegex(gd.TraceError, "sourcing current"):
            gd.pullup_resistance(vddh=5.0, v_out=2.5, i_out=-0.5)
        with self.assertRaisesRegex(gd.TraceError, "sinking current"):
            gd.pulldown_resistance(v_out=2.5, i_out=0.625)
        with self.assertRaisesRegex(gd.TraceError, "VDDH above the forced V_OUT"):
            gd.pullup_resistance(vddh=2.5, v_out=2.5, i_out=0.5)
        with self.assertRaisesRegex(gd.TraceError, "forced V_OUT above GND"):
            gd.pulldown_resistance(v_out=0.0, i_out=-0.5)
        with self.assertRaisesRegex(gd.TraceError, "finite real number"):
            gd.pulldown_resistance(v_out=2.5, i_out=float("nan"))


# ---------------------------------------------------------------------------
# ST.1: shoot-through charge from separate pull-up / pull-down currents
# ---------------------------------------------------------------------------

def overlap_traces(up_level, down_level, *, up_window=(10, 12), down_window=(10, 12)):
    times = [n * NS for n in range(41)]
    return (
        times,
        pulse(times, up_level, up_window[0] * NS, up_window[1] * NS),
        pulse(times, down_level, down_window[0] * NS, down_window[1] * NS),
    )


class ShootThroughTests(unittest.TestCase):
    def test_overlap_pulse_of_known_charge(self):
        for up, down in ((0.10, 0.10), (0.40, 0.10), (0.10, 0.40)):
            with self.subTest(up=up, down=down):
                times, i_up, i_down = overlap_traces(up, down)
                self.assertAlmostEqual(gd.shoot_through_charge(times, i_up, i_down), 0.2e-9, places=18)

    def test_clean_non_overlapping_edge_carries_no_crowbar_charge(self):
        times, i_up, i_down = overlap_traces(0.5, 0.5, down_window=(30, 32))
        self.assertEqual(gd.shoot_through_charge(times, i_up, i_down), 0.0)

    def test_load_current_alone_cannot_see_the_crowbar(self):
        times, i_up, i_down = overlap_traces(0.5, 0.5)
        self.assertEqual(max(a - b for a, b in zip(i_up, i_down)), 0.0)
        self.assertAlmostEqual(gd.shoot_through_charge(times, i_up, i_down), 1.0e-9, places=18)

    def test_backward_device_current_is_not_crowbar_charge(self):
        times, i_up, i_down = overlap_traces(0.3, -0.05)
        self.assertEqual(gd.shoot_through_charge(times, i_up, i_down), 0.0)

    def test_per_edge_charge_from_an_edge_train(self):
        times = [n * NS for n in range(101)]
        up = [a + b for a, b in zip(pulse(times, 0.10, 20 * NS, 22 * NS), pulse(times, 0.06, 60 * NS, 63 * NS))]
        down = list(up)
        for window, expected in (((10 * NS, 30 * NS), 0.2e-9), ((50 * NS, 70 * NS), 0.18e-9)):
            with self.subTest(window=window):
                t_crop, traces = gd.crop(times, {"up": up, "down": down}, *window)
                charge = gd.shoot_through_charge(t_crop, traces["up"], traces["down"])
                self.assertAlmostEqual(charge, expected, places=18)
        self.assertAlmostEqual(gd.shoot_through_charge(times, up, down), 0.38e-9, places=18)

    def test_planted_overlap_fails_the_bound_in_the_generic_evaluator(self):
        times, i_up, i_down = overlap_traces(0.15, 0.15)
        charge = gd.shoot_through_charge(times, i_up, i_down)
        self.assertAlmostEqual(charge, 0.3e-9, places=18)
        failures = evaluated({"q_shoot_c": charge}, {"q_shoot_c": {"max": Q_ST_MAX_C}})
        self.assertEqual(
            [(f["measurement"], f["kind"], f["at"]) for f in failures], [("q_shoot_c", "max", "tt_27c_5.00v")]
        )


class CropTests(unittest.TestCase):
    VALUES: ClassVar[list[float]] = [float(n) for n in range(11)]

    def test_bounds_between_samples_are_interpolated(self):
        times = [n * NS for n in range(11)]
        t_crop, traces = gd.crop(times, {"v": self.VALUES}, 2.5 * NS, 7.5 * NS)
        self.assertEqual(t_crop, [2.5 * NS, 3 * NS, 4 * NS, 5 * NS, 6 * NS, 7 * NS, 7.5 * NS])
        for value, expected in zip(traces["v"], (2.5, 3, 4, 5, 6, 7, 7.5)):
            self.assertAlmostEqual(value, expected, places=12)

    def test_window_shorter_than_a_sample_interval_keeps_both_bounds(self):
        times = [n * NS for n in range(11)]
        t_crop, traces = gd.crop(times, {"v": self.VALUES}, 2.1 * NS, 2.2 * NS)
        self.assertEqual(t_crop, [2.1 * NS, 2.2 * NS])
        for value, expected in zip(traces["v"], (2.1, 2.2)):
            self.assertAlmostEqual(value, expected, places=12)

    def test_window_outside_or_empty_is_refused(self):
        times = [n * NS for n in range(11)]
        with self.assertRaisesRegex(gd.TraceError, "outside the trace"):
            gd.crop(times, {"v": self.VALUES}, 5 * NS, 50 * NS)
        with self.assertRaisesRegex(gd.TraceError, "empty"):
            gd.crop(times, {"v": self.VALUES}, 5 * NS, 5 * NS)


# ---------------------------------------------------------------------------
# UVL.1-5: thresholds and hysteresis from a commanded-on supply ramp
# ---------------------------------------------------------------------------

RAMP_DT_S = 10e-6
RAMP_SLOPE_V_PER_S = 1e3
RAMP_PEAK_V = 5.5
RAMP_GAIN = 20.0
V_RELEASE, V_DROP = 3.957, 3.757


def uvlo_ramp(v_release, v_drop, *, falling=True):
    """``VDDH`` 0 -> 5.5 V -> 0 at 1 V/ms with IN high; OUT switches at the thresholds.

    OUT is ``0.5 V + gain * (VDDH - threshold)``, clamped, so it passes
    ``0.5 V`` exactly where ``VDDH`` passes the threshold, and linearly.
    """
    t_peak = RAMP_PEAK_V / RAMP_SLOPE_V_PER_S
    samples = round(t_peak / RAMP_DT_S)
    times = [index * RAMP_DT_S for index in range((2 * samples if falling else samples) + 1)]
    rail = [
        RAMP_SLOPE_V_PER_S * t if index <= samples else RAMP_PEAK_V - RAMP_SLOPE_V_PER_S * (t - t_peak)
        for index, t in enumerate(times)
    ]
    out = []
    for index, v in enumerate(rail):
        threshold = v_release if index <= samples else v_drop
        out.append(min(max(0.5 + RAMP_GAIN * (v - threshold), 0.0), v))
    return times, rail, out


class UvloTests(unittest.TestCase):
    def test_thresholds_are_the_rail_voltage_at_output_enable_and_disable(self):
        thresholds = gd.uvlo_thresholds(*uvlo_ramp(V_RELEASE, V_DROP))
        self.assertAlmostEqual(thresholds.v_rising, V_RELEASE, places=9)
        self.assertAlmostEqual(thresholds.v_falling, V_DROP, places=9)
        self.assertAlmostEqual(thresholds.hysteresis_v, 0.200, places=9)
        self.assertAlmostEqual(thresholds.t_rising, 3.957e-3, places=12)
        self.assertAlmostEqual(thresholds.t_falling, 5.5e-3 + (5.5 - 3.757) * 1e-3, places=12)
        self.assertEqual(
            thresholds.as_dict(),
            {"v_uvlo_rising_v": thresholds.v_rising, "v_uvlo_falling_v": thresholds.v_falling,
             "v_hysteresis_v": thresholds.hysteresis_v, "t_uvlo_rising_s": thresholds.t_rising,
             "t_uvlo_falling_s": thresholds.t_falling},
        )

    def test_hysteresis_is_rising_minus_falling(self):
        self.assertAlmostEqual(gd.uvlo_thresholds(*uvlo_ramp(4.2, 3.7)).hysteresis_v, 0.5, places=9)
        self.assertAlmostEqual(gd.uvlo_thresholds(*uvlo_ramp(3.7, 4.2)).hysteresis_v, -0.5, places=9)

    def test_planted_cold_lockout_threshold_fails_the_operating_supply_gate(self):
        for v_release, fails in ((V_RELEASE, False), (4.3, False), (4.55, True), (5.3, True)):
            with self.subTest(v_release=v_release):
                thresholds = gd.uvlo_thresholds(*uvlo_ramp(v_release, 3.75))
                failures = gd.operating_supply_gate(thresholds.v_rising)
                self.assertEqual(bool(failures), fails, failures)
                if fails:
                    self.assertIn(
                        f"UVLO rising threshold {v_release} V is not below the minimum operating VDDH 4.5 V",
                        failures[0],
                    )

    def test_threshold_at_the_low_line_fails_and_one_below_passes(self):
        self.assertEqual(gd.operating_supply_gate(4.49), [])
        self.assertEqual(len(gd.operating_supply_gate(4.50)), 1)
        self.assertEqual(len(gd.operating_supply_gate(4.5000001)), 1)
        self.assertEqual(gd.corners.supply_points()[0], 4.5)

    def test_gate_follows_a_supplied_low_line(self):
        self.assertEqual(gd.operating_supply_gate(4.10, v_ddh_min=4.20), [])
        self.assertEqual(len(gd.operating_supply_gate(4.20, v_ddh_min=4.20)), 1)
        with self.assertRaises(gd.TraceError):
            gd.operating_supply_gate(float("nan"))
        with self.assertRaises(gd.TraceError):
            gd.operating_supply_gate(3.9, v_ddh_min=0.0)


class UvloNegativeControls(unittest.TestCase):
    def test_ramp_that_never_releases_is_an_error_not_a_threshold(self):
        with self.assertRaisesRegex(gd.MissingCrossingError, "ramped up to 5.5 V: the driver never released"):
            gd.uvlo_thresholds(*uvlo_ramp(5.8, 3.757))

    def test_ramp_that_never_drops_the_output_back_is_refused(self):
        with self.assertRaisesRegex(gd.MissingCrossingError, "never fell back"):
            gd.uvlo_thresholds(*uvlo_ramp(V_RELEASE, V_DROP, falling=False))

    def test_planted_uvlo_pull_down_disabled_fails_hold_low_below_release(self):
        times, rail, healthy_out = uvlo_ramp(V_RELEASE, V_DROP)
        disabled_out = [min(v, 2.0) for v in rail]
        for label, out, fails in (("healthy", healthy_out, False), ("planted", disabled_out, True)):
            with self.subTest(label):
                release_t = gd.uvlo_thresholds(times, rail, out).t_rising
                t_crop, traces = gd.crop(times, {"v_out": out}, 0.0, release_t - 100e-6)
                failures = gd.hold_low_check(t_crop, traces["v_out"], v_max=HOLD_LOW_MAX_V)
                self.assertEqual(bool(failures), fails, failures)

    def test_a_droop_on_the_rising_ramp_is_not_the_falling_threshold(self):
        times, rail, out = uvlo_ramp(V_RELEASE, V_DROP)
        droop = [0.0 if 4.40 <= v <= 4.60 and t <= 5.5e-3 else value for t, v, value in zip(times, rail, out)]
        self.assertGreater(sum(1 for t, v in zip(times, rail) if 4.40 <= v <= 4.60 and t <= 5.5e-3), 0)
        thresholds = gd.uvlo_thresholds(times, rail, droop)
        self.assertAlmostEqual(thresholds.v_rising, V_RELEASE, places=9)
        self.assertAlmostEqual(thresholds.v_falling, V_DROP, places=9)
        self.assertAlmostEqual(thresholds.hysteresis_v, 0.200, places=9)


# ---------------------------------------------------------------------------
# FS.1 / NC-1: OUT held low while VDDL is absent
# ---------------------------------------------------------------------------

def failsafe_trace(glitch_v=0.0, glitch_index=None):
    """``VDDL`` = 0; ``VDDH`` ramps 0 -> 5.5 V in 1 ms, then holds; OUT sits on a 30 mV floor."""
    times = [index * 1e-6 for index in range(1_201)]
    rail = [5.5 * min(t, 1e-3) / 1e-3 for t in times]
    out = [0.02 + 0.01 * v / 5.5 for v in rail]
    if glitch_index is not None:
        out[glitch_index] = glitch_v
    return times, rail, out


class HoldLowTests(unittest.TestCase):
    def test_clean_power_up_stays_below_the_bound(self):
        times, _, out = failsafe_trace()
        self.assertEqual(gd.hold_low_check(times, out, v_max=HOLD_LOW_MAX_V), [])

    def test_planted_glitch_fails_although_the_trace_settles_low(self):
        times, _, out = failsafe_trace(glitch_v=1.2, glitch_index=400)
        self.assertLess(out[-1], HOLD_LOW_MAX_V)
        self.assertLess(max(out[:400] + out[401:]), HOLD_LOW_MAX_V)
        failures = gd.hold_low_check(times, out, v_max=HOLD_LOW_MAX_V)
        self.assertEqual(len(failures), 1)
        self.assertIn("OUT peaked at 1.2 V at t=0.0004 s, not below the 0.2 V hold-low bound", failures[0])

    def test_non_finite_sample_is_refused_not_skipped(self):
        times, _, out = failsafe_trace()
        out[400] = float("nan")
        with self.assertRaises(gd.TraceError):
            gd.hold_low_check(times, out, v_max=HOLD_LOW_MAX_V)
        with self.assertRaises(gd.TraceError):
            gd.hold_low_check(times, out, v_max=0.0)


# ---------------------------------------------------------------------------
# SOA: per-device, per-terminal limits, never inferred
# ---------------------------------------------------------------------------

G5V0D10V5 = {"gs": 5.5, "gd": 5.5, "ds": 11.0}
MP = Device("MP", gate="v_gp", drain="v_out", source="v_vddh")
MN = Device("MN", gate="v_gn", drain="v_out", source="gnd")


GP_OFF_THEN_ON = [(0, 5.5), (10 * NS, 5.5), (15 * NS, 0.0), (25 * NS, 0.0), (30 * NS, 5.5), (40 * NS, 5.5)]
GN_OFF_THEN_ON = [(0, 0.0), (10 * NS, 0.0), (15 * NS, 5.5), (25 * NS, 5.5), (30 * NS, 0.0), (40 * NS, 0.0)]
OUT_RC_RISE = [(0, 0.0), (12 * NS, 0.0), (32 * NS, 5.5), (40 * NS, 5.5)]
GP_PLANTED_OVERSHOOT = [
    (0, 5.5), (10 * NS, 5.5), (15 * NS, -0.2), (25 * NS, -0.2), (30 * NS, 5.5), (40 * NS, 5.5),
]
OUT_PLANTED_DRAIN_KICK = [
    (0, 0.0), (4.5 * NS, 0.0), (5 * NS, 10.0), (5.5 * NS, 0.0), (12 * NS, 0.0), (32 * NS, 5.5), (40 * NS, 5.5),
]
BOTH_LIMITS = {"MP": G5V0D10V5, "MN": G5V0D10V5}


def output_stage_traces(v_gp_points=None, v_out_points=None):
    """A complementary output stage swinging OUT 0 -> 5.5 V over 20 ns, gates rail to rail."""
    times = [n * NS for n in range(41)]
    return times, {
        "v_vddh": [5.5] * len(times),
        "gnd": [0.0] * len(times),
        "v_gp": pwl(times, v_gp_points or GP_OFF_THEN_ON),
        "v_gn": pwl(times, GN_OFF_THEN_ON),
        "v_out": pwl(times, v_out_points or OUT_RC_RISE),
    }


def stresses_of(times, traces, devices):
    return {(s.device, s.terminal): s for s in gd.terminal_stresses(times, traces, devices)}


class SoaTests(unittest.TestCase):
    def test_peak_terminal_differences_match_hand_computation(self):
        times, traces = output_stage_traces()
        stresses = stresses_of(times, traces, [MP, MN])
        self.assertEqual(len(stresses), 6)
        for key, expected, t_peak_ns in (
            (("MP", "gs"), 5.5, 15), (("MP", "gd"), 5.5, 0), (("MP", "ds"), 5.5, 0),
            (("MN", "gs"), 5.5, 15), (("MN", "gd"), 5.5, 32), (("MN", "ds"), 5.5, 32),
        ):
            with self.subTest(key):
                self.assertAlmostEqual(stresses[key].v_peak, expected, places=12)
                self.assertAlmostEqual(stresses[key].t_peak, t_peak_ns * NS, delta=1e-18)

    def test_off_device_sees_the_full_output_on_its_drain(self):
        times, traces = output_stage_traces(v_out_points=[(0, 0.0), (40 * NS, 5.5)])
        traces["v_gn"] = [0.0] * len(times)
        stresses = stresses_of(times, traces, [Device("MN", "v_gn", "v_out", "gnd")])
        self.assertAlmostEqual(stresses[("MN", "gd")].v_peak, 5.5, places=12)
        self.assertAlmostEqual(stresses[("MN", "ds")].v_peak, 5.5, places=12)
        self.assertEqual(stresses[("MN", "gs")].v_peak, 0.0)

    def test_rail_to_rail_swing_passes_explicit_limits_at_the_boundary(self):
        times, traces = output_stage_traces()
        self.assertEqual(gd.soa_check(times, traces, [MP, MN], BOTH_LIMITS), [])

    def test_planted_gate_overshoot_is_a_violation_naming_device_and_terminal(self):
        times, traces = output_stage_traces(v_gp_points=GP_PLANTED_OVERSHOOT)
        violations = gd.soa_check(times, traces, [MP, MN], BOTH_LIMITS)
        self.assertEqual([(v.device, v.terminal) for v in violations], [("MP", "gs")])
        self.assertAlmostEqual(violations[0].v_peak, 5.7, places=12)
        self.assertIn("MP |V_gs| peaked at 5.7 V at t=1.5e-08 s, above its 5.5 V limit", str(violations[0]))

    def test_limits_are_terminal_specific_not_the_supply_rating(self):
        times, traces = output_stage_traces(v_out_points=OUT_PLANTED_DRAIN_KICK)
        violations = gd.soa_check(times, traces, [MP, MN], BOTH_LIMITS)
        self.assertEqual(
            [(v.device, v.terminal, v.v_peak, v.limit_v) for v in violations], [("MN", "gd", 10.0, 5.5)]
        )
        tighter = gd.soa_check(
            times, traces, [MP, MN], {"MP": G5V0D10V5, "MN": {"gs": 5.5, "gd": 5.5, "ds": 9.0}}
        )
        self.assertEqual(sorted((v.device, v.terminal) for v in tighter), [("MN", "ds"), ("MN", "gd")])

    def test_missing_terminal_limit_is_refused_never_inferred(self):
        times, traces = output_stage_traces()
        with self.assertRaisesRegex(gd.MissingLimitError, "MN gd: no explicit limit"):
            gd.soa_check(times, traces, [MP, MN], {"MP": G5V0D10V5, "MN": {"gs": 5.5, "ds": 11.0}})
        with self.assertRaisesRegex(gd.MissingLimitError, "MP gs: no explicit limit"):
            gd.soa_check(times, traces, [MP, MN], {"MP": 5.5, "MN": G5V0D10V5})
        with self.assertRaisesRegex(gd.MissingLimitError, "MN gs: no explicit limit"):
            gd.soa_check(times, traces, [MP, MN], {"MP": G5V0D10V5})
        with self.assertRaisesRegex(gd.MissingLimitError, "limit must be a finite positive number"):
            gd.soa_check(times, traces, [MP, MN], {"MP": {"gs": 0.0, "gd": 5.5, "ds": 11.0}, "MN": G5V0D10V5})
        self.assertIsInstance(gd.MissingLimitError("x"), (KeyError, ValueError))
        self.assertEqual(str(gd.MissingLimitError("plain message")), "plain message")

    def test_body_terminal_needs_its_own_limit(self):
        times, traces = output_stage_traces()
        tied_body = Device("MN", gate="v_gn", drain="v_out", source="gnd", body="gnd")
        with self.assertRaisesRegex(gd.MissingLimitError, "MN bs: no explicit limit"):
            gd.soa_check(times, traces, [tied_body], {"MN": G5V0D10V5})
        self.assertEqual(
            gd.soa_check(times, traces, [tied_body], {"MN": {**G5V0D10V5, "bs": (-5.5, 0.0)}}),
            [],
        )
        for invalid in (5.5, (-5.5,), (0.0, -5.5), (-5.5, True), (float("-inf"), 0.0)):
            with self.subTest(invalid=invalid), self.assertRaisesRegex(gd.MissingLimitError, "MN bs:"):
                gd.soa_check(times, traces, [tied_body], {"MN": {**G5V0D10V5, "bs": invalid}})

    def test_body_range_checks_both_signed_extrema(self):
        times = [0, NS, 2 * NS, 3 * NS]
        for name, lower, upper in (
            ("5 V NMOS", -5.5, 0.0),
            ("5 V PMOS", 0.0, 5.5),
            ("1.8 V NMOS", -1.95, 0.3),
            ("1.8 V PMOS", -0.1, 1.95),
        ):
            device = Device(name, gate="gnd", drain="gnd", source="gnd", body="body")
            limits = {name: {"gs": 1.0, "gd": 1.0, "ds": 1.0, "bs": (lower, upper)}}
            traces = {"gnd": [0.0] * 4, "body": [0.0, lower, upper, 0.0]}
            with self.subTest(device=name, case="inclusive endpoints"):
                self.assertEqual(gd.soa_check(times, traces, [device], limits), [])
            for index, bound, excursion, direction in (
                (1, lower, lower - 0.125, "below"),
                (2, upper, upper + 0.125, "above"),
            ):
                with self.subTest(device=name, direction=direction):
                    body = traces["body"].copy()
                    body[index] = excursion
                    (violation,) = gd.soa_check(times, {**traces, "body": body}, [device], limits)
                    self.assertEqual(
                        (violation.device, violation.terminal, violation.v_peak,
                         violation.limit_v, violation.t_peak),
                        (name, "bs", excursion, bound, times[index]),
                    )
                    self.assertIn(direction, str(violation))

    def test_body_stress_retains_peak_magnitude_for_diagnostics(self):
        times = [0, NS, 2 * NS]
        device = Device("MN", gate="gnd", drain="gnd", source="gnd", body="body")
        traces = {"gnd": [0.0] * 3, "body": [0.0, -5.5, 0.125]}
        body_stress = stresses_of(times, traces, [device])[("MN", "bs")]
        self.assertEqual((body_stress.v_peak, body_stress.t_peak), (5.5, NS))

    def test_malformed_device_lists_and_nodes_are_refused(self):
        times, traces = output_stage_traces()
        with self.assertRaisesRegex(gd.TraceError, "at least one device"):
            gd.soa_check(times, traces, [], {})
        with self.assertRaisesRegex(gd.TraceError, "names repeat: \\['MP'\\]"):
            gd.soa_check(times, traces, [MP, MP], {"MP": G5V0D10V5})
        with self.assertRaisesRegex(gd.TraceError, "no trace for node 'v_px'"):
            gd.soa_check(times, traces, [Device("MX", "v_gp", "v_out", "v_px")], {"MX": G5V0D10V5})
        with self.assertRaisesRegex(gd.TraceError, "has 40 samples; the time axis has 41"):
            ragged = {**traces, "gnd": traces["gnd"][:40]}
            gd.soa_check(times, ragged, [Device("MX", "v_gp", "v_out", "gnd")], {"MX": G5V0D10V5})


# ---------------------------------------------------------------------------
# Grid P45 coverage
# ---------------------------------------------------------------------------

class GridTests(unittest.TestCase):
    def test_grid_is_45_unique_points_over_corners_temperatures_and_supplies(self):
        grid = gd.p45_grid()
        self.assertEqual(len(grid), 45)
        self.assertEqual(grid, build_grid(resolve_corners(None), DEFAULT_TEMPERATURES_C, supply_points()))
        check_unique_artifact_ids(grid)
        self.assertEqual(len({p.corner_id for p in grid}), 45)
        self.assertEqual(sorted({p.corner.name for p in grid}), sorted(CORNERS))
        self.assertEqual(sorted({p.temp_c for p in grid}), list(DEFAULT_TEMPERATURES_C))
        self.assertEqual(sorted({p.vdd for p in grid}), supply_points())
        self.assertEqual(
            {(p.corner.name, p.temp_c, p.vdd) for p in grid},
            {(c, temp, vdd) for c in CORNERS for temp in DEFAULT_TEMPERATURES_C for vdd in supply_points()},
        )

    def test_cold_low_line_points_are_present_for_every_corner(self):
        grid = gd.p45_grid()
        cold_low = [p for p in grid if p.temp_c == -40.0 and p.vdd == 4.5]
        self.assertEqual(sorted(p.corner_id for p in cold_low), sorted(f"{c}_-40c_4.50v" for c in CORNERS))
        hot_high = [p for p in grid if p.temp_c == 125.0 and p.vdd == 5.5]
        self.assertEqual(len(hot_high), 5)
        self.assertEqual([p.corner_id for p in grid if p == n0()], ["tt_27c_5.00v"])

    def test_duplicate_grid_points_are_caught_by_the_core(self):
        with self.assertRaises(DuplicateArtifactError):
            check_unique_artifact_ids(gd.p45_grid() + gd.p45_grid()[:1])

    def test_supplies_move_together_and_an_unpaired_rail_is_refused(self):
        for point in gd.p45_grid():
            vddl, vddh = next(pair for pair in gd.SUPPLY_POINTS_V if pair[1] == point.vdd)
            self.assertEqual(gd.vddl_of(point), vddl)
            self.assertAlmostEqual(vddl / vddh, 0.36, places=12)
        stray = PvtPoint(corner=resolve_corners(["tt"])[0], temp_c=27.0, vdd=4.2)
        with self.assertRaisesRegex(gd.TraceError, "tt_27c_4.20v: VDDH 4.2 V has no paired VDDL"):
            gd.vddl_of(stray)


if __name__ == "__main__":
    unittest.main()
