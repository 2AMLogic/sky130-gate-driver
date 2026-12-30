"""Simulate the level shifter and grade each saved analysis, including DC bias."""

from __future__ import annotations

import argparse
import dataclasses
import datetime as dt
import hashlib
import json
import math
import os
import re
import sys
import tempfile
from pathlib import Path

from . import gate_driver as gd
from . import report, toolchain
from .corners import (
    CORNERS,
    build_grid,
    parse_corner_list,
    resolve_corners,
    supply_points,
)
from .pdk import PdkNotFound, find_pdk
from .runner import NgspiceMissing, ngspice_version, run_point
from .testbench import freeze, load

SIM_DIR = Path(__file__).resolve().parent.parent
ROOT = SIM_DIR.parent
DUT_PATH = ROOT / "design/level_shifter.spice"
LOGIC = "level_shifter"
FAILSAFE = "level_shifter_failsafe"
POWERDOWN = "level_shifter_powerdown"
# VDDH-domain nodes of the cell, graded one by one through the supply fall.
FALL_NODES = ("vhi", "latb", "outb", "mid", "out")
# The power-down deck ramps 0 -> 5.5 V -> 0 at 1 V/us.
FALL_PEAK_V, FALL_START_S, FALL_END_S = 5.5, 5.5e-6, 11e-6
HV_LIMITS = {"gs": 5.5, "gd": 5.5, "ds": 11.0}
LV_LIMITS = dict.fromkeys(HV_LIMITS, 1.95)
MOS_LIMITS = {
    "nfet_g5v0d10v5": {**HV_LIMITS, "bs": (-5.5, 0.0)},
    "pfet_g5v0d10v5": {**HV_LIMITS, "bs": (0.0, 5.5)},
    "nfet_01v8": {**LV_LIMITS, "bs": (-1.95, 0.30)},
    "pfet_01v8": {**LV_LIMITS, "bs": (-0.10, 1.95)},
}
FLOATING = re.compile(
    r"singular matrix|floating node|no dc path|dc path to ground|undefined value|timestep too small",
    re.IGNORECASE,
)
RAMP_NAMES = {"1n": "step", "1u": "1us", "1m": "1ms", "10m": "10ms"}


def terminals(dut, instance, ports):
    """Map the model and D/G/S/B pins of the actual deck to saved node names."""
    devices = []
    for line in dut.lower().splitlines():
        fields = line.split()
        if not fields or not fields[0].startswith("x"):
            continue
        model_index = next(
            (i for i, token in enumerate(fields) if token.startswith("sky130_fd_pr__")), None
        )
        if model_index is None:
            raise ValueError(f"Unknown primitive on {fields[0]}")
        model = fields[model_index].removeprefix("sky130_fd_pr__")
        if model in {"res_xhigh_po", "cap_mim_m3_1"}:
            continue
        if model_index != 5 or model not in MOS_LIMITS:
            raise ValueError(f"No terminal rules for {fields[0]} {model}")
        drain, gate, source, body = (ports.get(pin, f"{instance}.{pin}") for pin in fields[1:5])
        devices.append((gd.Device(f"{instance}.{fields[0]}", gate, drain, source, body), model))
    if not devices:
        raise ValueError("Empty DUT device list")
    return devices


def low_domain(dut, instance, ports):
    """Nodes on the VDDL side: drains and sources of each PFET whose body is VDDL."""
    nodes = set()
    for line in dut.lower().splitlines():
        fields = line.split()
        if len(fields) > 5 and fields[5].startswith("sky130_fd_pr__pfet") and fields[4] == "vddl":
            nodes.update(ports.get(pin, f"{instance}.{pin}") for pin in (fields[1], fields[3]))
    return nodes


def instances(tb, dut):
    """Resolve every level_shifter instance from the frozen bench and DUT port lists."""
    ports = next(
        line.lower().split()[2:]
        for line in dut.splitlines()
        if line.lower().startswith(".subckt level_shifter ")
    )
    groups = []
    for line in tb.captured_netlist().decode().lower().splitlines():
        fields = line.split()
        if fields and fields[-1] == "level_shifter" and fields[0].startswith("x"):
            pins = dict(zip(ports, fields[1:-1], strict=True))
            groups.append((pins, terminals(dut, fields[0], pins), low_domain(dut, fields[0], pins)))
    if not groups:
        raise ValueError("No level shifter instances in the bench")
    return groups


def stress(t, v, groups, *, op=False):
    """Count failing terminal peaks and samples outside the instantaneous HV rails."""
    violations = exceptions = 0
    rail = 0
    for pins, group, low_nodes in groups:
        hv_nodes = set()
        devices = [dev for dev, _ in group]
        limits = {dev.name: MOS_LIMITS[model] for dev, model in group}
        # Only a difference physically wired across VDDL and ground tracks that
        # rail by construction. An independent IN pulse never qualifies.
        tracking = {
            (dev.name, term)
            for dev, model in group
            if model.endswith("_01v8")
            for term, a, b in dev.terminal_pairs()
            if term != "bs" and pins["vddl"] != "0" and {a, b} == {pins["vddl"], "0"}
        }
        for hit in gd.soa_check(t, v, devices, limits, operating_point=op):
            if (hit.device, hit.terminal) in tracking and hit.v_peak <= 1.98:
                exceptions += 1
            else:
                violations += 1
        for dev, model in group:
            if model.endswith("_g5v0d10v5"):
                hv_nodes.update((dev.drain, dev.source))
        hv_nodes -= {"0", pins["vddh"], pins["vddl"], *low_nodes}
        rail += sum(
            value < -0.2 or value > vh + 0.2
            for node in hv_nodes
            for value, vh in zip(v[node], v[pins["vddh"]])
        )
    return violations, exceptions, rail


def read_trace(path, op):
    """Read single-scale wrdata. Reject incomplete rows and invalid analyses."""
    with path.open() as f:
        header = f.readline().lower().split()
        names = [name[2:-1] if name.startswith("v(") else name for name in header[1:]]
        if not names or len(set(names)) != len(names):
            raise ValueError(f"{path.name}: missing or duplicate trace names")
        columns = [[] for _ in header]
        for row in f:
            fields = row.split()
            if len(fields) != len(columns):
                raise ValueError(f"{path.name}: incomplete trace row")
            for col, value in zip(columns, fields):
                col.append(float(value))
    t = columns[0]
    if (op and len(t) != 1) or (not op and (header[0] != "time" or len(t) < 2)):
        raise ValueError(f"{path.name}: unexpected analysis or sample count")
    v = dict(zip(names, columns[1:]))
    gd._validated(t, v, operating_point=op)
    v["0"] = [0.0] * len(t)
    return t, v


def exporting(tb, groups, directory):
    nodes = {
        pin for _, group, _ in groups for dev, _ in group for _, a, b in dev.terminal_pairs() for pin in (a, b)
    }
    # The rail checks read VDDH even when no MOS terminal connects to it.
    nodes |= {pins["vddh"] for pins, _, _ in groups}
    vectors = [f"v({node})" for node in sorted(nodes - {"0"})]
    currents = ["i(vh)", "i(vbias)"] if tb.experiment == FAILSAFE else ["i(vh)", "i(vl)", "i(vi)"]
    lines, exports = [], []
    ramp = RAMP_NAMES[tb.params["ls_rise"]] if tb.experiment == FAILSAFE else "logic"
    for line in tb.analyses:
        lines.append(line)
        kind = line.split()[0]
        if line.startswith("alterparam ls_rise="):
            ramp = RAMP_NAMES[line.split("=")[1]]
        if kind in ("tran", "op"):
            path = directory / f"{len(exports)}.dat"
            lines.append(f"wrdata {path.name} " + " ".join(vectors + currents))
            if kind == "op":
                lines.append("print " + " ".join(vectors))
            exports.append((path, kind == "op", ramp))
    return dataclasses.replace(tb, analyses=tuple(lines), measure={"export_done": "1"}), exports


def mean_current(t, waveform):
    charge = sum((a + b) * (t1 - t0) / 2 for a, b, t0, t1 in zip(waveform, waveform[1:], t, t[1:]))
    return abs(charge / (t[-1] - t[0]))


def powered(t, v, vddl, vddh):
    # One settled microsecond on each side of the falling edge at 6 us.
    high_t, hi = gd.crop(t, v, 4.9e-6, 5.9e-6)
    low_t, lo = gd.crop(t, v, 8.9e-6, 9.9e-6)
    if min(hi["in"]) < 0.99 * vddl or max(lo["in"]) > 0.01 * vddl:
        raise ValueError("IN did not reach both rails in the settled windows")
    values = gd.timing(t, v["in"], v["out"], vddl=vddl, vddh=vddh).summary()
    return {
        **values,
        "t_pd_skew_s": abs(values["t_pd_lh_s"] - values["t_pd_hl_s"]),
        "out_high_fraction": min(hi["out"]) / vddh,
        "out_low_v": max(lo["out"]),
        "outb_high_fraction": min(lo["outb"]) / vddh,
        "outb_low_v": max(hi["outb"]),
        "floating_out_peak_v": max(v["out_f"]),
        "vddl_v": vddl,
        "in_high_current_a": max(map(abs, hi["i(vi)"])),
        "i_vddh_static_a": max(mean_current(high_t, hi["i(vh)"]), mean_current(low_t, lo["i(vh)"])),
        "i_vddl_static_a": max(mean_current(high_t, hi["i(vl)"]), mean_current(low_t, lo["i(vl)"])),
    }


def power_down(t, v, groups):
    """SOA.3 margins on every sample of the VDDH fall, through its endpoint."""
    rail = v["vddh"]
    if (
        not math.isclose(max(rail), FALL_PEAK_V)
        or not math.isclose(t[-1], FALL_END_S)
        or abs(rail[-1]) > 1e-6
    ):
        raise ValueError("VDDH did not complete the intended fall")
    fall = [i for i, time in enumerate(t) if time >= FALL_START_S]
    out = {}
    under = -math.inf
    for pins, group, _ in groups:
        instance = group[0][0].name.split(".", 1)[0]
        for name in FALL_NODES:
            trace = v[pins.get(name, f"{instance}.{name}")]
            key = name + "_fall_over_v"
            out[key] = max(out.get(key, -math.inf), *(trace[i] - rail[i] for i in fall))
            under = max(under, *(-trace[i] for i in fall))
    out["fall_under_v"] = under
    return out


def evaluate(slug, exports, groups, vddl, vddh, log):
    out = {
        "floating_nodes": len(FLOATING.findall(log)),
        "soa_violations": 0,
        "soa_rail_tracking_exceptions": 0,
        "soa_rail_violations": 0,
    }
    for path, op, ramp in exports:
        t, v = read_trace(path, op)
        violations, exceptions, rail = stress(t, v, groups, op=op)
        out["soa_violations"] += violations
        out["soa_rail_tracking_exceptions"] += exceptions
        out["soa_rail_violations"] += rail
        if slug == LOGIC:
            try:
                out.update(powered(t, v, vddl, vddh))
            except ValueError as exc:
                if not (out["soa_violations"] or rail):
                    raise
                # An off-rail solution is the diagnosis; a missing edge is a symptom.
                raise ValueError(
                    f"off-rail solution ({out['soa_violations']} SOA, {rail} rail violations): {exc}"
                ) from exc
        elif slug == POWERDOWN:
            out.update(power_down(t, v, groups))
        else:
            target = vddh if ramp == "step" else 5.5
            if not math.isclose(v["vddh"][-1], target) or (not op and abs(v["vddh"][0]) > 1e-6):
                raise ValueError(f"{path.name}: VDDH did not reach the intended endpoints")
            key = "out_peak_" + ramp + "_v"
            out[key] = max(out.get(key, -math.inf), *(max(v[n]) for n in ("out", "out_f", "out_dc")))
            out["in_current_a"] = max(out.get("in_current_a", 0), max(map(abs, v["i(vbias)"])))
            if not op:
                out["i_vddh_absent_a"] = max(out.get("i_vddh_absent_a", 0), mean_current(t, v["i(vh)"]))
    return out


def supply_pair(point, cross_pairs):
    if cross_pairs:
        return {4.5: 1.98, 5.5: 1.62}[point.vdd]
    return gd.vddl_of(point)


def run(
    slug,
    corners=None,
    write=True,
    subset_reason="",
    nominal=False,
    cross_pairs=False,
    negative_control=False,
    supersedes="",
):
    tb = load(SIM_DIR / slug)
    if supersedes and not report.record_exists(tb.experiment_dir, supersedes):
        raise ValueError(f"Unknown superseded record: {supersedes}")
    if negative_control:
        if slug != FAILSAFE or corners or cross_pairs:
            raise ValueError("The NC-1 negative control runs at N0 in the fail-safe bench")
        nominal = True
    selected = resolve_corners(parse_corner_list(corners) if corners else tb.corners)
    points = build_grid(
        selected, tb.temperatures_c, supply_points(tb.nominal_supply_v, tb.supply_tolerance)
    )
    if slug == POWERDOWN:
        if corners or cross_pairs:
            raise ValueError("The power-down bench runs at its single point")
        points = build_grid([CORNERS["tt"]], [27], [FALL_PEAK_V])
        subset_reason = subset_reason or "Single point: 1 V/us VDDH fall at tt, 27 C"
    elif nominal or cross_pairs:
        if cross_pairs and slug != LOGIC:
            raise ValueError("Cross-supply pairs apply to the powered logic bench")
        points = build_grid([CORNERS["tt"]], [27], [4.5, 5.5] if cross_pairs else [5.0])
        subset_reason = subset_reason or (
            "Cross-supply pairs at tt, 27 C" if cross_pairs else "Nominal point N0"
        )
    # Two points covers the cross-supply pairs. Anything larger is a grid.
    if len(points) > 2 and not os.environ.get("RS_COMMIT"):
        raise ValueError(
            f"{len(points)} points is a grid: submit it to the batch fleet (see "
            "sim/level_shifter/README.md) or pass --nominal or --cross-pairs"
        )
    if write and set(points) != set(gd.p45_grid()) and not subset_reason.strip():
        raise ValueError("A recorded subset needs --subset-reason")
    pdk, spice = find_pdk(SIM_DIR), ngspice_version()
    pins = toolchain.load_pins(SIM_DIR)
    drifts = toolchain.check(pdk.version, spice, sys.version.split()[0], pins)
    if drifts:
        print(toolchain.format_drifts(drifts), file=sys.stderr)
        return 3
    dut = DUT_PATH.read_bytes()
    if negative_control:
        dut, count = re.subn(rb"(?im)^x(?:no|rout)[ \t][^\n]*(?:\n\+[^\n]*)*\n", b"", dut)
        if count != 2:
            raise ValueError("Expected both NC-1 output pull-down elements")
        tb = dataclasses.replace(
            tb, claim="NC-1 known-bad variant with No and Rout removed. FS.1 must fail."
        )
    dut_text = dut.decode()
    groups = instances(tb, dut_text)
    lib_sha = hashlib.sha256(pdk.model_lib.read_bytes()).hexdigest()
    started = dt.datetime.now(dt.timezone.utc)
    git = report.git_provenance(ROOT)
    if os.environ.get("RS_SYNTHETIC_HEAD") == "1":
        commit = os.environ["RS_COMMIT"]
        git.update(commit=commit, short=commit[:7], branch="batch archive")
    bundle = None
    record_id = "disposable"
    if write:
        record_id, bundle = report.reserve_record_id(ROOT, tb.experiment_dir, started, git)
    results = []
    scratch = tb.experiment_dir / "_build"
    scratch.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=scratch) as tmp:
        work = Path(tmp)
        freeze(tb, (bundle or work) / "frozen")
        for point in points:
            vddl = supply_pair(point, cross_pairs)
            point_tb = dataclasses.replace(tb, params={"ls_vddl": str(vddl)}) if slug == LOGIC else tb
            point_dir = work / point.corner_id
            deck_tb, exports = exporting(point_tb, groups, point_dir)
            result = run_point(
                deck_tb,
                pdk,
                point,
                point_dir,
                num_threads=1,
                log_dir=bundle,
                extra_subckts=lambda _: [dut_text],
            )
            if result.status == "ok":
                try:
                    derived = evaluate(slug, exports, groups, vddl, point.vdd, result.log_path.read_text())
                    if set(tb.measure) - derived.keys() or not all(
                        math.isfinite(v) for v in derived.values()
                    ):
                        raise ValueError("Incomplete derived measurements")
                    result.measurements = {key: derived[key] for key in tb.measure}
                except (ValueError, KeyError, OSError) as exc:
                    result.status, result.message = "failed", str(exc)
            if result.status == "ok" and bundle:
                path = bundle / (point.corner_id + ".json")
                path.write_text(json.dumps(result.measurements, indent=2, allow_nan=False) + "\n")
            if result.status != "ok" and not write:
                print(result.log_path.read_text()[-1600:], file=sys.stderr)
            print(point.corner_id, result.status, result.message, flush=True)
            results.append(result)
            for path, _, _ in exports:
                path.unlink(missing_ok=True)
    if lib_sha != hashlib.sha256(pdk.model_lib.read_bytes()).hexdigest():
        raise ValueError("Model library changed during the run")
    ext = dataclasses.replace(
        tb.evidence,
        extra={
            **tb.evidence.extra,
            "dut_sha256": hashlib.sha256(dut).hexdigest(),
            "Model library": pdk.model_lib_rel,
            "Model SHA-256": lib_sha,
            "Sections": ", ".join(sorted({s for p in points for s in p.corner.sections})),
            "SOURCES": pdk.version,
            "Seed": "not applicable (deterministic process sections)",
        },
    )
    record = report.build_record(
        tb,
        pdk,
        points,
        results,
        spice,
        ROOT,
        record_id,
        started.isoformat(),
        (dt.datetime.now(dt.timezone.utc) - started).total_seconds(),
        subset_reason=subset_reason,
        supersedes=supersedes,
        git=git,
        extensions=ext,
        toolchain=toolchain.summary(drifts, pins, allowed=False),
        evidence_dir=bundle,
    )
    if write:
        report.write_netlist_snapshot(tb, tb.experiment_dir, record_id)
        print(f"wrote {report.write_record(record, tb.experiment_dir)}")
        report.finalize_bundle(bundle)
    for failure in record["checks"]["failures"]:
        print("FAIL", failure["at"], report.describe_failure(failure), file=sys.stderr)
    print(record["status"])
    return 0 if record["status"] in ("pass", "characterized") else 1


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    p = parser.add_subparsers(dest="command", required=True).add_parser("run")
    p.add_argument("experiment", choices=(LOGIC, FAILSAFE, POWERDOWN))
    selection = p.add_mutually_exclusive_group()
    selection.add_argument("--corners")
    selection.add_argument("--nominal", action="store_true")
    selection.add_argument("--cross-pairs", action="store_true")
    p.add_argument("--no-write", action="store_true")
    p.add_argument(
        "--negative-control",
        action="store_true",
        help="remove the NC-1 output pull-down at N0 (expect failure)",
    )
    p.add_argument("--subset-reason", default="")
    p.add_argument("--supersedes", default="")
    args = parser.parse_args(argv)
    try:
        return run(
            args.experiment,
            args.corners,
            not args.no_write,
            args.subset_reason,
            args.nominal,
            args.cross_pairs,
            args.negative_control,
            args.supersedes,
        )
    except (NgspiceMissing, PdkNotFound, OSError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
