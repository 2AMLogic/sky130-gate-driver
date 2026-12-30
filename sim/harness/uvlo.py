"""UVLO-supervisor component bench driver: VDDH ramps in, thresholds, hold-low, low-line, quiescent current and SOA out.

BLOCK-SPECIFIC LAYER on the generic core, like :mod:`output_stage`, whose
trace reader and device table it reuses and whose extractors
(:mod:`gate_driver`) it calls and never restates. Two DUTs are inlined into
every deck through the core's ``extra_subckts`` extension point: the UVLO
supervisor (``design/uvlo.spice``, the ``klt netlist`` export of
``design/uvlo.sch``) and, as its load, the output stage of issue #6
(``design/output_stage.spice``) with ``IN`` tied to ``VDDH``. That is the
driver of spec section 5: ``V_UVLO,R`` is the ``VDDH`` at which the driver's
``OUT`` first exceeds 0.5 V, so the release level is read where the spec
defines it, at the gate-drive output, with the real enable load on ``EN``.

Two ways to execute a bench, one evaluator:

- :func:`run` -- one PVT point on this host through the core's
  :func:`runner.run_point` (a debug probe or the N0 record).
- :func:`grid` -- a multi-point grid on the Spot batch fleet through
  ``klt sim`` (a ``decks`` request: one self-contained deck per point,
  composed by the core's :func:`runner.compose_deck` and made portable by
  :func:`portable_deck`). A worker host never runs a hand-launched grid.

Both export one ``wrdata`` trace file per point and derive every
measurement from it in :func:`evaluate`, so a local point and a fleet point
are read by the same code and compared against the same manifest limits.

Nothing here is a spec bound: every limit comes from the manifest, which
restates ``spec/target-spec.md``. Stdlib only.
"""

from __future__ import annotations

import datetime as _dt
import hashlib
import json
import math
import shutil
import subprocess
import sys
from dataclasses import replace
from pathlib import Path

from . import cli
from . import gate_driver as gd
from . import output_stage as os_mod
from . import report as report_mod
from . import runner
from . import toolchain as toolchain_mod
from .corners import build_grid, parse_corner_list, resolve_corners, supply_points
from .pdk import Pdk, find_pdk
from .runner import NgspiceMissing, ngspice_version, run_point
from .testbench import freeze, load

SIM_DIR = Path(__file__).resolve().parent.parent
REPO_ROOT = SIM_DIR.parent
DUT_PATH = REPO_ROOT / "design" / "uvlo.spice"
LOAD_PATH = os_mod.DUT_PATH

GND = "0"
#: spec section 3.4, SOA.1 (``*_g5v0d10v5``): every MOSFET of both blocks is a 5 V one.
RAIL_MARGIN_V = os_mod.RAIL_MARGIN_V
#: spec UVL.5 / UVL.8 / NC-2 hold-low bound on OUT, volts.
HOLD_LOW_V = 0.2
#: Spec §5: rail interval between the guaranteed clamp and each 0.5 V trip.
HOLD_LOW_GUARD_V = 0.001
#: SOA.3 is checked while VDDH is at or above this level: the reference
#: regulates from about 1.75 V, and below 2 V the ramp is collapsing the rail
#: under capacitors that cannot discharge as fast (the tail is reported, not
#: checked: :data:`soa_rail_tail_excursion_v`).
SOA3_WINDOW_V = 2.0
#: spec UVL.4: the minimum operating VDDH, and the fraction of it OUT must reach.
LOW_LINE_V = 4.50
OUT_HIGH_FRACTION = 0.9
#: ``sky130_fd_pr__pnp_05v5_W0p68L0p68`` emitter, 0.68 x 0.68 um (spec section 3.2: valid to 10 uA/um2).
PNP_EMITTER_UM2 = 0.68 * 0.68
UVLO, LOAD = "xu", "xd"

#: One UVLO transistor as ``(reference, gate, drain, source, body)`` in DUT node
#: names, in the order of ``design/uvlo.spice``; ports are top-level nodes.
TRANSISTORS: tuple[tuple[str, str, str, str, str], ...] = (
    ("P1", "NB", "A", "VDDH", "VDDH"),
    ("P2", "NB", "B", "VDDH", "VDDH"),
    ("P3", "NB", "VR", "VDDH", "VDDH"),
    ("PA", "B", "N1", "TS", "VDDH"),
    ("PB", "A", "NA", "TS", "VDDH"),
    ("PT", "NB", "TS", "VDDH", "VDDH"),
    ("PL", "NB", "NB", "VDDH", "VDDH"),
    ("NA", "NA", "NA", "GND", "GND"),
    ("NB", "NA", "N1", "GND", "GND"),
    ("N2", "N1", "NB", "GND", "GND"),
    ("SU", "DD", "N1", "VDDH", "VDDH"),
    ("PSD", "NB", "DD", "VDDH", "VDDH"),
    ("SD", "TAP", "DD", "GND", "GND"),
    ("PSA", "NA", "GND", "A", "VDDH"),
    ("PSB", "NA", "GND", "E2", "VDDH"),
    ("PSC", "NA", "GND", "E3", "VDDH"),
    ("PQ", "DD", "Q", "VDDH", "VDDH"),
    ("NQ", "NA", "Q", "GND", "GND"),
    ("SW", "EN", "TM", "TAP", "GND"),
    ("NC1", "TAP", "XL", "CT", "GND"),
    ("NC2", "VR", "X", "CT", "GND"),
    ("NST", "NA", "CT", "GND", "GND"),
    ("PL2", "XL", "XL", "VDDH", "VDDH"),
    ("PR", "XL", "X", "VDDH", "VDDH"),
    ("NRST", "Q", "X", "GND", "GND"),
    ("E1P", "X", "NEN", "VDDH", "VDDH"),
    ("E1N", "X", "NEN", "GND", "GND"),
    ("E2P", "NEN", "EN", "VDDH", "VDDH"),
    ("E2N", "NEN", "EN", "GND", "GND"),
)

#: Nodes of the UVLO DUT other than its ports.
INTERNAL_NODES = (
    "A", "B", "E2", "E3", "VR", "N1", "NA", "NB", "TS", "DD", "Q", "TM", "TAP", "CT", "XL", "X", "NEN",
)

#: The three pnp emitters: ``(name, emitter node, unit devices in parallel,
#: trace of the emitter current)``. The current is the drain current of the
#: PMOS feeding the emitter (the manifest's ``i_p1`` .. ``i_p3`` vectors):
#: nothing else draws DC current from those nodes.
PNP: tuple[tuple[str, str, int, str], ...] = (("Q1", "A", 2, "i_p1"), ("Q2", "E2", 48, "i_p2"), ("Q3", "E3", 2, "i_p3"))

#: Per experiment: the load's IN / EN / OUT node names. Both benches run one
#: UVLO instance (``XU``) driving one output-stage instance (``XD``) whose
#: IN is the VDDH rail, the level shifter's high state.
INSTANCES: dict[str, dict[str, dict[str, str]]] = {
    "uvlo": {LOAD: {"IN": "vddh", "EN": "en", "OUT": "out"}},
    "uvlo_deadstart": {LOAD: {"IN": "vddh", "EN": "en", "OUT": "out"}},
}

# --- offset-gain table (spec section 5) -------------------------------------------
#: Nominal operating point at N0 (tt, 27 C), from the uvlo records: the
#: reference voltage, the core current, and the rising threshold the divider
#: is cut for.
VREF_NOMINAL_V = 1.2433
I_REF_NOMINAL_A = 3.15e-6
TRIP_RISING_NOMINAL_V = 3.95
VT_NOMINAL_V = 0.02585
#: Resistor values of design/uvlo.spice as simulated: R1 = two L = 116 um in
#: parallel, R2 = two L = 662 um in parallel, the divider RT1 + RT2 over RB.
R1_OHMS = 55.42e3 / 2
R2_OHMS = 312.35e3 / 2
RT1_OHMS, RT2_OHMS, RB_OHMS = 1141.4e3, 89.4e3, 569.5e3
#: Overdrive voltages at N0, read from the N0 record's traces: the PMOS
#: sources sit |Vgs| = 1.35 V over |Vth| = 1.02 V, the NMOS mirror at
#: NA - Vth = 0.12 V, the amplifier pair in moderate inversion (n = 1.3).
VOV_P_V, VOV_N_V, PAIR_N = 0.33, 0.12, 1.3
#: Mismatch coefficients of the installed models (spec section 3.3, [L1]):
#: threshold in V um, resistor fraction, pnp Is fraction per unit device.
A_VTH_N_V_UM, A_VTH_P_V_UM, A_RES_FRACTION, A_PNP_IS_FRACTION = 8.2e-3, 12.0e-3, 0.0317, 1.662e-2
RES_W_UM = 0.69
_PNP_UNITS = {name: units for name, _, units, _ in PNP}


def _sigma_res(length_um: float, parallel: int = 1) -> float:
    """1-sigma fractional spread of a resistor of ``parallel`` strips of ``length_um``."""
    return A_RES_FRACTION / (RES_W_UM * length_um * parallel) ** 0.5


def _gain_ptat() -> float:
    """Volts at the trip per volt across R1: the PTAT sum R2 / R1, then the divider."""
    return R2_OHMS / R1_OHMS * TRIP_RISING_NOMINAL_V / VREF_NOMINAL_V


def offset_sources() -> list[tuple[str, float, float]]:
    """Every offset source and its gain to ``V_UVLO,R``: ``(name, 1-sigma at
    the source, volts at the trip per volt at the source)``.

    Sources with a fractional spread (resistors, pnp ``Is``) carry a gain in
    volts per unit fraction. Mismatch coefficients come from the models,
    device sizes from ``design/uvlo.spice``; nothing here is fitted.
    """
    m_ptat = _gain_ptat()
    to_trip = TRIP_RISING_NOMINAL_V / VREF_NOMINAL_V
    gm_ratio_n = 2.0 / VOV_N_V
    sigma_rt = (
        (RT1_OHMS * _sigma_res(2422)) ** 2 + (RT2_OHMS * _sigma_res(189)) ** 2
    ) ** 0.5 / (RT1_OHMS + RT2_OHMS)
    sigma_ratio_divider = (sigma_rt**2 + _sigma_res(1208) ** 2) ** 0.5
    sigma_is_dvbe = A_PNP_IS_FRACTION * (1 / _PNP_UNITS["Q1"] + 1 / _PNP_UNITS["Q2"]) ** 0.5
    sigma_is_vbe = A_PNP_IS_FRACTION / _PNP_UNITS["Q3"] ** 0.5
    return [
        ("amplifier pair PA/PB threshold", A_VTH_P_V_UM / (50 * 8) ** 0.5, m_ptat),
        ("PMOS source pair P1/P2 threshold", A_VTH_P_V_UM / (20 * 8) ** 0.5, m_ptat * VT_NOMINAL_V * 2.0 / VOV_P_V),
        ("NMOS mirror NA/NB threshold", A_VTH_N_V_UM / (20 * 8) ** 0.5, m_ptat * PAIR_N * VT_NOMINAL_V * gm_ratio_n),
        ("R1/R2 ratio (two parallel strips each)", (_sigma_res(116) ** 2 / 2 + _sigma_res(662) ** 2 / 2) ** 0.5,
         I_REF_NOMINAL_A * R2_OHMS * to_trip),
        ("delta-Vbe pair Is (Q1 vs Q2)", sigma_is_dvbe, m_ptat * VT_NOMINAL_V),
        ("Q3 Vbe Is", sigma_is_vbe, VT_NOMINAL_V * to_trip),
        ("comparator pair NC1/NC2 threshold", A_VTH_N_V_UM / (25 * 8) ** 0.5, to_trip),
        ("divider ratio (RT1 + RT2) / RB", sigma_ratio_divider, TRIP_RISING_NOMINAL_V - VREF_NOMINAL_V),
        ("comparator systematic offset spread (keeper, drain voltages)", 1.6e-3, to_trip),
    ]


def offset_rss_v() -> float:
    """Root-sum-square of every offset source at ``V_UVLO,R``: the per-point
    1-sigma the spec's 3-sigma budget of 0.20 V (UVL.3) divides by three."""
    return math.fsum((sigma * gain) ** 2 for _, sigma, gain in offset_sources()) ** 0.5


MEASURES: tuple[str, ...] = (
    "v_uvlo_rising_v", "v_uvlo_falling_v", "v_hysteresis_v", "t_uvlo_rising_s", "t_uvlo_falling_s",
    "out_peak_below_release_v", "hold_low_violations", "en_peak_below_release_v",
    "out_at_low_line_v", "low_line_violations", "i_vddh_at_point_a", "vref_at_point_v",
    "pnp_veb_peak_v", "pnp_j_min_a_um2", "pnp_j_max_a_um2", "soa_violations", "soa_rail_violations", "soa_rail_tail_excursion_v",
    "load_soa_rail_violations", "load_soa_rail_worst_excursion_v",
)

BATCH_CAPACITY_WAIT_S = 600
# Recorded P45 units take under 7 s. A minute per deck also fits the 1 h job ceiling.
BATCH_UNIT_TIMEOUT_S = 60
KLT = "klt"


class BenchError(ValueError):
    """A trace file or bench result that cannot be read as the contract requires."""


def _uvlo_node(name: str) -> str:
    return {"GND": GND, "VDDH": "vddh", "EN": "en"}.get(name, f"{UVLO}.{name.lower()}")


def _load_node(name: str) -> str:
    return {"GND": GND, "VDDH": "vddh", "IN": "vddh", "EN": "en", "OUT": "out"}.get(name, f"{LOAD}.{name.lower()}")


def devices() -> tuple[list[gd.Device], list[gd.Device]]:
    """``(UVLO, load)`` transistors; ``Device`` order is gate, drain, source, body."""
    uvlo = [gd.Device(f"{UVLO}.{ref.lower()}", _uvlo_node(g), _uvlo_node(d), _uvlo_node(s), _uvlo_node(b))
            for ref, g, d, s, b in TRANSISTORS]
    load = [gd.Device(f"{LOAD}.{ref.lower()}", _load_node(g), _load_node(d), _load_node(s), _load_node(b))
            for ref, g, d, s, b in os_mod.TRANSISTORS]
    return uvlo, load


def node_names() -> list[str]:
    """``v()`` node names covering every terminal of both instances."""
    return ["vddh", "en", "out"] + [f"{UVLO}.{name.lower()}" for name in INTERNAL_NODES] + [
        f"{LOAD}.{name.lower()}" for name in os_mod.INTERNAL_NODES
    ]


def _off_rail(table: list[gd.Device], rail: list[float], traces: dict[str, list[float]]) -> tuple[int, float, float]:
    """``(violations in the window, worst in-window excursion, tail excursion)``
    of SOA.3 over every terminal node of ``table``: a node is off its rail when
    it is above VDDH + :data:`RAIL_MARGIN_V` or below -``RAIL_MARGIN_V``."""
    nodes = {node for d in table for _, a, b in d.terminal_pairs() for node in (a, b)} - {GND}
    count, worst, tail = 0, 0.0, 0.0
    for name in nodes:
        for sample, supply in zip(traces[name], rail):
            excursion = max(sample - supply - RAIL_MARGIN_V, -RAIL_MARGIN_V - sample, 0.0)
            if supply >= SOA3_WINDOW_V:
                count += excursion > 0.0
                worst = max(worst, excursion)
            else:
                tail = max(tail, excursion)
    return count, worst, tail


def soa_summary(t, traces: dict[str, list[float]]) -> tuple[int, int, float, int, float]:
    """``(SOA.1 violations, SOA.3 violations, SOA.3 tail, load SOA.3 violations, load SOA.3 worst)``.

    SOA.1 is the peak terminal stress of every transistor of both blocks over
    the whole trace, limits supplied per device and terminal (nothing is
    inferred from a device name). SOA.3 -- every node within VDDH +/-
    0.2 V -- is checked over the UVLO's own nodes while VDDH is at or above
    :data:`SOA3_WINDOW_V`; below it the ramp is collapsing the rail under
    node capacitances, and the worst excursion is reported as the tail. The
    load's nodes are reported the same way but not checked: the output
    stage's gate-stack midpoints kick below ground at the EN edges, which is
    that block's SOA.3 assessment, not this one's.
    """
    uvlo, load = devices()
    violations = len(gd.soa_check(t, traces, uvlo + load, os_mod.terminal_limits(uvlo + load)))
    count, _, tail = _off_rail(uvlo, traces["vddh"], traces)
    load_count, load_worst, _ = _off_rail(load, traces["vddh"], traces)
    return violations, count, tail, load_count, load_worst


#: A sample this close under a level counts as having reached it: the
#: simulator writes rail voltages a hair under their nominal values.
LEVEL_EPSILON_V = 1e-6


def _first_index(rail: list[float], stop: int, level: float) -> int:
    """Index of the first sample of the rising half, up to ``stop``, at or above ``level``."""
    for index in range(stop + 1):
        if rail[index] >= level - LEVEL_EPSILON_V:
            return index
    raise BenchError(f"VDDH never reaches {level:g} V on the rising ramp (peak {max(rail):g} V)")


def _clamp_readout(t, rail, out, en, peak, thresholds):
    """Grade both closed clamp windows and the finite edges of a commanded-on ramp."""
    signals = {"out": out, "en": en}
    halves = (
        (t[:peak + 1], rail[:peak + 1], thresholds.v_rising, thresholds.t_rising, True),
        (t[peak:], rail[peak:], thresholds.v_falling, thresholds.t_falling, False),
    )
    low_times, low_out, low_en = [], [], []
    violations = 0
    for times, supply, trip_v, trip_t, rising in halves:
        clamp_v = trip_v - HOLD_LOW_GUARD_V
        if sum(v < clamp_v for v in supply) < 2:
            raise BenchError("fewer than two samples in a guaranteed hold-low window")
        boundary = gd._crossing_times(times, supply, clamp_v, rising)
        if not boundary:
            raise BenchError("ramp does not cover the guaranteed hold-low window")
        clamp_t = boundary[0]
        window = (t[0], clamp_t) if rising else (clamp_t, t[-1])
        clamp_times, clamp = gd.crop(t, signals, *window)
        low_times.extend(clamp_times)
        low_out.extend(clamp["out"])
        low_en.extend(clamp["en"])

        # Read both transitions from the clamped end toward the 0.5 V trip.
        # A separate excursion above the clamp, even inside the 1 mV interval,
        # cannot be part of the monotonic release (or reassertion) edge.
        edge_window = (clamp_t, trip_t) if rising else (trip_t, clamp_t)
        _, transition = gd.crop(t, {"out": out}, *edge_window)
        edge = transition["out"] if rising else transition["out"][::-1]
        violations += any(a >= HOLD_LOW_V and b < a for a, b in zip(edge, edge[1:]))

    # An early pulse through 0.5 V cannot designate itself the release.
    violations += any(
        value < gd.UVLO_OUT_ENABLE_V for time, value in zip(t, out)
        if thresholds.t_rising < time < thresholds.t_falling
    )
    violations += len(gd.hold_low_check(low_times, low_out, v_max=HOLD_LOW_V))
    return max(low_out), max(low_en), violations


def evaluate(t, traces: dict[str, list[float]], vdd_point: float) -> dict[str, float]:
    """Derived measurements for one PVT point, from its exported traces.

    The release and drop-out levels come from
    :func:`gate_driver.uvlo_thresholds` on the driver's OUT (the output
    stage's, driven by ``EN``). The clamp and its transitions on both
    halves are checked by :func:`_clamp_readout` (UVL.5 / UVL.8 / NC-2).
    OUT at the low line is read where the rising ramp first reaches 4.50 V
    (UVL.4), and the
    quiescent current, the reference and the pnp emitter currents where it
    first reaches the point's own supply level.
    """
    traces[GND] = [0.0] * len(t)
    rail, out, en = traces["vddh"], traces["out"], traces["en"]
    thresholds = gd.uvlo_thresholds(t, rail, out)
    peak = max(range(len(rail)), key=rail.__getitem__)
    out_peak, en_peak, hold_violations = _clamp_readout(t, rail, out, en, peak, thresholds)
    low_line = out[_first_index(rail, peak, LOW_LINE_V)]
    at = _first_index(rail, peak, vdd_point)
    current = traces["i_vddh"][at]
    densities = [traces[branch][at] / (units * PNP_EMITTER_UM2) for _, _, units, branch in PNP]
    veb = max(abs(sample) for _, node, _, _ in PNP for sample in traces[f"{UVLO}.{node.lower()}"])
    violations, off_rail, tail, load_off_rail, load_worst = soa_summary(t, traces)
    return {
        **thresholds.as_dict(),
        "out_peak_below_release_v": out_peak,
        "hold_low_violations": float(hold_violations),
        "en_peak_below_release_v": en_peak,
        "out_at_low_line_v": low_line,
        "low_line_violations": float(
            len(gd.operating_supply_gate(thresholds.v_rising, v_ddh_min=LOW_LINE_V))
            + (low_line < OUT_HIGH_FRACTION * LOW_LINE_V)
        ),
        "i_vddh_at_point_a": current,
        "vref_at_point_v": traces[f"{UVLO}.vr"][at],
        "pnp_veb_peak_v": veb,
        "pnp_j_min_a_um2": min(densities),
        "pnp_j_max_a_um2": max(densities),
        "soa_violations": float(violations),
        "soa_rail_violations": float(off_rail),
        "soa_rail_tail_excursion_v": tail,
        "load_soa_rail_violations": float(load_off_rail),
        "load_soa_rail_worst_excursion_v": load_worst,
    }


def read_dut(path: Path) -> tuple[bytes, str]:
    """The DUT bytes, read once, and their sha256: deck and record name the same capture."""
    data = path.read_bytes()
    return data, hashlib.sha256(data).hexdigest()


def duts_from(captures: tuple[tuple[bytes, str], ...]):
    """``extra_subckts`` callable: the captured DUT subckts, inlined verbatim."""
    texts = [data.decode().rstrip("\n") for data, _ in captures]
    return lambda _pdk: texts


def exporting(tb, trace_dir: str):
    """``(copy of tb, number of exports)``: the same manifest with one
    ``wrdata`` line after its analysis and the ``let`` lines that follow it,
    naming ``trace_dir/0.dat`` (relative to ngspice's working directory)."""
    if sum(1 for line in tb.analyses if line.split()[0] in ("tran", "dc", "op")) != 1:
        raise BenchError(f"{tb.experiment}: the bench exports one analysis, not {tb.analyses!r}")
    vectors = [f"v({name})" for name in node_names()] + os_mod.let_vectors(tb.analyses)
    line = f"wrdata {trace_dir}/0.dat " + " ".join(vectors)
    return replace(tb, analyses=tb.analyses + (line,)), 1


def portable_deck(tb, pdk: Pdk, point, extra_subckts) -> str:
    """The core's deck for ``point``, rewritten to run on a fleet worker.

    Exactly two absolute paths become portable: the model library, which the
    worker resolves inside its own PDK root, and the testbench fragment,
    which ships beside the deck. The DUT subckts are inlined by the core
    ahead of the fragment, so the result is self-contained but for those two
    files. Any other shape is refused: a deck that silently kept a path to
    this host would fail on the worker, or worse, run against a different file.
    """
    text = runner.compose_deck(tb, pdk, point, num_threads=1, extra_subckts=extra_subckts)
    lib = f'.lib "{runner.absolute_path(pdk.model_lib)}"'
    fragment = f'.include "{runner.absolute_path(tb.include_path)}"'
    if text.count(lib) != 1 or text.count(fragment) != 1:
        raise BenchError("the composed deck does not carry exactly one library and one fragment path")
    return text.replace(lib, f'.lib "$PDK_ROOT/{pdk.variant}/{pdk.model_lib_rel}"').replace(
        fragment, f'.include "{tb.include_path.name}"'
    )


def batch_request(corner_ids: list[str], timeout_s: int) -> dict:
    """The ``klt sim`` ``decks`` request: one deck per PVT point, each exporting its trace file."""
    return {
        "backend": "batch",
        "models": {"pdk": "sky130A"},
        "decks": [
            {"id": corner_id, "deck": f"decks/{corner_id}.spice", "outputs": ["traces/0.dat"],
             "timeout_s": timeout_s}
            for corner_id in corner_ids
        ],
        "options": {"require_pdk_match": True},
        "batch": {"capacity_wait_s": BATCH_CAPACITY_WAIT_S},
    }


def submit_batch(request_path: Path, outdir: Path, report_path: Path, transcript: Path, host_prefix: str) -> dict:
    """Run one ``decks`` request on the batch fleet and return its report.

    ``klt sim`` writes the report to stdout for exit codes 0, 3 and 4 alike,
    so the report's ``status`` is the verdict, never the exit code alone
    (exit 3 is a declared limit failing; klt grades nothing here). Any other
    exit carries no report: the transcript is kept and the error raised.
    ``host_prefix`` (the scratch workspace) is replaced by ``<scratch>`` in
    the transcript, so the evidence never names a host path.
    """
    argv = [KLT, "sim", str(request_path), "--backend", "batch", "--format", "json",
            "--wait-for-capacity", str(BATCH_CAPACITY_WAIT_S), "-o", str(outdir), "--report-out", str(report_path)]
    done = subprocess.run(argv, capture_output=True, text=True, check=False)
    transcript.write_text(
        (f"$ {' '.join(argv)}\nexit {done.returncode}\n--- stderr ---\n{done.stderr}\n--- stdout ---\n{done.stdout}\n")
        .replace(host_prefix, "<scratch>")
    )
    if done.returncode not in (0, 3, 4):
        envelope = done.stderr[done.stderr.rfind("\n{") + 1:] if "\n{" in done.stderr else ""
        raise BenchError(
            f"klt sim exited {done.returncode} without a report: {envelope.strip() or done.stderr.strip()[-600:]}"
        )
    try:
        return json.loads(done.stdout)
    except ValueError as exc:
        raise BenchError(f"klt sim exit {done.returncode}: stdout is not a report ({exc})") from exc


def collect_batch(report: dict, outdir: Path, points, vdd_of: dict[str, float], bundle: Path) -> list[runner.PointResult]:
    """Turn the fleet's per-unit output into one :class:`runner.PointResult` per point.

    Each unit's deck and streams are copied into the evidence bundle under
    the point's id, the same names a local run leaves, and its trace file is
    evaluated by the same :func:`evaluate`. A unit the fleet reports as
    anything but ``pass`` is a failed point carrying the fleet's diagnostic.
    """
    if report.get("mode") != "decks":
        raise BenchError(f"klt sim report is a {report.get('mode')!r} report, not a decks report")
    results: list[runner.PointResult] = []
    by_id = {unit["id"]: unit for unit in report.get("units", [])}
    for point in points:
        corner_id = point.corner_id
        kept_deck, kept_log = bundle / f"{corner_id}.spice", bundle / f"{corner_id}.log"
        deck_src = outdir.parent / "decks" / f"{corner_id}.spice"
        if deck_src.is_file():
            shutil.copyfile(deck_src, kept_deck)
        refs = {"deck": kept_deck.name, "log": kept_log.name, "deck_path": kept_deck, "log_path": kept_log}
        unit = by_id.get(corner_id)
        unit_dir = outdir / corner_id
        streams = ""
        for stream in ("stdout.bin", "stderr.bin"):
            if (unit_dir / stream).is_file():
                streams += f"--- {stream} ---\n" + (unit_dir / stream).read_text(errors="replace")
        if unit is None:
            kept_log.write_text(streams + "no unit of this id in the klt sim report\n")
            results.append(runner.PointResult(point=point, status="error", **refs,
                                              message="klt sim report has no unit for this point"))
            continue
        diagnostics = "; ".join(
            f"{d.get('code', 'diagnostic')}: {d.get('message', '')}".strip(": ") for d in unit.get("diagnostics", [])
        )
        kept_log.write_text(streams + f"klt sim unit status {unit.get('status')}, exit {unit.get('exit_code')}"
                            + (f", {diagnostics}" if diagnostics else "") + "\n")
        if unit.get("status") != "pass":
            results.append(runner.PointResult(point=point, status="failed", **refs,
                                              seconds=float(unit.get("duration_s") or 0.0),
                                              message=f"fleet unit {unit.get('status')}: {diagnostics}"))
            continue
        measurements = runner.parse_measurements(streams)
        missing = [name for name in MEASURES if name not in measurements]
        errors = [line.strip() for line in streams.splitlines() if runner._ERROR_RE.match(line)]
        if missing or errors:
            results.append(runner.PointResult(point=point, status="failed", measurements=measurements, **refs,
                                              seconds=float(unit.get("duration_s") or 0.0),
                                              message=(errors[0] if errors else "") + f"; measurements missing: {', '.join(missing)}"))
            continue
        trace = unit_dir / "traces" / "0.dat"
        try:
            if not trace.is_file():
                raise BenchError(f"{corner_id}: the fleet unit exported no trace file")
            results.append(runner.PointResult(
                point=point, status="ok", measurements={**measurements, **evaluate(*os_mod.read_wrdata(trace), vdd_of[corner_id])},
                seconds=float(unit.get("duration_s") or 0.0), **refs))
        except (BenchError, gd.TraceError, OSError, KeyError, ValueError) as exc:
            results.append(runner.PointResult(point=point, status="failed", measurements=measurements, **refs,
                                              seconds=float(unit.get("duration_s") or 0.0),
                                              message=f"trace check failed: {exc}"))
    return results


def _levels(text: str | None, default: float) -> list[float]:
    return os_mod._levels(text, default)


def _preflight(pdk: Pdk):
    """Toolchain pins against this host: ``(ngspice version, pins, drifts)``."""
    ngspice = ngspice_version()
    pins = toolchain_mod.load_pins(SIM_DIR)
    drifts = toolchain_mod.check(pdk.version, ngspice, sys.version.split()[0], pins)
    if drifts:
        print(toolchain_mod.format_drifts(drifts), file=sys.stderr)
    return ngspice, pins, drifts


def _record(tb, pdk, points, results, started, git, ngspice, captures, pins, drifts, *, record_id, bundle, wall,
            supersedes, subset_reason, extra, allow_unswept_axes) -> int:
    """Write the append-only record of a completed run; 0 only when it passes."""
    if os_mod.installed_version(pdk) != pdk.version:
        print("error: the PDK SOURCES revision changed during the run; record not written", file=sys.stderr)
        return 1
    selected = {point.corner.name: point.corner for point in points}
    extensions = replace(
        tb.evidence,
        extra={
            **tb.evidence.extra,
            **{f"{path.name} sha256": digest for path, (_, digest) in zip((DUT_PATH, LOAD_PATH), captures)},
            "Library file": pdk.model_lib_rel,
            "Library sha256": hashlib.sha256(pdk.model_lib.read_bytes()).hexdigest(),
            "SOURCES line": pdk.version,
            "Corner sections": "; ".join(f"{c.name}={','.join(c.sections)}" for c in selected.values()),
            **extra,
        },
    )
    record = report_mod.build_record(
        tb, pdk, points, results, ngspice, REPO_ROOT, record_id, started.isoformat(), wall,
        supersedes=supersedes, subset_reason=subset_reason, git=git, evidence_dir=bundle,
        extensions=extensions, allow_unswept_axes=allow_unswept_axes,
        toolchain=toolchain_mod.summary(drifts, pins, allowed=False),
    )
    report_mod.write_netlist_snapshot(tb, tb.experiment_dir, record_id)
    path = report_mod.write_record(record, tb.experiment_dir)
    report_mod.finalize_bundle(bundle)
    print(f"wrote {path}  status={record['status']}")
    for failure in record["checks"]["failures"]:
        print("FAIL:", report_mod.describe_failure(failure), file=sys.stderr)
    return 0 if record["status"] in ("pass", "characterized") else 1


def run(
    experiment: str,
    corners: str | None = None,
    temps: str | None = None,
    supplies: str | None = None,
    write: bool = True,
    subset_reason: str = "",
    supersedes: str = "",
) -> int:
    """Run a single local point (N0 by default) through the core's runner, recording it when ``write``."""
    tb = load(SIM_DIR / experiment)
    selected = resolve_corners(parse_corner_list("tt" if corners is None else corners))
    temperatures = _levels(temps, 27.0)
    voltages = _levels(supplies, tb.nominal_supply_v)
    if len(selected) != 1 or len(temperatures) != 1 or len(voltages) != 1:
        print("error: local component benches take one PVT point; submit grids with "
              "python3 -m harness.uvlo grid (klt sim on the batch fleet)", file=sys.stderr)
        return 2
    points = build_grid(selected, temperatures, voltages)
    point = points[0]
    pdk = os_mod.pin_pdk(find_pdk(SIM_DIR))
    ngspice, pins, drifts = _preflight(pdk)
    if drifts:
        return 3
    subset_reason, supersedes = subset_reason.strip(), supersedes.strip()
    if write:
        if not report_mod.matrix_conformance(tb, points)["full"] and not subset_reason:
            print("error: subset of the mandated PVT matrix needs --subset-reason", file=sys.stderr)
            return 2
        if supersedes and not report_mod.record_exists(tb.experiment_dir, supersedes):
            print(f"error: --supersedes {supersedes!r} does not name an existing record", file=sys.stderr)
            return 2
    started = _dt.datetime.now(_dt.timezone.utc)
    git = report_mod.git_provenance(REPO_ROOT)
    workdir = cli._allocate_workspace(tb.experiment_dir / "_build", "run" if write else "nowrite")
    if workdir is None:
        return 1
    bundle = None
    if write:
        record_id, bundle = report_mod.reserve_record_id(REPO_ROOT, tb.experiment_dir, started, git)
    traces = workdir / "traces"
    traces.mkdir()
    captures = (read_dut(DUT_PATH), read_dut(LOAD_PATH))
    freeze(tb, bundle / "frozen" if bundle else workdir / "frozen")
    deck_tb, exports = exporting(tb, "traces")
    result = run_point(
        deck_tb, pdk, point, workdir, log_dir=bundle, extra_subckts=duts_from(captures), num_threads=1
    )
    if result.status == "ok" and len(list(traces.glob("*.dat"))) != exports:
        result.status, result.message = "failed", "a trace export is missing"
    if result.status == "ok":
        try:
            derived = evaluate(*os_mod.read_wrdata(next(traces.glob("*.dat"))), point.vdd)
            if not all(math.isfinite(value) for value in derived.values()):
                raise BenchError("nonfinite derived measurement")
            result.measurements.update(derived)
        except (StopIteration, BenchError, gd.TraceError, OSError, KeyError, ValueError) as exc:
            result.status, result.message = "failed", f"trace check failed: {exc}"
    results = [result]
    print(point.corner_id, result.status, result.message)
    if not write:
        print(point.corner_id, result.measurements)
        analysis = report_mod.analyze_results(tb, points, results, allow_unswept_axes=True)
        cli._print_diagnostics(analysis["n_ok"], len(results), analysis["failures"], analysis["reconciliation"])
        return 0 if result.status == "ok" and analysis["reconciliation"]["complete"] and not analysis["failures"] else 1
    return _record(tb, pdk, points, results, started, git, ngspice, captures, pins, drifts, record_id=record_id,
                   bundle=bundle, wall=(_dt.datetime.now(_dt.timezone.utc) - started).total_seconds(),
                   supersedes=supersedes, subset_reason=subset_reason, extra={},
                   allow_unswept_axes=bool(subset_reason))


def grid(experiment: str, supersedes: str = "", dry_run: bool = False, corners: str | None = None) -> int:
    """Run the full grid on the batch fleet through ``klt sim`` and record it.

    The grid is the manifest's corners by its temperatures by its supply
    points (grid P45 for the shipped manifests), expanded by the core's own
    arithmetic. Each point is one deck; nothing is simulated on this host.
    ``dry_run`` stages the decks and validates the request without
    launching, and records nothing.
    """
    tb = load(SIM_DIR / experiment)
    supersedes = supersedes.strip()
    if not dry_run and supersedes and not report_mod.record_exists(tb.experiment_dir, supersedes):
        print(f"error: --supersedes {supersedes!r} does not name an existing record", file=sys.stderr)
        return 2
    points = build_grid(
        resolve_corners(parse_corner_list(corners) if corners else None), tb.temperatures_c,
        supply_points(tb.nominal_supply_v, tb.supply_tolerance),
    )
    if not report_mod.matrix_conformance(tb, points)["full"]:
        print("error: grid takes the full PVT matrix of the manifest; a single point is `run`", file=sys.stderr)
        return 2
    pdk = os_mod.pin_pdk(find_pdk(SIM_DIR))
    ngspice, pins, drifts = _preflight(pdk)
    if drifts:
        return 3
    started = _dt.datetime.now(_dt.timezone.utc)
    git = report_mod.git_provenance(REPO_ROOT)
    workdir = cli._allocate_workspace(tb.experiment_dir / "_build", "grid")
    if workdir is None:
        return 1
    captures = (read_dut(DUT_PATH), read_dut(LOAD_PATH))
    bundle = None
    if not dry_run:
        record_id, bundle = report_mod.reserve_record_id(REPO_ROOT, tb.experiment_dir, started, git)
    freeze(tb, bundle / "frozen" if bundle else workdir / "frozen")
    request_dir = workdir / "klt-sim"
    decks_dir = request_dir / "decks"
    decks_dir.mkdir(parents=True)
    shutil.copyfile(tb.include_path, decks_dir / tb.include_path.name)
    vdd_of = {}
    for point in points:
        deck_tb, exports = exporting(tb, "traces")
        if exports != 1:
            return 1
        (decks_dir / f"{point.corner_id}.spice").write_text(portable_deck(deck_tb, pdk, point, duts_from(captures)))
        vdd_of[point.corner_id] = point.vdd
    request_path = request_dir / "uvlo-grid.request.json"
    request_path.write_text(json.dumps(batch_request([p.corner_id for p in points], BATCH_UNIT_TIMEOUT_S), indent=1) + "\n")
    if dry_run:
        done = subprocess.run([KLT, "sim", str(request_path), "--dry-run", "--backend", "batch", "--format", "json"],
                              capture_output=True, text=True, check=False)
        print(done.stdout or done.stderr)
        print(f"staged {len(points)} decks under {request_dir}")
        return 0 if done.returncode == 0 else 1
    print(f"submitting {len(points)} decks to the batch fleet (job transcript in the evidence bundle)", flush=True)
    report = submit_batch(request_path, request_dir / "out", request_dir / "report.json",
                             request_dir / "transcript.txt", str(workdir))
    shutil.copyfile(request_path, bundle / "klt-sim-request.json")
    shutil.copyfile(request_dir / "report.json", bundle / "klt-sim-report.json")
    shutil.copyfile(request_dir / "transcript.txt", bundle / "klt-sim-transcript.txt")
    results = collect_batch(report, request_dir / "out", points, vdd_of, bundle)
    for result in results:
        print(result.point.corner_id, result.status, result.message)
    remote = report.get("environment", {}).get("remote", {}) or {}
    extra = {
        "Execution": f"klt sim decks request on the batch fleet: {len(points)} units, report status {report.get('status')}",
        "Batch job": str(remote.get("job_id") or ",".join(str(j) for j in report.get("environment", {}).get("job_ids", []) or [])),
        "Runner klt version": str(report.get("environment", {}).get("runner_klt_version") or remote.get("runner_klt_version") or "not reported"),
        "Fleet ngspice": str(report.get("environment", {}).get("engine_version") or "not reported"),
        "Worker PDK stamp": str(((remote.get("worker_environment") or {}).get("pdk")) or "not reported"),
        "klt sim report": f"corners/{record_id}/klt-sim-report.json",
    }
    return _record(tb, pdk, points, results, started, git, ngspice, captures, pins, drifts, record_id=record_id,
                   bundle=bundle, wall=(_dt.datetime.now(_dt.timezone.utc) - started).total_seconds(),
                   supersedes=supersedes, subset_reason="", extra=extra, allow_unswept_axes=False)


def main(argv: list[str] | None = None) -> int:
    import argparse

    parser = argparse.ArgumentParser(prog="harness.uvlo", description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    p_run = sub.add_parser("run", help="run one UVLO experiment at a single local point")
    p_run.add_argument("experiment", choices=sorted(INSTANCES))
    p_run.add_argument("--corners", help="one process corner (default: tt)")
    p_run.add_argument("--temps", help="one temperature in degrees C (default: 27)")
    p_run.add_argument("--supplies", help="one VDDH in volts (default: nominal)")
    p_run.add_argument("--no-write", action="store_true")
    p_run.add_argument("--subset-reason", default="")
    p_run.add_argument("--supersedes", default="")
    p_grid = sub.add_parser("grid", help="run the full grid on the batch fleet through klt sim and record it")
    p_grid.add_argument("experiment", choices=sorted(INSTANCES))
    p_grid.add_argument("--corners", default=None, help="corner or corner-set names (default: the manifest's)")
    p_grid.add_argument("--supersedes", default="")
    p_grid.add_argument("--dry-run", action="store_true", help="stage decks and validate the request; launch nothing")
    args = parser.parse_args(argv)
    try:
        if args.command == "grid":
            return grid(args.experiment, supersedes=args.supersedes, dry_run=args.dry_run, corners=args.corners)
        return run(
            args.experiment, corners=args.corners, temps=args.temps, supplies=args.supplies,
            write=not args.no_write, subset_reason=args.subset_reason, supersedes=args.supersedes,
        )
    except (NgspiceMissing, OSError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
