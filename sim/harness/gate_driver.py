"""Gate-driver waveform measurements and the checks that read them.

BLOCK-SPECIFIC LAYER on the generic core (the ``EXTENSION POINT`` the other
modules' docstrings point at). Everything here knows what a low-side CMOS
gate driver's traces mean -- which rail an edge is measured against, which
device current is crowbar current, what a commanded-on UVLO ramp looks like
-- and nothing here restates what the core already owns: the PVT grid comes
from :mod:`corners`, which this module imports and never redefines.
Stdlib-only like the rest of the package, and import-cheap: it runs on the
PDK-free CI runner and must not import ngspice, ``klt`` or a located PDK.

:mod:`gate_driver` turns simulated or synthetic waveforms into the quantities
``spec/target-spec.md`` names -- ``t_pd``, ``t_r``, ``t_f``, the peak source
and sink currents, the effective ``R_ON`` of each pull, the UVLO thresholds
and hysteresis, the per-transition shoot-through charge ``Q_ST`` and the peak
terminal stress of every output device -- and holds the two checks that are
relations rather than plain bounds: the operating-supply gate
(:func:`operating_supply_gate`) and the per-terminal SOA check
(:func:`soa_check`). ``sim/tests/test_gate_driver.py`` proves every extractor
on synthetic traces with analytically known answers and proves every planted
fault is rejected. That suite establishes extractor correctness, never
physical signoff: a limit a fixture supplies is a fixture value, and the
block's own bounds live in ``spec/`` (each row's status is in
``spec/target-spec.md`` §4) -- none is defaulted here. Plain ``min`` / ``max`` bounds on a measured value are the generic
evaluator's job (``report.evaluate_checks`` over a ``PointResult``); the
``as_dict`` / ``summary`` shapes below feed it directly.

Waveform input contract
-----------------------

A *trace* is a sequence of real numbers, one value per sample: time in
seconds, voltages in volts, currents in amperes. Every function takes one
time axis and the traces sampled on it, and refuses -- with a
:class:`TraceError` naming the trace and the sample -- anything it cannot
read literally:

- fewer than two samples;
- traces of different length, or a sample that is not a finite real number
  (a ``nan`` from a failed convergence, an ``inf``, a boolean);
- a time axis that is not strictly increasing.

A trace that runs but does not *contain* what a measurement needs -- an
output edge that never starts or never completes, a driver that never
releases -- is a :class:`MissingCrossingError`; nothing is skipped,
extrapolated or replaced by a default. A crossing is located between two
samples and interpolated linearly, so a piecewise-linear trace is measured
exactly. :func:`timing` takes the supply levels of *that trace's* PVT point
(``vddl``, ``vddh``) and never a nominal constant: an edge is measured
against the rail it actually swung to.

Sign conventions
----------------

``i_out`` -- the current through the load, or through the source holding OUT
-- is **positive when the driver sources** current out of OUT into the load
and **negative when it sinks**. :func:`peak_currents` reports
``source_a = max(i_out)`` and ``sink_a = -min(i_out)``, both as amplitudes; a
bench whose current probe is wired the other way round reports a source peak
of zero or less and fails its bound, which is what stating the convention
once buys.

``i_pullup`` and ``i_pulldown`` -- the output devices' own currents -- are
each **positive when conducting the way the device is meant to**: the pull-up
from ``VDDH`` toward OUT, the pull-down from OUT toward ``GND``. Current
flowing the wrong way through a device is never crowbar current, and
:func:`shoot_through_charge` clamps it out.

Effective on-resistance
-----------------------

With OUT forced to a voltage and the input held on one side, a pull's
``R_ON`` is the voltage across the device divided by the current through it
in the direction that pull conducts: :func:`pullup_resistance` is
``(VDDH - V_OUT) / I_OUT`` for a sourcing driver, :func:`pulldown_resistance``
is ``V_OUT / (-I_OUT)`` for a sinking one. A current of the wrong sign, or a
forced point that leaves no voltage across the device, is a
:class:`TraceError`: the measurement is physically meaningless (input on the
wrong side, probe reversed), not a large resistance.
"""

from __future__ import annotations

import math
from bisect import bisect_left, bisect_right
from collections.abc import Mapping, Sequence
from dataclasses import dataclass

from . import corners

UVLO_OUT_ENABLE_V: float = 0.5
"""The level a UVLO ramp's crossings are read at, volts: OUT "first exceeds
0.5 V" on the rising rail and "drops back" below it on the falling one
(spec/target-spec.md section 5)."""

SUPPLY_POINTS_V: tuple[tuple[float, float], ...] = ((1.62, 4.50), (1.80, 5.00), (1.98, 5.50))
"""The grid's supply points as ``(VDDL, VDDH)`` pairs, low to high: the two
rails move together (grid P45), so a point's ``VDDH`` names its ``VDDL``."""


class TraceError(ValueError):
    """An input that breaks the documented contract: a malformed trace, a
    level or limit that is not a finite real number, or a measurement whose
    inputs are physically meaningless."""


class MissingCrossingError(TraceError):
    """A crossing a measurement needs is not in the trace: an output edge
    that never starts or never completes, or a driver that never releases."""


class MissingLimitError(KeyError, ValueError):
    """A device terminal with no explicitly supplied limit.

    Subclasses ``KeyError`` and ``ValueError`` like
    ``corners.CornerSelectionError``; ``str()`` is the plain message.
    """

    def __str__(self) -> str:
        return str(self.args[0]) if self.args else ""


def _real(value: object, name: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise TraceError(f"{name} must be a finite real number, got {value!r}")
    return float(value)


def _positive(value: object, name: str) -> float:
    value = _real(value, name)
    if not value > 0.0:
        raise TraceError(f"{name} must be greater than zero, got {value!r}")
    return value


def _numbers(values: object, name: str) -> list[float]:
    try:
        iterator = iter(values)
    except TypeError:
        raise TraceError(
            f"trace {name!r} is not a sequence of numbers, got {type(values).__name__}"
        ) from None
    out: list[float] = []
    for index, value in enumerate(iterator):
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
            raise TraceError(f"trace {name!r}, sample {index}: {value!r} is not a finite real number")
        out.append(float(value))
    return out


def _validated(
    t: Sequence[float], traces: Mapping[str, Sequence[float]], *, operating_point: bool = False
) -> tuple[list[float], dict[str, list[float]]]:
    """Every trace as plain floats, checked against the input contract."""
    times = _numbers(t, "time")
    if not times or (len(times) < 2 and not operating_point):
        raise TraceError(f"time trace has {len(times)} sample(s); a crossing needs at least two")
    for index in range(1, len(times)):
        if not times[index] > times[index - 1]:
            raise TraceError(
                f"time trace is not strictly increasing at sample {index}: "
                f"{times[index - 1]!r} s followed by {times[index]!r} s"
            )
    out: dict[str, list[float]] = {}
    for name, values in traces.items():
        numbers = _numbers(values, name)
        if len(numbers) != len(times):
            raise TraceError(
                f"trace {name!r} has {len(numbers)} samples; the time axis has {len(times)}"
            )
        out[name] = numbers
    return times, out


def _crossing_times(times: list[float], y: list[float], level: float, rising: bool) -> list[float]:
    """Times at which ``y`` crosses ``level`` in the given direction, in order.

    The first arrival counts: a rising crossing needs ``y[i-1] < level <= y[i]``
    (falling: ``y[i-1] > level >= y[i]``), and the time is the linear
    interpolation inside that sample interval.
    """
    found: list[float] = []
    for index in range(1, len(times)):
        before, after = y[index - 1], y[index]
        if (before < level <= after) if rising else (before > level >= after):
            found.append(
                times[index - 1]
                + (level - before) / (after - before) * (times[index] - times[index - 1])
            )
    return found


def _value_at(times: list[float], y: list[float], x: float) -> float:
    for index in range(1, len(times)):
        if times[index - 1] <= x <= times[index]:
            width = times[index] - times[index - 1]
            if width == 0.0:
                return y[index - 1]
            return y[index - 1] + (y[index] - y[index - 1]) * (x - times[index - 1]) / width
    raise TraceError(f"time {x!r} s lies outside the trace")


def crop(
    t: Sequence[float],
    traces: Mapping[str, Sequence[float]],
    t_start: float,
    t_stop: float,
) -> tuple[list[float], dict[str, list[float]]]:
    """The part of each trace between ``t_start`` and ``t_stop``, inclusive.

    A bound that falls between samples is added as an interpolated sample, so
    a window's endpoints are exact on a piecewise-linear trace. This is how a
    per-edge quantity (:func:`shoot_through_charge`) is taken from an edge
    train, and how an interval is cut out for :func:`hold_low_check`.
    """
    times, values = _validated(t, traces)
    t_start = _real(t_start, "t_start")
    t_stop = _real(t_stop, "t_stop")
    if not t_start < t_stop:
        raise TraceError(f"crop window is empty: t_start {t_start!r} is not below t_stop {t_stop!r}")
    if t_start < times[0] or t_stop > times[-1]:
        raise TraceError(
            f"crop window [{t_start!r}, {t_stop!r}] s lies outside the trace "
            f"[{times[0]!r}, {times[-1]!r}] s"
        )
    first, last = bisect_left(times, t_start), bisect_right(times, t_stop)
    out_t = times[first:last]
    out = {name: vals[first:last] for name, vals in values.items()}
    if not out_t or out_t[0] != t_start:
        out_t.insert(0, t_start)
        for name, vals in values.items():
            out[name].insert(0, _value_at(times, vals, t_start))
    if not out_t or out_t[-1] != t_stop:
        out_t.append(t_stop)
        for name, vals in values.items():
            out[name].append(_value_at(times, vals, t_stop))
    return out_t, out


@dataclass(frozen=True)
class Edge:
    """One paired input/output transition.

    ``t_in`` is IN crossing 50 % of VDDL; ``t_out`` is OUT crossing 50 % of
    VDDH; ``t_start`` / ``t_stop`` are OUT leaving its 10 % level and reaching
    its 90 % level (swapped for a falling edge). All in seconds.
    """

    direction: str
    t_in: float
    t_out: float
    t_start: float
    t_stop: float

    @property
    def t_pd(self) -> float:
        """Propagation delay, ``t_out - t_in``: ``t_pdLH`` for ``lh``, ``t_pdHL`` for ``hl``."""
        return self.t_out - self.t_in

    @property
    def t_edge(self) -> float:
        """The 10 %-90 % transition time: ``t_r`` for ``lh``, ``t_f`` for ``hl``."""
        return self.t_stop - self.t_start


@dataclass(frozen=True)
class Timing:
    """Every transition of one trace pair, rising (``lh``) then falling (``hl``)."""

    lh: tuple[Edge, ...]
    hl: tuple[Edge, ...]

    def summary(self) -> dict[str, float]:
        """The worst case per quantity, in the shape of a ``PointResult.measurements`` dict."""
        out: dict[str, float] = {}
        for tag, edges in (("lh", self.lh), ("hl", self.hl)):
            if edges:
                out[f"t_pd_{tag}_s"] = max(edge.t_pd for edge in edges)
        if self.lh:
            out["t_r_s"] = max(edge.t_edge for edge in self.lh)
        if self.hl:
            out["t_f_s"] = max(edge.t_edge for edge in self.hl)
        if self.lh or self.hl:
            out["t_pd_s"] = max(edge.t_pd for edge in self.lh + self.hl)
        return out


_EDGES = (("lh", True, 0.1, 0.9), ("hl", False, 0.9, 0.1))


def timing(
    t: Sequence[float], v_in: Sequence[float], v_out: Sequence[float], *, vddl: float, vddh: float
) -> Timing:
    """Propagation delays and transition times of every IN -> OUT transition.

    ``vddl`` and ``vddh`` are the supply levels *this trace* ran at. IN is
    read at 50 % of VDDL, OUT at 10 %, 50 % and 90 % of VDDH. Each IN
    crossing is paired with the OUT crossing of the same direction in order;
    a direction whose IN and OUT crossing counts disagree -- an output edge
    missing, incomplete (never reaching 90 %), or starting from the wrong
    level -- is a :class:`MissingCrossingError`, as is an IN that never moves.
    """
    times, traces = _validated(t, {"v_in": v_in, "v_out": v_out})
    vddl = _positive(vddl, "vddl")
    vddh = _positive(vddh, "vddh")
    v_in, v_out = traces["v_in"], traces["v_out"]
    in_level = 0.5 * vddl
    inputs = {
        direction: _crossing_times(times, v_in, in_level, rising) for direction, rising, _, _ in _EDGES
    }
    if not any(inputs.values()):
        raise MissingCrossingError(
            f"IN never crosses 50 % of VDDL ({in_level:.4g} V): no transition to time"
        )
    edges: dict[str, tuple[Edge, ...]] = {}
    for direction, rising, start_frac, stop_frac in _EDGES:
        ins = inputs[direction]
        starts = _crossing_times(times, v_out, start_frac * vddh, rising)
        mids = _crossing_times(times, v_out, 0.5 * vddh, rising)
        stops = _crossing_times(times, v_out, stop_frac * vddh, rising)
        if not len(ins) == len(starts) == len(mids) == len(stops):
            raise MissingCrossingError(
                f"{direction} edges do not pair: IN crosses {in_level:.4g} V {len(ins)} time(s) "
                f"while OUT crosses {start_frac:.0%} / 50% / {stop_frac:.0%} of VDDH "
                f"{len(starts)} / {len(mids)} / {len(stops)} time(s); an output edge is "
                "missing, incomplete, or starts from the wrong level"
            )
        edges[direction] = tuple(
            Edge(direction, ins[k], mids[k], starts[k], stops[k]) for k in range(len(ins))
        )
        for edge in edges[direction]:
            if not edge.t_start < edge.t_out < edge.t_stop:
                raise TraceError(
                    f"{direction} edge from IN at {edge.t_in!r} s: OUT levels out of order "
                    f"({edge.t_start!r}, {edge.t_out!r}, {edge.t_stop!r} s); the edge is not monotonic"
                )
    return Timing(lh=edges["lh"], hl=edges["hl"])


@dataclass(frozen=True)
class PeakCurrent:
    """Peak source and sink current of one trace, as amplitudes in amperes."""

    source_a: float
    sink_a: float
    t_source: float
    t_sink: float

    def as_dict(self) -> dict[str, float]:
        return {"i_peak_source_a": self.source_a, "i_peak_sink_a": self.sink_a}


def peak_currents(t: Sequence[float], i_out: Sequence[float]) -> PeakCurrent:
    """Peak source (``max i_out``) and sink (``-min i_out``) current over the whole trace."""
    times, traces = _validated(t, {"i_out": i_out})
    current = traces["i_out"]
    high = max(range(len(current)), key=current.__getitem__)
    low = min(range(len(current)), key=current.__getitem__)
    return PeakCurrent(current[high], -current[low], times[high], times[low])


def pullup_resistance(vddh: float, v_out: float, i_out: float) -> float:
    """Effective pull-up on-resistance ``(VDDH - V_OUT) / I_OUT``, ohms.

    The bench forces OUT (``VDDH / 2`` in spec DRV.4) and holds IN high; the
    driver sources, so ``i_out`` must be positive.
    """
    vddh = _positive(vddh, "vddh")
    v_out = _real(v_out, "v_out")
    i_out = _real(i_out, "i_out")
    if not i_out > 0.0:
        raise TraceError(
            f"pull-up resistance needs a sourcing current (i_out > 0), got {i_out!r} A: "
            "IN is not high, or the current probe is reversed"
        )
    if not vddh > v_out:
        raise TraceError(
            f"pull-up resistance needs VDDH above the forced V_OUT, got {vddh!r} V and {v_out!r} V"
        )
    return (vddh - v_out) / i_out


def pulldown_resistance(v_out: float, i_out: float) -> float:
    """Effective pull-down on-resistance ``V_OUT / (-I_OUT)``, ohms.

    The bench forces OUT (``VDDH / 2`` in spec DRV.5) and holds IN low; the
    driver sinks, so ``i_out`` must be negative.
    """
    v_out = _real(v_out, "v_out")
    i_out = _real(i_out, "i_out")
    if not i_out < 0.0:
        raise TraceError(
            f"pull-down resistance needs a sinking current (i_out < 0), got {i_out!r} A: "
            "IN is not low, or the current probe is reversed"
        )
    if not v_out > 0.0:
        raise TraceError(
            f"pull-down resistance needs a forced V_OUT above GND, got {v_out!r} V"
        )
    return v_out / -i_out


def shoot_through_charge(
    t: Sequence[float], i_pullup: Sequence[float], i_pulldown: Sequence[float]
) -> float:
    """Crowbar charge of one transition: the integral of simultaneous conduction.

    ``Q_ST = integral of max(0, min(i_pullup, i_pulldown)) dt``, trapezoidal
    on the samples: the charge that flows ``VDDH`` -> pull-up -> OUT ->
    pull-down -> ``GND`` without reaching the load. The load current alone
    cannot show it -- with both devices on equally the net output current is
    zero while this charge is not. Pass one edge's window (:func:`crop`) for
    the per-edge value the bound is written against.
    """
    times, traces = _validated(t, {"i_pullup": i_pullup, "i_pulldown": i_pulldown})
    up, down = traces["i_pullup"], traces["i_pulldown"]
    previous = max(0.0, min(up[0], down[0]))
    charge = 0.0
    for index in range(1, len(times)):
        current = max(0.0, min(up[index], down[index]))
        charge += 0.5 * (previous + current) * (times[index] - times[index - 1])
        previous = current
    return charge


@dataclass(frozen=True)
class UvloThresholds:
    """Where a commanded-on supply ramp enables and disables the output.

    ``v_rising`` / ``v_falling`` are the ``VDDH`` levels at which OUT first
    exceeds, and drops back below, :data:`UVLO_OUT_ENABLE_V`; ``t_rising`` /
    ``t_falling`` the times of those crossings.
    """

    v_rising: float
    v_falling: float
    t_rising: float
    t_falling: float

    @property
    def hysteresis_v(self) -> float:
        """Rising threshold minus falling threshold, ``V_HYS``."""
        return self.v_rising - self.v_falling

    def as_dict(self) -> dict[str, float]:
        return {
            "v_uvlo_rising_v": self.v_rising,
            "v_uvlo_falling_v": self.v_falling,
            "v_hysteresis_v": self.hysteresis_v,
            "t_uvlo_rising_s": self.t_rising,
            "t_uvlo_falling_s": self.t_falling,
        }


def uvlo_thresholds(
    t: Sequence[float],
    v_ddh: Sequence[float],
    v_out: Sequence[float],
    *,
    v_out_enable: float = UVLO_OUT_ENABLE_V,
) -> UvloThresholds:
    """UVLO thresholds from one rise-then-fall ``VDDH`` ramp with IN held high.

    The ramp is split at its first peak. ``v_rising`` is the ``VDDH`` at
    which OUT first crosses ``v_out_enable`` upward on the rising half;
    ``v_falling`` the ``VDDH`` at which it crosses back down on the falling
    half. A ramp that never releases, or never drops the output back, is a
    :class:`MissingCrossingError` -- a locked-out driver is a failure to
    report, not a threshold to record.
    """
    times, traces = _validated(t, {"v_ddh": v_ddh, "v_out": v_out})
    v_out_enable = _positive(v_out_enable, "v_out_enable")
    rail, out = traces["v_ddh"], traces["v_out"]
    peak = max(range(len(rail)), key=rail.__getitem__)
    up = _crossing_times(times[: peak + 1], out[: peak + 1], v_out_enable, rising=True)
    if not up:
        raise MissingCrossingError(
            f"OUT never exceeded {v_out_enable:.4g} V while VDDH ramped up to {rail[peak]:.4g} V: "
            "the driver never released"
        )
    down = _crossing_times(times[peak:], out[peak:], v_out_enable, rising=False)
    if not down:
        raise MissingCrossingError(
            f"OUT never fell back below {v_out_enable:.4g} V as VDDH ramped down to {rail[-1]:.4g} V"
        )
    t_rising, t_falling = up[0], down[0]
    return UvloThresholds(
        v_rising=_value_at(times, rail, t_rising),
        v_falling=_value_at(times, rail, t_falling),
        t_rising=t_rising,
        t_falling=t_falling,
    )


def operating_supply_gate(
    v_uvlo_rising: float, *, v_ddh_min: float | None = None
) -> list[str]:
    """Failures (empty list == pass) of the rising threshold against the low line.

    ``V_UVLO`` rising must sit *strictly below* the minimum operating
    ``VDDH``: at or above it the block stays locked out at a legal supply --
    the cold-corner trap this block exists to avoid. ``v_ddh_min`` defaults to
    the lowest point of the harness's own supply grid
    (:func:`corners.supply_points`), so the gate follows the grid rather than
    a retyped number.
    """
    v_uvlo_rising = _real(v_uvlo_rising, "v_uvlo_rising")
    if v_ddh_min is None:
        v_ddh_min = corners.supply_points()[0]
    v_ddh_min = _positive(v_ddh_min, "v_ddh_min")
    if v_uvlo_rising < v_ddh_min:
        return []
    message = (
        f"UVLO rising threshold {v_uvlo_rising:.4g} V is not below the minimum operating "
        f"VDDH {v_ddh_min:.4g} V: the driver stays locked out at a legal supply"
    )
    return [message]


def hold_low_check(
    t: Sequence[float], v_out: Sequence[float], *, v_max: float
) -> list[str]:
    """Failures (empty list == pass) of OUT staying low over the *whole* trace.

    The peak is taken over every sample -- ramp transients and one-sample
    glitches included, never a settled value -- and must be below ``v_max``
    (0.2 V in spec FS.1 / UVL.5, supplied by the caller). Crop to the interval
    being checked (:func:`crop`). For UVL.5 / NC-2, include the interpolated
    endpoints of the guaranteed clamp windows defined in spec §5.
    """
    times, traces = _validated(t, {"v_out": v_out})
    v_max = _positive(v_max, "v_max")
    out = traces["v_out"]
    index = max(range(len(out)), key=out.__getitem__)
    peak = out[index]
    if peak < v_max:
        return []
    message = (
        f"OUT peaked at {peak:.4g} V at t={times[index]:.4g} s, "
        f"not below the {v_max:.4g} V hold-low bound"
    )
    return [message]


@dataclass(frozen=True)
class Device:
    """One transistor's terminals, each a node name into the trace mapping.

    When ``body`` is given, the check uses the signed difference ``V_B - V_S``.
    """

    name: str
    gate: str
    drain: str
    source: str
    body: str | None = None

    def terminal_pairs(self) -> tuple[tuple[str, str, str], ...]:
        """``(label, node_a, node_b)`` for every terminal difference checked."""
        pairs = (
            ("gs", self.gate, self.source),
            ("gd", self.gate, self.drain),
            ("ds", self.drain, self.source),
        )
        if self.body is not None:
            return pairs + (("bs", self.body, self.source),)
        return pairs


@dataclass(frozen=True)
class TerminalStress:
    """Peak absolute terminal difference and, for ``V_BS``, signed extrema.

    ``signed_extrema`` stores the minimum and maximum as ``(voltage, time)``
    pairs for grading the body junction.
    """

    device: str
    terminal: str
    v_peak: float
    t_peak: float
    signed_extrema: tuple[tuple[float, float], tuple[float, float]] | None = None


@dataclass(frozen=True)
class SoaViolation:
    """One terminal whose stress goes outside an explicitly supplied bound."""

    device: str
    terminal: str
    v_peak: float
    limit_v: float
    t_peak: float
    below_limit: bool = False

    def __str__(self) -> str:
        measurement = "V_BS reached" if self.terminal == "bs" else f"|V_{self.terminal}| peaked at"
        direction = "below" if self.below_limit else "above"
        return (
            f"{self.device} {measurement} {self.v_peak:.4g} V at "
            f"t={self.t_peak:.4g} s, {direction} its {self.limit_v:.4g} V limit"
        )


def terminal_stresses(
    t: Sequence[float],
    traces: Mapping[str, Sequence[float]],
    devices: Sequence[Device],
    *, operating_point: bool = False,
) -> list[TerminalStress]:
    """Peak ``|V_GS|``, ``|V_GD|``, ``|V_DS|`` and both signed ``V_BS`` extrema.

    Set operating_point for a single solved DC bias sample.
    """
    if not devices:
        raise TraceError("SOA check needs at least one device; an empty list checks nothing")
    names = [device.name for device in devices]
    if len(set(names)) != len(names):
        raise TraceError(
            f"device names repeat: {sorted(name for name in set(names) if names.count(name) > 1)}"
        )
    needed = {node for device in devices for _, a, b in device.terminal_pairs() for node in (a, b)}
    try:
        times, values = _validated(t, {node: traces[node] for node in sorted(needed)}, operating_point=operating_point)
    except KeyError as exc:
        raise TraceError(
            f"no trace for node {exc.args[0]!r}: every terminal of every device needs one"
        ) from None
    stresses: list[TerminalStress] = []
    for device in devices:
        for label, node_a, node_b in device.terminal_pairs():
            a, b = values[node_a], values[node_b]
            if label == "bs":
                v_bs = [body - source for body, source in zip(a, b)]
                low = min(range(len(times)), key=v_bs.__getitem__)
                high = max(range(len(times)), key=v_bs.__getitem__)
                peak = max((low, high), key=lambda i: (abs(v_bs[i]), -i))
                stresses.append(
                    TerminalStress(
                        device.name, label, abs(v_bs[peak]), times[peak],
                        signed_extrema=((v_bs[low], times[low]), (v_bs[high], times[high])),
                    )
                )
                continue
            index = max(range(len(times)), key=lambda i: abs(a[i] - b[i]))
            stresses.append(
                TerminalStress(device.name, label, abs(a[index] - b[index]), times[index])
            )
    return stresses


def soa_check(
    t: Sequence[float],
    traces: Mapping[str, Sequence[float]],
    devices: Sequence[Device],
    limits: Mapping[str, Mapping[str, float | tuple[float, float]]],
    *, operating_point: bool = False,
) -> list[SoaViolation]:
    """Failures (empty list == pass) of every device terminal against its bounds.

    Supply ``limits[device][terminal]`` in volts. For ``gs``, ``gd`` and ``ds``
    supply a positive ceiling on the peak magnitude. For ``bs`` supply an
    inclusive signed ``(min_v, max_v)`` tuple for that device. Missing or
    invalid bounds raise :class:`MissingLimitError`. Each terminal reports
    at most one failure, using the lower bound if both bounds are crossed.
    """
    stresses = terminal_stresses(t, traces, devices, operating_point=operating_point)
    violations: list[SoaViolation] = []
    for stress in stresses:
        try:
            limit = limits[stress.device][stress.terminal]
        except (KeyError, TypeError):
            raise MissingLimitError(
                f"{stress.device} {stress.terminal}: no explicit limit; supply one per device "
                "and terminal (limits[device][terminal]) -- a device's supply rating is not "
                "a terminal limit"
            ) from None
        v_peak, t_peak = stress.v_peak, stress.t_peak
        if stress.signed_extrema is not None:
            try:
                if not isinstance(limit, tuple) or len(limit) != 2:
                    raise TraceError("expected a signed (min_v, max_v) tuple")
                lower = _real(limit[0], "min_v")
                upper = _real(limit[1], "max_v")
                if lower > upper:
                    raise TraceError("min_v must be <= max_v")
            except TraceError as exc:
                raise MissingLimitError(f"{stress.device} bs: {exc}") from None
            (v_min, t_min), (v_peak, t_peak) = stress.signed_extrema
            if v_min < lower:
                violations.append(
                    SoaViolation(stress.device, stress.terminal, v_min, lower, t_min, below_limit=True)
                )
                continue
            limit = upper
        elif (
            isinstance(limit, bool)
            or not isinstance(limit, (int, float))
            or not math.isfinite(limit)
            or limit <= 0
        ):
            raise MissingLimitError(
                f"{stress.device} {stress.terminal}: limit must be a finite positive number, "
                f"got {limit!r}"
            )
        if v_peak > limit:
            violations.append(
                SoaViolation(stress.device, stress.terminal, v_peak, float(limit), t_peak)
            )
    return violations


def p45_grid() -> list[corners.PvtPoint]:
    """The 45-point verification grid, built by the generic core's own arithmetic.

    Five MOS corners by the default temperatures by the default +/-10 % supply
    points around 5 V, each read from :mod:`corners` when called. ``VDDL`` is
    not a grid axis here -- it rides along with ``VDDH`` (:func:`vddl_of`).
    """
    return corners.build_grid(
        corners.resolve_corners(None), corners.DEFAULT_TEMPERATURES_C, corners.supply_points()
    )


def vddl_of(point: corners.PvtPoint) -> float:
    """The ``VDDL`` level paired with a grid point's ``VDDH``, in volts.

    The two rails move together (:data:`SUPPLY_POINTS_V`); a ``VDDH`` with no
    paired ``VDDL`` is a :class:`TraceError` rather than a guessed level.
    """
    for vddl, vddh in SUPPLY_POINTS_V:
        if point.vdd == vddh:
            return vddl
    raise TraceError(
        f"grid point {point.corner_id}: VDDH {point.vdd!r} V has no paired VDDL in SUPPLY_POINTS_V"
    )
