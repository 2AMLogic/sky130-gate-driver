"""Output-stage component bench driver: traces in, timing, dead-time, shoot-through, hold-low and SOA checks out.

BLOCK-SPECIFIC LAYER on the generic core, like :mod:`gate_driver`, whose
extractors it calls and never restates. The generic ``cli run`` only reads the
scalar ``m_*`` lines a deck prints; this module adds what the output-stage
benches (issue #6) need beyond that:

- the DUT (``design/output_stage.spice``, the ``klt netlist`` export of
  ``design/output_stage.sch``) is inlined into every deck through the core's
  ``extra_subckts`` extension point, so the retained deck in the evidence
  bundle is the exact netlist that ran;
- one ``wrdata`` line is appended after each analysis, exporting every DUT
  terminal node and every current vector the manifest's ``let`` lines define
  (the output devices' own drain currents, read from the simulator's device
  probes) to the run's scratch directory, which is never evidence;
- the exported traces are read back and measured with :mod:`gate_driver`
  (:func:`~gate_driver.timing`, :func:`~gate_driver.shoot_through_charge`,
  :func:`~gate_driver.peak_currents`, :func:`~gate_driver.pullup_resistance`,
  :func:`~gate_driver.pulldown_resistance`, :func:`~gate_driver.hold_low_check`,
  :func:`~gate_driver.soa_check`) and with :func:`gate_dead_time`, the one
  measurement the block layer did not have yet (spec DT.1); the results are
  merged into the point's measurements under ``measure`` names the manifest
  declares with the literal expression ``0`` (they are computed here, not by
  ngspice), so the generic evaluator and the append-only record writer under
  :mod:`report` apply the manifest's limits unchanged.

Grid P45 (issue #27) goes through the batch fleet, since the derived rows
need the traces and a local grid is forbidden on a shared host::

    python3 -m harness.output_stage render <experiment> <dir>
    klt sim <dir>/request.json --wait-for-capacity 600 --require-pdk-match \\
        -o <dir>/out --report-out <dir>/report.json
    python3 -m harness.output_stage collect <experiment> <dir>

``render`` writes the deck of every point of :func:`gate_driver.p45_grid`
with the full-duration bench, unchanged, plus the ``klt sim`` request;
``collect`` reads the fleet's traces back through :func:`evaluate`, verifies
every deck against the report and the tree, and writes one append-only
45-point record. The manifests carry the N0 column; the grid is graded every
point against the every-point column of spec section 4 and N0 against the N0
column (:data:`EVERY_POINT`, :func:`grade`).

Nothing here is a spec bound: every limit comes from the manifest, which
restates ``spec/target-spec.md``, or from :data:`EVERY_POINT`, which restates
the same table's every-point column. Stdlib only.
"""

from __future__ import annotations

from dataclasses import dataclass, fields, replace
import datetime as _dt
import hashlib
import json
import math
import sys
from pathlib import Path

from . import cli
from . import gate_driver as gd
from . import report as report_mod
from .corners import build_grid, check_unique_artifact_ids, parse_corner_list, resolve_corners
from .pdk import Pdk, find_pdk
from .runner import NgspiceMissing, PointResult, absolute_path, compose_deck, run_point
from .testbench import freeze, load

SIM_DIR = Path(__file__).resolve().parent.parent
REPO_ROOT = SIM_DIR.parent
DUT_PATH = REPO_ROOT / "design" / "output_stage.spice"

GND = "0"
#: spec section 3.4, SOA.1 (``*_g5v0d10v5``): every DUT device is a 5 V one.
LIMITS_5V = {"gs": 5.5, "gd": 5.5, "ds": 11.0}
#: In this DUT, NMOS bodies are tied to ground and PMOS bodies to VDDH.
BODY_LIMITS_5V = {GND: (-5.5, 0.0), "vddh": (0.0, 5.5)}
RAIL_MARGIN_V = 0.20
#: spec DRV.1: the reference load on OUT, farads.
LOAD_F = 1e-9
#: spec UVL.5 / NC-1 hold-low bound on OUT, volts.
HOLD_LOW_V = 0.2

#: One DUT transistor as ``(reference, gate, drain, source, body)`` in DUT node
#: names; the same order as the ``d g s b`` cards of the netlist.
TRANSISTORS: tuple[tuple[str, str, str, str, str], ...] = (
    ("MNNA", "IN", "N1", "N1M", "GND"),
    ("MNNB", "EN", "N1M", "GND", "GND"),
    ("MPNA", "IN", "N1", "VDDH", "VDDH"),
    ("MPNB", "EN", "N1", "VDDH", "VDDH"),
    ("MNA", "N1", "ACT", "GND", "GND"),
    ("MPA", "N1", "ACT", "VDDH", "VDDH"),
    ("MNGA", "GP", "G1", "G1M", "GND"),
    ("MNGB", "N1", "G1M", "GND", "GND"),
    ("MPGA", "N1", "G1", "VDDH", "VDDH"),
    ("MPGB", "GP", "G1", "VDDH", "VDDH"),
    ("MNG", "G1", "GN", "GND", "GND"),
    ("MPG", "G1", "GN", "VDDH", "VDDH"),
    ("MNX", "GN", "GNB", "GND", "GND"),
    ("MPX", "GN", "GNB", "VDDH", "VDDH"),
    ("MNP1", "GNB", "GP", "GPM", "GND"),
    ("MNP2", "ACT", "GPM", "GND", "GND"),
    ("MPP1", "ACT", "GP", "VDDH", "VDDH"),
    ("MPP2", "GNB", "GP", "VDDH", "VDDH"),
    ("MP1", "GP", "OUT", "VDDH", "VDDH"),
    ("MP2", "GP", "OUT", "VDDH", "VDDH"),
    ("MN1", "GN", "OUT", "GND", "GND"),
    ("MN2", "GN", "OUT", "GND", "GND"),
)

#: The NC-3 known-bad variant (spec section 6): the input stage and the output
#: devices of the DUT with the two output gates driven by plain inverters of
#: ACT, so the break-before-make feedback is gone and the dead time is zero.
TRANSISTORS_NC3: tuple[tuple[str, str, str, str, str], ...] = TRANSISTORS[:6] + (
    ("MGN", "ACT", "GN", "GND", "GND"),
    ("MGNP", "ACT", "GN", "VDDH", "VDDH"),
    ("MGP", "ACT", "GP", "GND", "GND"),
    ("MGPP", "ACT", "GP", "VDDH", "VDDH"),
) + TRANSISTORS[18:]

#: Nodes of the DUT other than its ports.
INTERNAL_NODES = ("N1", "N1M", "ACT", "G1", "G1M", "GNB", "GP", "GPM", "GN")
INTERNAL_NODES_NC3 = ("N1", "N1M", "ACT", "GN", "GP")

#: Per experiment: instance name -> its top-level IN / EN / OUT node names.
INSTANCES: dict[str, dict[str, dict[str, str]]] = {
    "output_stage": {
        "xdrv": {"IN": "indrv", "EN": "endrv", "OUT": "outdrv"},
        "xent": {"IN": "inent", "EN": "enent", "OUT": "outent"},
        "xenr": {"IN": "inenr", "EN": "enenr", "OUT": "outenr"},
    },
    "output_stage_forced": {
        "xf0": {"IN": "in", "EN": "en", "OUT": "o0"},
        "xfh": {"IN": "in", "EN": "en", "OUT": "oh"},
        "xfhm": {"IN": "in", "EN": "en", "OUT": "ohm"},
    },
    "output_stage_nc3": {"xnc3": {"IN": "innc3", "EN": "ennc3", "OUT": "outnc3"}},
}

#: (instance, stimulus, OUT, pull-up current, pull-down current) for every
#: switching instance used to measure timing, dead time and charge.
TIMED = {
    "output_stage": (
        ("xdrv", "indrv", "outdrv", "ip_xdrv", "in_xdrv"),
        ("xenr", "enenr", "outenr", "ip_xenr", "in_xenr"),
    ),
    "output_stage_nc3": (("xnc3", "innc3", "outnc3", "ip_xnc3", "in_xnc3"),),
}


class BenchError(ValueError):
    """A trace file or bench result that cannot be read as the contract requires."""


@dataclass(frozen=True)
class GateTransition:
    """One output transition seen on the two output-gate drives.

    ``t_off`` is when the first gate drive crossed 50 % of VDDH, turning its
    device off; ``t_on`` when the other did, turning its device on. ``fall``
    means both drives fell (OUT rises), ``rise`` that both rose (OUT falls).
    """

    off_gate: str
    on_gate: str
    t_off: float
    t_on: float
    direction: str

    @property
    def t_dt(self) -> float:
        """Break-before-make dead time, ``t_on - t_off``; negative is overlap,
    the device being turned on crossed 50 % before the other was turned off."""
        return self.t_on - self.t_off

    @property
    def overlaps(self) -> bool:
        return self.t_dt < 0.0


def gate_dead_time(t, v_gn, v_gp, *, vddh: float) -> tuple[GateTransition, ...]:
    """Break-before-make dead time of every output transition (spec DT.1).

    ``v_gn`` and ``v_gp`` are the pull-down and pull-up gate drives. Each is
    read at 50 % of ``vddh``; every crossing, in either direction, is an event.
    Consecutive events pair into one transition. When both drives fall (OUT
    rises) the pull-down gate GN turns its device off and GP turns the pull-up
    on; when both rise it is the other way round. ``t_dt`` is the on-role
    crossing minus the off-role crossing whatever their order, so a negative
    value is an overlap: the device being turned on crossed before the other
    was turned off. The two drives must alternate and keep one direction within
    a pair; two crossings of the same drive in a row, a pair of opposite
    directions, or an odd crossing count (a drive pulsed on its own) is a
    :class:`~gate_driver.MissingCrossingError`, never a zero dead time.
    """
    times, traces = gd._validated(t, {"gn": v_gn, "gp": v_gp})
    vddh = gd._positive(vddh, "vddh")
    level = 0.5 * vddh
    events: list[tuple[float, str, bool]] = []
    for gate in ("gn", "gp"):
        for rising in (True, False):
            events += [(x, gate, rising) for x in gd._crossing_times(times, traces[gate], level, rising)]
    events.sort()
    if not events:
        raise gd.MissingCrossingError(
            f"neither output gate drive crosses 50 % of VDDH ({level:.4g} V): no transition to read"
        )
    if len(events) % 2:
        raise gd.MissingCrossingError(
            f"output gate drives do not pair: {len(events)} crossing(s) at {level:.4g} V is an odd "
            "number, so the last crossing has no partner"
        )
    out: list[GateTransition] = []
    for index in range(0, len(events) - 1, 2):
        (t_first, first, dir_first), (t_second, second, dir_second) = events[index], events[index + 1]
        if first == second:
            raise gd.MissingCrossingError(
                f"output gate drives do not pair: {first} crosses {level:.4g} V twice in a row "
                f"(at {t_first!r} s and {t_second!r} s) with no crossing of the other drive between"
            )
        if dir_first != dir_second:
            raise gd.MissingCrossingError(
                f"output gate drives do not pair: {first} and {second} cross {level:.4g} V at "
                f"{t_first!r} s and {t_second!r} s in opposite directions"
            )
        rising = dir_first
        off_gate = "gp" if rising else "gn"
        crossed = {first: t_first, second: t_second}
        on_gate = "gn" if rising else "gp"
        out.append(GateTransition(off_gate, on_gate, crossed[off_gate], crossed[on_gate],
                                  "rise" if rising else "fall"))
    return tuple(out)


def internal_nodes(slug: str) -> tuple[str, ...]:
    return INTERNAL_NODES_NC3 if slug == "output_stage_nc3" else INTERNAL_NODES


def devices(
    slug: str, instance: str, extra: tuple[tuple[str, str, str, str, str], ...] = ()
) -> list[gd.Device]:
    """Every transistor of one DUT instance; ``Device`` order is gate, drain,
    source, body. Ports are top-level nodes, other nodes instance-local.
    ``extra`` appends devices for this call only, in :data:`TRANSISTORS` form."""

    def node(name: str) -> str:
        if name == "GND":
            return GND
        if name == "VDDH":
            return "vddh"
        return INSTANCES[slug][instance].get(name, f"{instance}.{name.lower()}")

    table = TRANSISTORS_NC3 if slug == "output_stage_nc3" else TRANSISTORS
    return [gd.Device(f"{instance}.{ref}", node(g), node(d), node(s), node(b)) for ref, g, d, s, b in table + extra]


def node_names(slug: str) -> list[str]:
    """``v()`` node names covering every terminal of every DUT instance."""
    out = ["vddh"]
    for instance in INSTANCES[slug]:
        out += list(INSTANCES[slug][instance].values())
        out += [f"{instance}.{name.lower()}" for name in internal_nodes(slug)]
    return list(dict.fromkeys(out))


def terminal_limits(table):
    """SOA.1 limits for output-stage and UVLO devices with rail-tied bodies."""
    return {d.name: {**LIMITS_5V, "bs": BODY_LIMITS_5V[d.body]} for d in table}


def soa_summary(
    t, traces: dict[str, list[float]], slug: str, instance: str,
    extra: tuple[tuple[str, str, str, str, str], ...] = (),
) -> tuple[int, int]:
    """``(SOA.1 violations, SOA.3 rail violations)`` of one DUT instance over
    the whole trace. Limits are supplied per device and terminal; nothing is
    inferred from a device name."""
    table = devices(slug, instance, extra)
    violations = len(gd.soa_check(t, traces, table, terminal_limits(table)))
    nodes = {node for d in table for _, a, b in d.terminal_pairs() for node in (a, b)} - {GND}
    gd._validated(t, {name: traces[name] for name in [*sorted(nodes), "vddh"]})
    rail = traces["vddh"]
    off_rail = sum(
        1
        for name in nodes
        for sample, supply in zip(traces[name], rail)
        if sample > supply + RAIL_MARGIN_V or sample < -RAIL_MARGIN_V
    )
    return violations, off_rail


def read_wrdata(path: Path, *, expected_sha256: str | None = None) -> tuple[list[float], dict[str, list[float]]]:
    """``(time, {vector: values})`` from a ``wrdata`` file written in
    single-scale form with a name header (``set wr_singlescale`` and ``set
    wr_vecnames``). A ``v(node)`` column becomes key ``node``; any other column
    keeps its vector name. When given a digest, parse only the bytes it identifies."""
    raw = path.read_bytes()
    if expected_sha256 is not None and hashlib.sha256(raw).hexdigest() != expected_sha256:
        raise BenchError(f"{path}: SHA-256 differs from the recorded trace")
    lines = raw.decode().splitlines()
    del raw
    header = lines[0].split() if lines else []
    if len(header) < 2 or header[0] != "time":
        raise BenchError(f"{path.name}:1: expected a time column and at least one vector")
    names = [name[2:-1] if name.startswith("v(") and name.endswith(")") else name for name in header[1:]]
    if len(set(names)) != len(names):
        raise BenchError(f"{path.name}:1: duplicate vector name")
    columns: list[list[float]] = [[] for _ in range(len(names) + 1)]
    for line_number, raw in enumerate(lines[1:], start=2):
        fields = raw.split()
        if not fields:
            continue
        if len(fields) != len(header):
            raise BenchError(f"{path.name}:{line_number}: expected {len(header)} fields, got {len(fields)}")
        for column, name, field in zip(columns, header, fields):
            try:
                value = float(field)
            except ValueError as exc:
                raise BenchError(f"{path.name}:{line_number}: invalid {name} sample {field!r}") from exc
            if not math.isfinite(value):
                raise BenchError(f"{path.name}:{line_number}: non-finite {name} sample {field!r}")
            column.append(value)
    if len(columns[0]) < 2:
        raise BenchError(f"{path.name}: fewer than two samples")
    traces = {name: columns[index + 1] for index, name in enumerate(names)}
    return columns[0], traces


@dataclass(frozen=True)
class PinnedPdk(Pdk):
    """The PDK install as it stood at preflight: the path is resolved once, so
    a symlink retargeted mid-run cannot move the run, the digest or the record
    to another install, and ``version`` is the SOURCES line read once then."""

    pinned_version: str = "unknown"

    @property
    def version(self) -> str:
        return self.pinned_version


def pin_pdk(pdk: Pdk) -> PinnedPdk:
    values = {f.name: getattr(pdk, f.name) for f in fields(Pdk)}
    values["path"] = pdk.path.resolve()
    return PinnedPdk(**values, pinned_version=pdk.version)


def installed_version(pdk: PinnedPdk) -> str:
    """The SOURCES line now on disk at the pinned install."""
    return Pdk.version.fget(pdk)


def read_dut() -> tuple[bytes, str]:
    """The DUT bytes, read once, and their sha256. The deck and the record
    both use this one capture, so an edit during a run cannot make the record
    name a different DUT from the one simulated."""
    data = DUT_PATH.read_bytes()
    return data, hashlib.sha256(data).hexdigest()


def dut_lines_from(data: bytes):
    """``extra_subckts`` callable: the captured DUT subckt, inlined verbatim."""
    text = data.decode().rstrip("\n")
    return lambda _pdk: [text]


def let_vectors(analyses: tuple[str, ...]) -> list[str]:
    """Vector names the manifest's ``let`` lines define (``let name = ...``)."""
    names = []
    for line in analyses:
        fields = line.split()
        if fields[:1] == ["let"]:
            names.append(fields[1])
    return names


def exporting(tb, trace_dir: str):
    """``(copy of tb, number of exports)``: the same manifest with one
    ``wrdata`` line after its single analysis and the ``let`` lines that follow
    it, naming ``trace_dir/0.dat``. ``trace_dir`` is relative to ngspice's
    working directory, so a checkout path with a space stays one argument."""
    if trace_dir != trace_dir.strip() or any(c.isspace() or c in "\"'" for c in trace_dir):
        raise BenchError(f"trace directory {trace_dir!r} must be a plain relative name")
    if sum(1 for line in tb.analyses if line.split()[0] in ("tran", "dc", "op")) != 1:
        raise BenchError(f"{tb.experiment}: the bench exports one analysis, not {tb.analyses!r}")
    vectors = [f"v({name})" for name in node_names(tb.experiment)] + let_vectors(tb.analyses)
    line = f"wrdata {trace_dir}/0.dat " + " ".join(vectors)
    return replace(tb, analyses=tb.analyses + (line,)), 1


def _window(times: list[float], values: list[float], t_start: float, t_stop: float) -> list[float]:
    return gd.crop(times, {"v": values}, t_start, t_stop)[1]["v"]


def _mean(times: list[float], values: list[float], t_start: float, t_stop: float) -> float:
    window = _window(times, values, t_start, t_stop)
    return math.fsum(window) / len(window)


def _integral(tc: list[float], values: list[float]) -> float:
    return math.fsum(0.5 * (values[k] + values[k + 1]) * (tc[k + 1] - tc[k]) for k in range(len(tc) - 1))


def edge_charge(
    times: list[float], edge: gd.Edge, i_pullup: list[float], i_pulldown: list[float]
) -> tuple[float, float]:
    """``(shoot-through charge, load charge)`` of one output edge.

    The window runs from just before the input edge to well after OUT has
    settled. The first value is ST.1 through :func:`~gate_driver.shoot_through_charge`;
    the second is the charge through the conducting pull. The bench compares
    it with ``C_LOAD * VDDH`` to check the probe polarity and scale. During
    overlap the conducting pull can carry additional shoot-through current.
    """
    t_start, t_stop = max(times[0], edge.t_in - 2e-9), min(times[-1], edge.t_stop + 10e-9)
    tc, window = gd.crop(times, {"up": i_pullup, "down": i_pulldown}, t_start, t_stop)
    conducting = window["up"] if edge.direction == "lh" else window["down"]
    return gd.shoot_through_charge(tc, window["up"], window["down"]), _integral(tc, conducting)


def evaluate(slug: str, traces_dir: Path, vddh: float) -> dict[str, float]:
    """Derived measurements for one PVT point, from its exported traces."""
    paths = sorted(traces_dir.glob("*.dat"), key=lambda p: int(p.stem))
    if not paths:
        raise BenchError(f"{traces_dir}: no trace file was exported")
    t, traces = read_wrdata(paths[0])
    return evaluate_traces(slug, t, traces, vddh)


def evaluate_traces(
    slug: str, t: list[float], traces: dict[str, list[float]], vddh: float,
    extra: tuple[tuple[str, str, str, str, str], ...] = (),
) -> dict[str, float]:
    """Derived measurements for one PVT point, from the export :func:`read_wrdata` parsed.

    ``traces`` gains a ground column in place: ``wrdata`` exports no node 0
    and every device table names it. A caller that measures the same samples
    again, as the sizing sweep does, keeps using the mapping. ``extra`` adds
    devices to every instance's SOA grading (see :func:`devices`); the recorded
    bench passes none.
    """
    traces[GND] = [0.0] * len(t)
    out: dict[str, float] = {"soa_violations": 0.0, "soa_rail_violations": 0.0}
    for instance in INSTANCES[slug]:
        violations, off_rail = soa_summary(t, traces, slug, instance, extra)
        out["soa_violations"] += violations
        out["soa_rail_violations"] += off_rail
    if slug == "output_stage_forced":
        # The forced bench starts its rising IN ramp at 10 ns and its falling
        # ramp at 60 ns. Each peak includes settling after its own ramp.
        rise_t, rise = gd.crop(t, {"i_o0": traces["i_o0"]}, 10e-9, 60e-9)
        fall_t, fall = gd.crop(t, {"i_oh": traces["i_oh"]}, 60e-9, 100e-9)
        out["i_peak_source_a"] = gd.peak_currents(rise_t, rise["i_o0"]).source_a
        out["i_peak_sink_a"] = gd.peak_currents(fall_t, fall["i_oh"]).sink_a
        out["r_on_pullup_ohm"] = gd.pullup_resistance(
            vddh, _mean(t, traces["ohm"], 25e-9, 55e-9), _mean(t, traces["i_ohm"], 25e-9, 55e-9)
        )
        out["r_on_pulldown_ohm"] = gd.pulldown_resistance(
            _mean(t, traces["ohm"], 70e-9, 99e-9), _mean(t, traces["i_ohm"], 70e-9, 99e-9)
        )
        return out

    transitions = []
    charges = {"lh": [], "hl": []}
    for instance, in_node, out_node, i_up, i_down in TIMED[slug]:
        transitions.extend(gate_dead_time(t, traces[f"{instance}.gn"], traces[f"{instance}.gp"], vddh=vddh))
        timing = gd.timing(t, traces[in_node], traces[out_node], vddl=vddh, vddh=vddh)
        summary = timing.summary()
        summary["t_pd_mismatch_s"] = abs(summary["t_pd_lh_s"] - summary["t_pd_hl_s"])
        summary["out_high_v"] = max(traces[out_node])
        summary["out_low_v"] = min(traces[out_node])
        prefix = "en_" if instance == "xenr" else ""
        out.update({prefix + name: value for name, value in summary.items()})
        for tag, edges in (("lh", timing.lh), ("hl", timing.hl)):
            charges[tag].extend(edge_charge(t, edge, traces[i_up], traces[i_down]) for edge in edges)
    out["t_dt_min_s"] = min(tr.t_dt for tr in transitions)
    out["gate_overlap_count"] = float(sum(tr.overlaps for tr in transitions))
    for tag, direction in (("lh", "rise"), ("hl", "fall")):
        out[f"q_st_{tag}_c"] = max(q_st for q_st, _ in charges[tag])
        fractions = [q_pull / (LOAD_F * vddh) for _, q_pull in charges[tag]]
        out[f"q_{direction}_frac_min"] = min(fractions)
        out[f"q_{direction}_frac_max"] = max(fractions)
    if slug == "output_stage":
        out["out_peak_en0_v"] = max(traces["outent"])
        out["hold_low_violations"] = float(
            len(gd.hold_low_check(t, traces["outent"], v_max=HOLD_LOW_V))
        )
    return out


def _levels(text: str | None, default: float) -> list[float]:
    if text is None:
        return [default]
    try:
        return [float(part) for part in text.split(",")]
    except ValueError as exc:
        raise ValueError(f"expected comma-separated numbers, got {text!r}") from exc


def run(
    slug: str,
    corners: str | None = None,
    temps: str | None = None,
    supplies: str | None = None,
    write: bool = True,
    subset_reason: str = "",
    supersedes: str = "",
) -> int:
    """Run a single local point (N0 by default), recording it when ``write``."""
    tb = load(SIM_DIR / slug)
    selected = resolve_corners(parse_corner_list("tt" if corners is None else corners))
    temperatures = _levels(temps, 27.0)
    voltages = _levels(supplies, tb.nominal_supply_v)
    if len(selected) != 1 or len(temperatures) != 1 or len(voltages) != 1:
        print("error: local component benches take one PVT point; render the grid with "
              "`render` and submit it with klt sim --wait-for-capacity 600", file=sys.stderr)
        return 2
    points = build_grid(selected, temperatures, voltages)
    point = points[0]
    pdk = pin_pdk(find_pdk(SIM_DIR))
    pre = cli._toolchain_preflight(pdk, False, sim_dir=SIM_DIR)
    if isinstance(pre, int):
        return pre
    ngspice, tc_summary = pre
    subset_reason, supersedes = subset_reason.strip(), supersedes.strip()
    if write:
        if not cli._subset_reason_ok(tb, points, subset_reason):
            return 2
        if not cli._supersedes_ok(tb, supersedes):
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
    dut_bytes, dut_digest = read_dut()
    lib_digest = hashlib.sha256(pdk.model_lib.read_bytes()).hexdigest()
    freeze(tb, bundle / "frozen" if bundle else workdir / "frozen")
    deck_tb, exports = exporting(tb, "traces")
    result = run_point(
        deck_tb, pdk, point, workdir, log_dir=bundle, extra_subckts=dut_lines_from(dut_bytes), num_threads=1
    )
    if result.status == "ok" and len(list(traces.glob("*.dat"))) != exports:
        result.status, result.message = "failed", "a trace export is missing"
    if result.status == "ok":
        try:
            derived = evaluate(slug, traces, point.vdd)
            if not all(math.isfinite(value) for value in derived.values()):
                raise BenchError("nonfinite derived measurement")
            result.measurements.update(derived)
        except (BenchError, gd.TraceError, OSError, KeyError) as exc:
            result.status, result.message = "failed", f"trace check failed: {exc}"
    results = [result]
    print(point.corner_id, result.status, result.message)
    if not write:
        print(point.corner_id, result.measurements)
        analysis = report_mod.analyze_results(tb, points, results)
        cli._print_diagnostics(analysis["n_ok"], len(results), analysis["failures"], analysis["reconciliation"])
        ok = result.status == "ok" and analysis["reconciliation"]["complete"] and not analysis["failures"]
        return 0 if ok else 1
    if hashlib.sha256(pdk.model_lib.read_bytes()).hexdigest() != lib_digest:
        print("error: the model library changed during the run; record not written", file=sys.stderr)
        return 1
    if installed_version(pdk) != pdk.version:
        print("error: the PDK SOURCES revision changed during the run; record not written",
              file=sys.stderr)
        return 1
    extra = {
        **tb.evidence.extra,
        "DUT sha256": dut_digest,
        "Library file": pdk.model_lib_rel,
        "Library sha256": lib_digest,
        "SOURCES line": pdk.version,
        "Corner sections": "; ".join(f"{c.name}={','.join(c.sections)}" for c in selected),
    }
    wall = (_dt.datetime.now(_dt.timezone.utc) - started).total_seconds()
    record = report_mod.build_record(
        tb, pdk, points, results, ngspice, REPO_ROOT, record_id, started.isoformat(), wall,
        supersedes=supersedes, subset_reason=subset_reason, git=git, evidence_dir=bundle,
        extensions=replace(tb.evidence, extra=extra),
        toolchain=tc_summary,
    )
    report_mod.write_netlist_snapshot(tb, tb.experiment_dir, record_id)
    path = report_mod.write_record(record, tb.experiment_dir)
    report_mod.finalize_bundle(bundle)
    print(f"wrote {path}  status={record['status']}")
    for failure in record["checks"]["failures"]:
        print("FAIL:", report_mod.describe_failure(failure), file=sys.stderr)
    return 0 if record["status"] in ("pass", "characterized") else 1


# ---- Grid P45 through the batch fleet (issue #27) --------------------------------

#: The every-point column of spec section 4 for the rows that also carry an N0
#: bound. A row not named here has one bound at every point, the manifest's.
EVERY_POINT: dict[str, dict[str, dict]] = {
    "output_stage": {
        "t_pd_s": {"max": 5e-8, "description": "TIM.1: data input 50 % to OUT 50 %, worst edge, <= 50 ns every point"},
        "t_r_s": {"max": 4e-8, "description": "TIM.2: OUT 10 % to 90 % of VDDH into 1.0 nF <= 40 ns every point"},
        "t_f_s": {"max": 4e-8, "description": "TIM.3: OUT 90 % to 10 % of VDDH into 1.0 nF <= 40 ns every point"},
        "t_pd_mismatch_s": {"max": 1e-8, "description": "TIM.4: |t_pd,LH - t_pd,HL| <= 10 ns every point"},
    },
    "output_stage_forced": {
        "i_peak_source_a": {"min": 0.15, "description": "DRV.2: peak source current with OUT held at 0 V and IN rising >= 0.15 A every point"},
        "i_peak_sink_a": {"min": 0.12, "description": "DRV.3: peak sink current with OUT held at VDDH and IN falling >= 0.12 A every point"},
        "r_on_pullup_ohm": {"max": 20, "description": "DRV.4: (VDDH - V_OUT) / I_OUT with OUT held at VDDH/2 and IN high <= 20 ohm every point"},
        "r_on_pulldown_ohm": {"max": 20, "description": "DRV.5: V_OUT / (-I_OUT) with OUT held at VDDH/2 and IN low <= 20 ohm every point"},
    },
    "output_stage_nc3": {
        "t_pd_s": {"max": 5e-8, "description": "TIM.1: data input 50 % to OUT 50 %, worst edge, <= 50 ns every point (informational here)"},
        "t_r_s": {"max": 4e-8, "description": "TIM.2: OUT 10 % to 90 % of VDDH into 1.0 nF <= 40 ns every point (informational here)"},
        "t_f_s": {"max": 4e-8, "description": "TIM.3: OUT 90 % to 10 % of VDDH into 1.0 nF <= 40 ns every point (informational here)"},
    },
}

#: The nominal temperature of grid P45 (spec section 2, N0).
N0_TEMP_C = 27.0

#: Per experiment: the fleet unit's timeout in seconds and the most units one
#: batch job may hold. The job's serial bound, ``units x timeout + 120 s``,
#: stays under the fleet's 3600 s whole-job ceiling. A full-duration
#: ``output_stage`` deck takes about 30 s; the others a few seconds.
FLEET: dict[str, tuple[int, int]] = {
    "output_stage": (120, 25),
    "output_stage_forced": (60, 45),
    "output_stage_nc3": (60, 45),
}

#: The one trace file each deck exports, relative to the unit directory.
TRACE = "traces/0.dat"
RENDERED = "rendered.json"

#: The checks a known-bad variant must fail (spec section 6, NC-3).
CONTROL_CHECKS = ("t_dt_min_s", "gate_overlap_count", "q_st_lh_c", "q_st_hl_c")

GRID_CLAIM = {
    "output_stage": (
        "Component evidence for the output stage alone over grid P45 (process x temperature x "
        "supply, 45 points; spec section 2), against the proposed limits of spec/target-spec.md: "
        "every point meets the every-point column of section 4 and N0 meets the N0 column. The "
        "limits are proposed, not ratified, and this does not grade the integrated driver (#7)."
    ),
    "output_stage_forced": (
        "Component evidence for the output stage alone over grid P45 (process x temperature x "
        "supply, 45 points; spec section 2): forced-output drive (DRV.2 to DRV.5) and terminal SOA "
        "against the proposed limits of spec/target-spec.md, every point against the every-point "
        "column of section 4 and N0 against the N0 column. The limits are proposed, not ratified, "
        "and this does not grade the integrated driver (#7)."
    ),
    "output_stage_nc3": (
        "Known-bad control over grid P45 (process x temperature x supply, 45 points): with the "
        "cross-coupled feedback removed the dead time is zero, the gate drives overlap and Q_ST "
        "exceeds 0.25 nC, so the record is expected to FAIL at every point. A point where none of "
        "the DT.1, overlap or Q_ST checks fails is listed: there the control would be broken."
    ),
}


def every_point_checks(tb) -> dict[str, dict]:
    """The manifest's checks with the rows of :data:`EVERY_POINT` at their
    every-point bound instead of the N0 one."""
    overrides = EVERY_POINT.get(tb.experiment, {})
    return {name: {**check, **overrides.get(name, {})} for name, check in tb.checks.items()}


def is_n0(point, nominal_v: float) -> bool:
    """N0 of spec section 2: ``tt``, 27 C, the nominal supply."""
    return point.corner.name == "tt" and point.temp_c == N0_TEMP_C and point.vdd == round(nominal_v, 6)


def grade(tb, results, summary, sensitivity) -> list[dict]:
    """Check failures over a grid, the way spec section 2 grades it: N0 against
    the N0 column (the manifest's checks), every other point against the
    every-point column. A miss against an N0 bound away from N0 is not here."""
    failures = []
    for at_n0, checks in ((False, every_point_checks(tb)), (True, tb.checks)):
        subset = [r for r in results if is_n0(r.point, tb.nominal_supply_v) == at_n0]
        failures += report_mod.evaluate_checks(checks, subset, summary, sensitivity)
    return failures


def fleet_deck(tb, pdk: Pdk, point, dut_bytes: bytes) -> str:
    """The deck a batch worker runs for ``point``: the local composition with
    the testbench fragment inlined where the local deck ``.include``s it, and
    the PDK install spelled ``$PDK_ROOT`` so the worker resolves its own."""
    deck_tb, _ = exporting(tb, "traces")
    text = compose_deck(deck_tb, pdk, point, num_threads=1, extra_subckts=dut_lines_from(dut_bytes))
    include = f'.include "{absolute_path(tb.include_path)}"'
    if text.count(include) != 1:
        raise BenchError(f"{tb.experiment}: expected one testbench include in the deck, found {text.count(include)}")
    text = text.replace(include, tb.captured_netlist().decode().rstrip("\n"))
    return text.replace(f"{pdk.path}/", f"$PDK_ROOT/{pdk.variant}/")


def render_grid(slug: str, out: Path) -> int:
    """Write the deck of every point of grid P45 for ``slug`` and the ``klt
    sim`` request that runs them on the batch fleet. Nothing is recorded."""
    tb = load(SIM_DIR / slug)
    pdk = pin_pdk(find_pdk(SIM_DIR))
    pre = cli._toolchain_preflight(pdk, False, sim_dir=SIM_DIR)
    if isinstance(pre, int):
        return pre
    ngspice, _ = pre
    points = gd.p45_grid()
    check_unique_artifact_ids(points)
    out.mkdir(parents=True, exist_ok=True)
    dut_bytes, dut_digest = read_dut()
    timeout_s, per_job = FLEET[slug]
    decks = []
    for point in points:
        unit = point.corner_id
        (out / f"{unit}.spice").write_text(fleet_deck(tb, pdk, point, dut_bytes))
        decks.append({"id": unit, "deck": f"{unit}.spice", "outputs": [TRACE], "timeout_s": timeout_s})
    request = {
        "backend": "batch", "models": {"pdk": pdk.variant}, "decks": decks,
        "batch": {"capacity_wait_s": 600, "max_units_per_job": per_job},
        # Two workers: the job's vCPU slice on the shared fleet stays small
        # enough to fit beside other sweeps' submissions.
        "options": {"max_workers": 2},
    }
    (out / "request.json").write_text(json.dumps(request, indent=2) + "\n")
    rendered = {
        "experiment": slug,
        "rendered_utc": _dt.datetime.now(_dt.timezone.utc).isoformat(),
        "grid": [point.corner_id for point in points],
        "dut_sha256": dut_digest,
        "library_sha256": hashlib.sha256(pdk.model_lib.read_bytes()).hexdigest(),
        "sources_line": pdk.version,
        "ngspice": ngspice,
        "git": report_mod.git_provenance(REPO_ROOT),
    }
    (out / RENDERED).write_text(json.dumps(rendered, indent=2) + "\n")
    print(f"{len(decks)} decks in {out}")
    return 0


def report_units(report: dict) -> dict[str, dict]:
    """``id -> unit`` of a ``klt sim`` decks report."""
    units = report.get("units") or []
    if len({unit["id"] for unit in units}) != len(units):
        raise BenchError("duplicate unit ids in the klt sim report")
    return {unit["id"]: unit for unit in units}


def report_jobs(report: dict) -> list[dict]:
    """The ``remote`` block of every batch job behind a report: one, or one
    per shard when the deck list was split."""
    remote = (report.get("environment") or {}).get("remote") or {}
    return list(remote["fleet"]) if "fleet" in remote else ([remote] if remote else [])


def collected_point(slug: str, run_dir: Path, deck: dict, point, unit: dict | None) -> tuple:
    """``(result, deck bytes, log text, trace sha256 or None)`` of one unit: a
    passing fleet unit whose deck hash matches, whose trace reads back and
    whose bytes are the ones the worker hashed is ``ok``; anything else is a
    failed point that says why, never a dropped one."""
    unit_dir = run_dir / "out" / deck["id"]
    deck_path = run_dir / deck["deck"]
    deck_bytes = deck_path.read_bytes()
    log = ""
    for stream in ("stdout.bin", "stderr.bin"):
        if (unit_dir / stream).is_file():
            log += (unit_dir / stream).read_bytes().decode("utf-8", errors="replace") + "\n"
    result = PointResult(point, status="failed", deck=deck["deck"], log=f"{point.corner_id}.log")
    result.seconds = float((unit or {}).get("duration_s") or 0.0)
    trace = unit_dir / TRACE
    digest = None
    if unit is None:
        message = "unit missing from the klt sim report"
    elif unit.get("status") != "pass":
        message = f"klt sim unit status {unit.get('status', 'missing')}"
    elif unit.get("deck_sha256") != hashlib.sha256(deck_bytes).hexdigest():
        message = "deck SHA-256 does not match the klt sim report"
    elif TRACE in (unit.get("missing_outputs") or []) or not trace.is_file():
        message = "trace export missing"
    else:
        message = ""
        try:
            derived = evaluate(slug, trace.parent, point.vdd)
            if not all(math.isfinite(value) for value in derived.values()):
                raise BenchError("nonfinite derived measurement")
            result.measurements.update(derived)
            result.status = "ok"
        except (BenchError, gd.TraceError, OSError, KeyError) as exc:
            message = f"trace check failed: {exc}"
        record = unit_dir / "unit.json"
        if record.is_file():
            digest = (json.loads(record.read_text()).get("output_sha256") or {}).get(TRACE)
            if result.status == "ok" and digest and digest != hashlib.sha256(trace.read_bytes()).hexdigest():
                result.status, result.measurements, message = "failed", {}, "trace is not the file the worker hashed"
                digest = None
    result.message = message
    return result, deck_bytes, log, digest


def write_grid_record(record: dict, experiment_dir: Path) -> Path:
    """Append-only write of a grid record, as :func:`report.write_record` does
    it for the core's layout: exclusive create, never an overwrite."""
    path = experiment_dir / report_mod.RECORDS_DIR / f"{record['record_id']}.md"
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        with open(path, "x", encoding="utf-8") as fh:
            fh.write(render_grid_record(record))
    except FileExistsError as exc:
        raise report_mod.RecordExists(f"{path} already exists; append-only evidence is never rewritten") from exc
    return path


def fleet_lines(report: dict) -> dict[str, str]:
    """Evidence lines naming the batch jobs that ran the decks and the
    worker environment each reported."""
    jobs = report_jobs(report)
    if not jobs:
        return {"Fleet run": "no batch job in the klt sim report"}
    ids = ", ".join(str(job.get("job_id")) for job in jobs)
    states = ", ".join(f"{job.get('state')}, {job.get('instance_type')}, {job.get('elapsed_seconds')} s" for job in jobs)
    stamps = sorted({
        (job.get("worker_environment") or {}).get("pdk", {}).get("stamp_text") or "no stamp" for job in jobs
    })
    comparisons = sorted({
        str((job.get("worker_environment") or {}).get("pdk_stamp_comparison", {}).get("status") or "none")
        for job in jobs
    })
    versions = sorted({str(job.get("runner_klt_version")) for job in jobs})
    return {
        "Fleet job": f"{ids} ({states}); runner klt {', '.join(versions)}",
        "Worker PDK": f"{'; '.join(stamps)}; klt stamp comparison {', '.join(comparisons)}; "
        "collect requires every stamp to be this install's SOURCES line",
    }


def resume_line(report: dict) -> dict[str, str]:
    """What ``klt sim --resume`` reused: those units ran in an earlier job
    whose report is not this one, so the worker PDK stamp above is the job
    that ran the others."""
    resume = (report.get("environment") or {}).get("resume") or {}
    reused = resume.get("resumed_ids") or []
    if not reused:
        return {}
    return {"Resumed units": f"klt sim --resume reused {len(reused)} finished units from an earlier job "
            f"whose report is not this one: {', '.join(reused)}. The worker PDK line describes the job "
            f"that ran the other units only; each reused unit's deck and trace digests were verified."}


def render_grid_record(record: dict) -> str:
    """The core's record with the grid's own sections, ahead of its raw
    evidence: every point's derived values, the misses by point, the N0
    column read away from N0, and the NC-3 verdict."""
    lines = ["", "## Points", "", "Derived measurements per point (SI units), in grid order:", ""]
    for point in record["points"]:
        values = " ".join(f"{name}={value:.6g}" for name, value in point["measurements"].items())
        tail = f" — {point['message']}" if point.get("message") else ""
        digest = (record.get("trace_sha256") or {}).get(point["corner_id"])
        if digest:
            tail += f" [trace sha256 {digest}]"
        lines.append(f"- `{point['corner_id']}` {point['status']}: {values}{tail}" if values
                     else f"- `{point['corner_id']}` {point['status']}{tail}")
    by_point: dict[str, list[str]] = {}
    for failure in record["checks"]["failures"]:
        by_point.setdefault(str(failure.get("at", "grid")), []).append(report_mod.describe_failure(failure))
    if by_point:
        lines += ["", "### Misses by point", ""]
        lines += [f"- `{corner}`: " + "; ".join(rows) for corner, rows in sorted(by_point.items())]
    by_row: dict[str, list[str]] = {}
    for failure in record.get("n0_column_away_from_n0") or []:
        by_row.setdefault(report_mod.describe_failure(failure), []).append(str(failure["at"]))
    if by_row:
        lines += [
            "", "### N0 column away from N0 (informational, not a spec miss)", "",
            "Read against the N0 bounds at the 44 points other than N0, the rows with two columns "
            "would miss as follows; the every-point column is what grades them there:", "",
        ]
        lines += [f"- {row} at {len(points)} point(s): {', '.join(points)}" for row, points in by_row.items()]
    if "control_silent_points" in record:
        silent = record["control_silent_points"]
        measured = sum(1 for p in record["points"] if p["status"] == "ok")
        lines += [
            "", "### NC-3 control", "",
            f"The known-bad variant fails DT.1, the overlap check or ST.1 at {measured - len(silent)} of "
            f"{measured} measured points."
            + (f" Points where it does not: {', '.join(silent)}." if silent else " It fails at every point."),
        ]
    text = report_mod.render_markdown(record)
    sections = "\n".join(lines) + "\n"
    marker = "\n## Raw evidence"
    return text.replace(marker, "\n" + sections + marker, 1) if marker in text else text + sections


def collect_grid(slug: str, run_dir: Path) -> int:
    """Read a finished fleet run of ``slug`` back into one append-only
    45-point record. Every deck must be what this tree renders today and
    what the report says ran; every requested point gets a result."""
    tb = load(SIM_DIR / slug)
    if not (run_dir / RENDERED).is_file() or not (run_dir / "request.json").is_file():
        print(f"error: {run_dir} holds no rendered request; run render first", file=sys.stderr)
        return 2
    rendered = json.loads((run_dir / RENDERED).read_text())
    decks = json.loads((run_dir / "request.json").read_text())["decks"]
    if rendered["experiment"] != slug:
        print(f"error: {run_dir} was rendered for {rendered['experiment']}, not {slug}", file=sys.stderr)
        return 2
    if not (run_dir / "report.json").is_file():
        print(f"error: {run_dir / 'report.json'} is missing: klt sim has not finished", file=sys.stderr)
        return 1
    pdk = pin_pdk(find_pdk(SIM_DIR))
    pre = cli._toolchain_preflight(pdk, False, sim_dir=SIM_DIR)
    if isinstance(pre, int):
        return pre
    _, tc_summary = pre
    dut_bytes, dut_digest = read_dut()
    points = gd.p45_grid()
    grid = [point.corner_id for point in points]
    stale = [
        name for name, was, now in (
            ("DUT", rendered["dut_sha256"], dut_digest),
            ("model library", rendered["library_sha256"], hashlib.sha256(pdk.model_lib.read_bytes()).hexdigest()),
            ("SOURCES line", rendered["sources_line"], pdk.version),
            ("grid", rendered["grid"], grid),
            ("deck list", [deck["id"] for deck in decks], grid),
        ) if was != now
    ]
    stale += [
        deck["id"] for deck, point in zip(decks, points)
        if (run_dir / deck["deck"]).read_text() != fleet_deck(tb, pdk, point, dut_bytes)
    ]
    if stale:
        print(f"error: the bench changed since the decks were rendered ({', '.join(stale[:6])}"
              f"{', ...' if len(stale) > 6 else ''}); render again", file=sys.stderr)
        return 1
    report = json.loads((run_dir / "report.json").read_text())
    units = report_units(report)
    jobs = report_jobs(report)
    foreign = sorted({
        job["worker_environment"]["pdk"]["stamp_text"] for job in jobs
        if (job.get("worker_environment") or {}).get("pdk", {}).get("stamp_text")
        and job["worker_environment"]["pdk"]["stamp_text"] != pdk.version
    })
    if foreign:
        print(f"error: a batch worker ran another PDK revision {foreign}, not {pdk.version!r}; "
              "record not written", file=sys.stderr)
        return 1
    collected = [collected_point(slug, run_dir, deck, point, units.get(deck["id"])) for deck, point in zip(decks, points)]
    results = [result for result, _, _, _ in collected]
    for result in results:
        print(result.point.corner_id, result.status, result.message)

    started = rendered["rendered_utc"]
    git = rendered["git"]
    record_id, bundle = report_mod.reserve_record_id(
        REPO_ROOT, tb.experiment_dir, _dt.datetime.fromisoformat(started), git
    )
    try:
        freeze(tb, bundle / cli.FROZEN_DIRNAME)
        for result, deck_bytes, log, digest in collected:
            result.deck_path = bundle / result.deck
            result.log_path = bundle / result.log
            result.deck_path.write_bytes(deck_bytes)
            result.log_path.write_text(log)
        wall = sum(float(job.get("elapsed_seconds") or 0.0) for job in jobs)
        engine = report.get("engine_version") or next(
            (unit.get("engine_version") for unit in units.values() if unit.get("engine_version")), None
        )
        notes = [note for note in tb.evidence.notes if not note.startswith("Limits are the proposed N0 column")]
        extra = {
            **tb.evidence.extra,
            "DUT sha256": dut_digest,
            "Library file": pdk.model_lib_rel,
            "Library sha256": hashlib.sha256(pdk.model_lib.read_bytes()).hexdigest()
            + " (the submitting host's install; the batch worker ran its own copy of the same SOURCES revision)",
            "SOURCES line": pdk.version,
            "Corner sections": "; ".join(f"{c.name}={','.join(c.sections)}" for c in resolve_corners(None)),
            "Grading": grading_line(tb),
            "Traces": "wrdata traces are not retained; every derived row was computed from them by "
            "harness.output_stage.evaluate when the record was written, and each point names the "
            "SHA-256 the worker recorded for its trace",
            **fleet_lines(report),
            **resume_line(report),
        }
        record = report_mod.build_record(
            replace(tb, checks=every_point_checks(tb)), pdk, points, results,
            f"ngspice-{engine} (batch worker)" if engine else rendered["ngspice"],
            REPO_ROOT, record_id, started, wall, claim=GRID_CLAIM[slug], git=git,
            evidence_dir=bundle, extensions=replace(tb.evidence, extra=extra, notes=notes), toolchain=tc_summary,
        )
        # build_record applied the every-point column to all 45 points; the
        # grid's rule is N0 against the N0 column, so re-grade with it.
        record["checks"]["failures"] = grade(tb, results, record["summary"], record["sensitivity"])
        record["checks"]["passed"] = not record["checks"]["failures"]
        if record["status"] != "error":
            record["status"] = "fail" if record["checks"]["failures"] else "pass"
        away = [result for result in results if not is_n0(result.point, tb.nominal_supply_v)]
        record["n0_column_away_from_n0"] = report_mod.evaluate_checks(
            {name: tb.checks[name] for name in EVERY_POINT.get(slug, {})}, away,
            record["summary"], record["sensitivity"],
        )
        record["trace_sha256"] = {result.point.corner_id: digest for result, _, _, digest in collected if digest}
        if slug == "output_stage_nc3":
            tripped = {
                failure["at"] for failure in record["checks"]["failures"]
                if failure["measurement"] in CONTROL_CHECKS
            }
            record["control_silent_points"] = [
                result.point.corner_id for result in results
                if result.status == "ok" and result.point.corner_id not in tripped
            ]
        report_mod.write_netlist_snapshot(tb, tb.experiment_dir, record_id)
        path = write_grid_record(record, tb.experiment_dir)
        report_mod.finalize_bundle(bundle)
    except BaseException as exc:
        report_mod.mark_incomplete(bundle, f"collect aborted: {type(exc).__name__}: {exc}")
        raise
    print(f"wrote {path}  status={record['status']}")
    for failure in record["checks"]["failures"]:
        print("FAIL:", report_mod.describe_failure(failure), file=sys.stderr)
    return 0 if record["status"] in ("pass", "characterized") else 1


def _bounds(check: dict) -> str:
    return ", ".join(f"{kind} {check[kind]:g}" for kind in ("min", "max") if kind in check)


def grading_line(tb) -> str:
    """The two columns the grid was graded against, row by row."""
    rows = "; ".join(
        f"{name} {_bounds(every)} every point, {_bounds(tb.checks[name])} at N0"
        for name, every in EVERY_POINT.get(tb.experiment, {}).items()
    )
    return (f"Every point against the every-point column of spec/target-spec.md section 4 and N0 "
            f"against the N0 column (spec section 2). Rows with two columns: {rows}. Every other "
            "row has one bound at every point, the manifest's. A miss against an N0 bound away "
            "from N0 is not a spec miss.")


def main(argv: list[str] | None = None) -> int:
    import argparse

    parser = argparse.ArgumentParser(prog="harness.output_stage", description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    p_run = sub.add_parser("run", help="run one output-stage experiment")
    p_run.add_argument("experiment", choices=sorted(INSTANCES))
    p_run.add_argument("--corners", help="one process corner (default: tt)")
    p_run.add_argument("--temps", help="one temperature in degrees C (default: 27)")
    p_run.add_argument("--supplies", help="one VDDH in volts (default: nominal)")
    p_run.add_argument("--no-write", action="store_true")
    p_run.add_argument("--subset-reason", default="")
    p_run.add_argument("--supersedes", default="")
    p_render = sub.add_parser("render", help="render the grid P45 decks and the klt sim request")
    p_render.add_argument("experiment", choices=sorted(INSTANCES))
    p_render.add_argument("out", type=Path, help="directory for the decks and request.json")
    p_collect = sub.add_parser("collect", help="read a finished klt sim run into a 45-point record")
    p_collect.add_argument("experiment", choices=sorted(INSTANCES))
    p_collect.add_argument("run_dir", type=Path, help="the directory render wrote")
    args = parser.parse_args(argv)
    try:
        if args.command == "render":
            return render_grid(args.experiment, args.out.resolve())
        if args.command == "collect":
            return collect_grid(args.experiment, args.run_dir.resolve())
        return run(
            args.experiment, corners=args.corners, temps=args.temps, supplies=args.supplies,
            write=not args.no_write, subset_reason=args.subset_reason, supersedes=args.supersedes,
        )
    except (NgspiceMissing, OSError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
