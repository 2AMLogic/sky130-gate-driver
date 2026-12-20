"""Level-shifter component bench driver: traces in, SOA and fail-safe checks out.

BLOCK-SPECIFIC LAYER on the generic core, like :mod:`gate_driver`, whose
extractors it calls and never restates. The generic ``cli run`` only reads the
scalar ``m_*`` lines a deck prints; this module adds what the level-shifter
bench (issue #4) needs beyond that:

- the DUT (``design/level_shifter.spice``) is inlined into every deck through
  the core's ``extra_subckts`` extension point, so the retained deck in the
  evidence bundle is the exact netlist that ran;
- one ``wrdata`` line is appended after each analysis, exporting every DUT
  terminal node to the run's scratch directory;
- the exported traces are read back and checked with
  :func:`gate_driver.timing`, :func:`gate_driver.soa_check` and peak searches;
  the results are merged into the point's measurements under ``measure`` names
  the manifest declares with the literal expression ``0`` (they are computed
  here, not by ngspice), so the generic evaluator and the append-only record
  writer under :mod:`report` apply the manifest's limits unchanged.

Nothing here is a spec bound: every limit comes from the manifest, which
restates ``spec/target-spec.md``. Stdlib only.
"""

from __future__ import annotations

import dataclasses
import datetime as _dt
import hashlib
import math
import re
import sys
from pathlib import Path

from . import gate_driver as gd
from . import report as report_mod
from . import toolchain as toolchain_mod
from .corners import build_grid, parse_corner_list, resolve_corners, select_corner_names, supply_points
from .pdk import find_pdk
from .runner import NgspiceMissing, ngspice_version, run_point
from .testbench import freeze, load

SIM_DIR = Path(__file__).resolve().parent.parent
REPO_ROOT = SIM_DIR.parent
DUT_PATH = REPO_ROOT / "design" / "level_shifter.spice"

GND = "0"
#: spec section 3.4, SOA.1 (``*_g5v0d10v5``) and SOA.2 (``*_01v8``).
LIMITS_5V: dict[str, float] = {"gs": 5.5, "gd": 5.5, "ds": 11.0, "bs": 5.5}
LIMITS_LV: dict[str, float] = {"gs": 1.95, "gd": 1.95, "ds": 1.95, "bs": 1.95}
RAIL_MARGIN_V = 0.20
H5V = ("P1", "P2", "N1", "N2")

#: ngspice diagnostics that name a node with no DC path, an undefined value or
#: a failed solve. Ordinary convergence notes are not matched.
_FLOATING_RE = re.compile(
    r"singular matrix|floating node|no dc path|dc path to ground|undefined value|timestep too small",
    re.IGNORECASE,
)

#: Per experiment: ``(instance, IN node, VDDH node, VDDL node or GND, OUT node,
#: OUTB node)`` for every DUT instance in its fragment.
INSTANCES: dict[str, tuple[tuple[str, str, str, str, str], ...]] = {
    "level_shifter": (("xdut", "in", "vddh", "vddl", "out", "outb"),),
    "level_shifter_failsafe": (
        ("xdut_s", "ins", "vddhs", GND, "outs", "outbs"),
        ("xdut_r", "inr", "vddhr", GND, "outr", "outbr"),
        ("xdut_l", "inl", "vddhl", GND, "outl", "outbl"),
    ),
}


class BenchError(ValueError):
    """A trace file or bench result that cannot be read as the contract requires."""


def devices(instance: str, in_node: str, vddh_node: str, vddl_node: str, out_node: str, outb: str) -> list[gd.Device]:
    """The eight DUT transistors of one instance; ``Device`` order is gate,
    drain, source, body. Ports are top-level nodes; only INB and INBB are
    instance-local."""
    p = f"{instance}."
    return [
        gd.Device("P1", out_node, outb, vddh_node, vddh_node),
        gd.Device("P2", outb, out_node, vddh_node, vddh_node),
        gd.Device("N1", f"{p}inbb", outb, GND, GND),
        gd.Device("N2", f"{p}inb", out_node, GND, GND),
        gd.Device("MP1", in_node, f"{p}inb", vddl_node, vddl_node),
        gd.Device("MN1", in_node, f"{p}inb", GND, GND),
        gd.Device("MP2", f"{p}inb", f"{p}inbb", vddl_node, vddl_node),
        gd.Device("MN2", f"{p}inb", f"{p}inbb", GND, GND),
    ]


def node_names(slug: str) -> list[str]:
    """``v()`` node names covering every terminal of every DUT instance."""
    out: list[str] = []
    for inst, in_node, vddh_node, vddl_node, out_node, outb_node in INSTANCES[slug]:
        out += [in_node, vddh_node, out_node, outb_node, f"{inst}.inb", f"{inst}.inbb"]
        if vddl_node != GND:
            out.append(vddl_node)
    return list(dict.fromkeys(out))


def soa_summary(
    t, traces: dict[str, list[float]], nodes: tuple[str, str, str, str, str], vddl: float
) -> tuple[int, int]:
    """``(violations, rail_tracking_exceptions)`` for one DUT instance.

    SOA.1 limits apply to the ``*_g5v0d10v5`` devices. SOA.2's 1.95 V limit
    applies to the ``*_01v8`` devices; a terminal whose peak lies in
    (1.95 V, ``vddl``] is the spec's bounded rail-tracking exception (section
    3.4, open item 7.1) and is counted separately. Anything above ``vddl``
    is a violation.
    """
    dev = devices(*nodes)
    hv = [d for d in dev if d.name in H5V]
    lv = [d for d in dev if d.name not in H5V]
    violations = gd.soa_check(t, traces, hv, {d.name: LIMITS_5V for d in hv})
    exceptions = 0
    for item in gd.soa_check(t, traces, lv, {d.name: LIMITS_LV for d in lv}):
        if item.v_peak <= vddl + 1e-9:
            exceptions += 1
        else:
            violations.append(item)
    return len(violations), exceptions


def rail_violations(t, traces: dict[str, list[float]], nodes: list[str], vddh: str) -> int:
    """SOA.3: samples where a VDDH-domain node leaves [-0.20, VDDH + 0.20] V.

    The rail is read sample by sample, so a ramping or stepping VDDH is
    compared with itself, never with a settled value.
    """
    gd._validated(t, {name: traces[name] for name in [*nodes, vddh]})
    rail = traces[vddh]
    return sum(
        1
        for name in nodes
        for sample, supply in zip(traces[name], rail)
        if sample > supply + RAIL_MARGIN_V or sample < -RAIL_MARGIN_V
    )


def floating_node_lines(log: str) -> list[str]:
    """Log lines that name a floating, singular or undefined node."""
    return [line.strip() for line in log.splitlines() if _FLOATING_RE.search(line)]


def read_wrdata(path: Path) -> tuple[list[float], dict[str, list[float]]]:
    """``(time, {node: values})`` from a ``wrdata`` file written in
    single-scale form with a name header (``set wr_singlescale`` and ``set
    wr_vecnames``). Each ``v(node)`` column becomes key ``node``."""
    lines = path.read_text().splitlines()
    if len(lines) < 3:
        raise BenchError(f"{path.name}: fewer than two samples")
    names = [name[2:-1] for name in lines[0].split()[1:]]
    columns: list[list[float]] = [[] for _ in range(len(names) + 1)]
    for raw in lines[1:]:
        fields = raw.split()
        if len(fields) != len(names) + 1:
            continue
        for index, field in enumerate(fields):
            columns[index].append(float(field))
    if len(columns[0]) < 2:
        raise BenchError(f"{path.name}: fewer than two samples")
    traces = {name: columns[i + 1] for i, name in enumerate(names)}
    for name, values in traces.items():
        if any(not math.isfinite(v) for v in values):
            raise BenchError(f"{path.name}: node {name} has a non-finite sample")
    return columns[0], traces


def dut_lines(_pdk) -> list[str]:
    """``extra_subckts`` callable: the DUT subckt, inlined verbatim."""
    return [DUT_PATH.read_text().rstrip("\n")]


def dut_sha256() -> str:
    return hashlib.sha256(DUT_PATH.read_bytes()).hexdigest()


def exporting(tb, trace_dir: Path):
    """``(copy of tb, number of exports)``: the same manifest with one
    ``wrdata`` line after each analysis, naming ``trace_dir/<k>.dat``."""
    names = node_names(tb.experiment)
    lines: list[str] = []
    count = 0
    for line in tb.analyses:
        lines.append(line)
        if line.split()[0] in ("tran", "dc", "op"):
            lines.append(f"wrdata {trace_dir / f'{count}.dat'} " + " ".join(f"v({n})" for n in names))
            count += 1
    return dataclasses.replace(tb, analyses=tuple(lines)), count


def evaluate(slug: str, traces_dir: Path, vddl: float, vddh: float, log: str) -> dict[str, float]:
    """Derived measurements for one PVT point, from its exported traces."""
    paths = sorted(traces_dir.glob("*.dat"), key=lambda p: int(p.stem))
    if not paths:
        raise BenchError(f"{traces_dir}: no trace file was exported")
    out: dict[str, float] = {"soa_violations": 0.0, "soa_rail_violations": 0.0,
                             "floating_nodes": float(len(floating_node_lines(log)))}
    peak: dict[tuple[int, str], float] = {}
    timing: dict[str, float] = {}
    for index, path in enumerate(paths):
        t, traces = read_wrdata(path)
        for nodes in INSTANCES[slug]:
            in_node, vddh_node, vddl_node, out_node, outb_node = nodes[1:]
            local = {**traces, GND: [0.0] * len(t)}
            if vddl_node == GND:
                local["vddl"] = [0.0] * len(t)
            violations, _ = soa_summary(t, local, nodes, vddl)
            out["soa_violations"] += violations
            out["soa_rail_violations"] += rail_violations(t, local, [out_node, outb_node], vddh_node)
            peak[(index, out_node)] = max(traces[out_node])
            if slug == "level_shifter":
                timing = gd.timing(t, traces[in_node], traces[out_node], vddl=vddl, vddh=vddh).summary()
    if slug == "level_shifter":
        out["t_pd_lh_s"] = timing.get("t_pd_lh_s", float("nan"))
        out["t_pd_hl_s"] = timing.get("t_pd_hl_s", float("nan"))
        out["t_r_s"] = timing.get("t_r_s", float("nan"))
        out["t_f_s"] = timing.get("t_f_s", float("nan"))
    else:
        out["out_peak_step_v"] = peak[(0, "outs")]
        out["out_peak_ramp_1us_v"] = peak[(0, "outr")]
        out["out_peak_ramp_slow_v"] = peak[(len(paths) - 1, "outl")]
    return out


def run(slug: str, corners: str | None = None, write: bool = True, subset_reason: str = "") -> int:
    """Run one level-shifter experiment over its grid; record it when ``write``."""
    tb = load(SIM_DIR / slug)
    names = parse_corner_list(corners) if corners else None
    selected = resolve_corners(select_corner_names(names, tb.corners))
    pdk = find_pdk(SIM_DIR)
    ngspice = ngspice_version()
    pins = toolchain_mod.load_pins(SIM_DIR)
    drifts = toolchain_mod.check(pdk.version, ngspice, sys.version.split()[0], pins)
    if drifts:
        print(toolchain_mod.format_drifts(drifts), file=sys.stderr)
        return 3
    points = build_grid(selected, tb.temperatures_c, supply_points(tb.nominal_supply_v, tb.supply_tolerance))
    started = _dt.datetime.now(_dt.timezone.utc)
    git = report_mod.git_provenance(REPO_ROOT)
    bundle = None
    if write:
        if not report_mod.matrix_conformance(tb, points)["full"] and not subset_reason.strip():
            print("error: subset of the mandated PVT matrix needs --subset-reason", file=sys.stderr)
            return 2
        record_id, bundle = report_mod.reserve_record_id(REPO_ROOT, tb.experiment_dir, started, git)
    workdir = (bundle / "scratch") if bundle else tb.experiment_dir / "_build" / started.strftime("run-%Y%m%dT%H%M%S")
    traces = workdir / "traces"
    workdir.mkdir(parents=True, exist_ok=True)
    freeze(tb, workdir / "frozen")
    deck_tb, exports = exporting(tb, traces)
    results = []
    for point in points:
        traces.mkdir(exist_ok=True)
        for stale in traces.glob("*.dat"):
            stale.unlink()
        result = run_point(deck_tb, pdk, point, workdir, log_dir=bundle, extra_subckts=dut_lines)
        if result.status == "ok" and len(list(traces.glob("*.dat"))) != exports:
            result.status, result.message = "failed", "a trace export is missing"
        if result.status == "ok":
            vddl = 0.0 if slug.endswith("failsafe") else gd.vddl_of(point)
            try:
                derived = evaluate(slug, traces, vddl, point.vdd, result.log_path.read_text())
                if not all(math.isfinite(v) for v in derived.values()):
                    raise BenchError("nonfinite derived measurement")
                result.measurements.update(derived)
            except (BenchError, gd.TraceError, OSError) as exc:
                result.status, result.message = "failed", f"trace check failed: {exc}"
        results.append(result)
        print(result.point.corner_id, result.status, result.message)
    if not write:
        return 0 if all(r.status == "ok" for r in results) else 1
    wall = (_dt.datetime.now(_dt.timezone.utc) - started).total_seconds()
    record = report_mod.build_record(
        tb, pdk, points, results, ngspice, REPO_ROOT, record_id, started.isoformat(), wall,
        subset_reason=subset_reason, git=git, evidence_dir=bundle,
        toolchain=toolchain_mod.summary(drifts, pins, allowed=False),
    )
    record["evidence"]["extra"]["dut_sha256"] = dut_sha256()
    report_mod.write_netlist_snapshot(tb, tb.experiment_dir, record_id)
    report_mod.finalize_bundle(bundle)
    path = report_mod.write_record(record, tb.experiment_dir)
    print(f"wrote {path}  status={record['status']}")
    for failure in record["checks"]["failures"]:
        print("FAIL:", report_mod.describe_failure(failure), file=sys.stderr)
    return 0 if record["status"] in ("pass", "characterized") else 1


def main(argv: list[str] | None = None) -> int:
    import argparse

    parser = argparse.ArgumentParser(prog="harness.level_shifter", description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    p_run = sub.add_parser("run", help="run one level-shifter experiment")
    p_run.add_argument("experiment", choices=sorted(INSTANCES))
    p_run.add_argument("--corners", default=None)
    p_run.add_argument("--no-write", action="store_true")
    p_run.add_argument("--subset-reason", default="")
    args = parser.parse_args(argv)
    try:
        return run(args.experiment, corners=args.corners, write=not args.no_write,
                   subset_reason=args.subset_reason)
    except (NgspiceMissing, OSError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
