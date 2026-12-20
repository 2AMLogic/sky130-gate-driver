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

Nothing here is a spec bound: every limit comes from the manifest, which
restates ``spec/target-spec.md``. Stdlib only.
"""

from __future__ import annotations

from dataclasses import dataclass, fields, replace
import datetime as _dt
import hashlib
import math
import sys
from pathlib import Path

from . import cli
from . import gate_driver as gd
from . import report as report_mod
from . import toolchain as toolchain_mod
from .corners import build_grid, parse_corner_list, resolve_corners
from .pdk import Pdk, find_pdk
from .runner import NgspiceMissing, ngspice_version, run_point
from .testbench import freeze, load

SIM_DIR = Path(__file__).resolve().parent.parent
REPO_ROOT = SIM_DIR.parent
DUT_PATH = REPO_ROOT / "design" / "output_stage.spice"

GND = "0"
#: spec section 3.4, SOA.1 (``*_g5v0d10v5``): every DUT device is a 5 V one.
LIMITS_5V: dict[str, float] = {"gs": 5.5, "gd": 5.5, "ds": 11.0, "bs": 5.5}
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


def devices(slug: str, instance: str) -> list[gd.Device]:
    """Every transistor of one DUT instance; ``Device`` order is gate, drain,
    source, body. Ports are top-level nodes, other nodes instance-local."""

    def node(name: str) -> str:
        if name == "GND":
            return GND
        if name == "VDDH":
            return "vddh"
        return INSTANCES[slug][instance].get(name, f"{instance}.{name.lower()}")

    table = TRANSISTORS_NC3 if slug == "output_stage_nc3" else TRANSISTORS
    return [gd.Device(f"{instance}.{ref}", node(g), node(d), node(s), node(b)) for ref, g, d, s, b in table]


def node_names(slug: str) -> list[str]:
    """``v()`` node names covering every terminal of every DUT instance."""
    out = ["vddh"]
    for instance in INSTANCES[slug]:
        out += list(INSTANCES[slug][instance].values())
        out += [f"{instance}.{name.lower()}" for name in internal_nodes(slug)]
    return list(dict.fromkeys(out))


def soa_summary(t, traces: dict[str, list[float]], slug: str, instance: str) -> tuple[int, int]:
    """``(SOA.1 violations, SOA.3 rail violations)`` of one DUT instance over
    the whole trace. Limits are supplied per device and terminal; nothing is
    inferred from a device name."""
    table = devices(slug, instance)
    violations = len(gd.soa_check(t, traces, table, {d.name: LIMITS_5V for d in table}))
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


def read_wrdata(path: Path) -> tuple[list[float], dict[str, list[float]]]:
    """``(time, {vector: values})`` from a ``wrdata`` file written in
    single-scale form with a name header (``set wr_singlescale`` and ``set
    wr_vecnames``). A ``v(node)`` column becomes key ``node``; any other column
    keeps its vector name."""
    lines = path.read_text().splitlines()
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
    traces[GND] = [0.0] * len(t)
    out: dict[str, float] = {"soa_violations": 0.0, "soa_rail_violations": 0.0}
    for instance in INSTANCES[slug]:
        violations, off_rail = soa_summary(t, traces, slug, instance)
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
        print("error: local component benches take one PVT point; submit grids with "
              "klt sim --wait-for-capacity 600", file=sys.stderr)
        return 2
    points = build_grid(selected, temperatures, voltages)
    point = points[0]
    pdk = pin_pdk(find_pdk(SIM_DIR))
    ngspice = ngspice_version()
    pins = toolchain_mod.load_pins(SIM_DIR)
    drifts = toolchain_mod.check(pdk.version, ngspice, sys.version.split()[0], pins)
    if drifts:
        print(toolchain_mod.format_drifts(drifts), file=sys.stderr)
        return 3
    subset_reason, supersedes = subset_reason.strip(), supersedes.strip()
    if write:
        if not report_mod.matrix_conformance(tb, points)["full"] and not subset_reason:
            print("error: subset of the mandated PVT matrix needs --subset-reason", file=sys.stderr)
            return 2
        if supersedes and not report_mod.record_exists(tb.experiment_dir, supersedes):
            print(f"error: --supersedes {supersedes!r} does not name an existing record",
                  file=sys.stderr)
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
        toolchain=toolchain_mod.summary(drifts, pins, allowed=False),
    )
    report_mod.write_netlist_snapshot(tb, tb.experiment_dir, record_id)
    path = report_mod.write_record(record, tb.experiment_dir)
    report_mod.finalize_bundle(bundle)
    print(f"wrote {path}  status={record['status']}")
    for failure in record["checks"]["failures"]:
        print("FAIL:", report_mod.describe_failure(failure), file=sys.stderr)
    return 0 if record["status"] in ("pass", "characterized") else 1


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
    args = parser.parse_args(argv)
    try:
        return run(
            args.experiment, corners=args.corners, temps=args.temps, supplies=args.supplies,
            write=not args.no_write, subset_reason=args.subset_reason, supersedes=args.supersedes,
        )
    except (NgspiceMissing, OSError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
