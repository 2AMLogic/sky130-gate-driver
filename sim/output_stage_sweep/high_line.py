"""Full-duration output-stage SOA.1 diagnostics for issue #34. Run from sim/ with
python3 -m output_stage_sweep.high_line --help. The grid readout supplements
the two specific P45 records below with peaks from their hash-verified traces.
"""

import argparse
import csv
import hashlib
import json
import re
from pathlib import Path

from harness import gate_driver as gd
from harness import output_stage as ost


RECORDS = {
    "output_stage": "20261226-091420-5c72c9b",
    "output_stage_forced": "20261226-095524-b3d754a",
}

# Rule used to write #27, independent of later changes to the live bench grader.
P45_SOA1_LIMITS = {"gs": 5.5, "gd": 5.5, "bs": 5.5, "ds": 11.0}
P45_SOA1_RULE = "magnitude (#27): peak abs VGS VGD VBS > 5.5 V or VDS > 11.0 V"
P45_SOA1_EVIDENCE = "- **SOA limits**: sky130_fd_pr__*_g5v0d10v5: VGS, VGD, VBS 5.5 V, VDS 11.0 V (SOA.1)"

# Exploratory DUT delta. D and S on ACT, gate on GNB, body on GND.
MCFF = ("MCFF", "GNB", "ACT", "ACT", "GND")
MCFF_CARD = (
    "XMCFF ACT GNB ACT GND sky130_fd_pr__nfet_g5v0d10v5 L=0.5 W=40 nf=1 "
    "ad=11.6 as=11.6 pd=80.58 ps=80.58 nrd=0.00725 nrs=0.00725 sa=0 sb=0 sd=0 mult=1 m=1"
)


def soa1_readout(bench, times, traces, extra=()):
    """Return the #27 SOA.1 count and peak details from one stress extraction.

    The details report the worst 5.5 V pair and the independent VDS maximum.
    """
    traces[ost.GND] = [0.0] * len(times)
    devices = [d for instance in ost.INSTANCES[bench] for d in ost.devices(bench, instance, extra)]
    stresses = gd.terminal_stresses(times, traces, devices)
    count = sum(s.v_peak > P45_SOA1_LIMITS[s.terminal] for s in stresses)
    peak = max((s for s in stresses if s.terminal != "ds"), key=lambda s: s.v_peak)
    device = next(d for d in devices if d.name == peak.device)
    a, b = next((a, b) for label, a, b in device.terminal_pairs() if label == peak.terminal)
    i = times.index(peak.t_peak)
    supply = traces["vddh"][i]
    excursion_node = max((a, b), key=lambda n: max(traces[n][i] - supply, -traces[n][i]))
    return count, {
        "peak_5v5_v": peak.v_peak, "device": peak.device, "terminal": peak.terminal,
        "time_s": peak.t_peak, "excursion_node": excursion_node,
        "node_a": a, "node_a_v": traces[a][i],
        "node_b": b, "node_b_v": traces[b][i],
        "max_abs_vds_v": max(s.v_peak for s in stresses if s.terminal == "ds"),
    }


def probe(bench, work, feedforward):
    """Run one reference or experimental DUT at tt, 27 C, 5.50 V."""
    tb = ost.load(ost.SIM_DIR / bench)
    pdk = ost.pin_pdk(ost.find_pdk(ost.SIM_DIR))
    pre = ost.cli._toolchain_preflight(pdk, False, sim_dir=ost.SIM_DIR)
    if isinstance(pre, int):
        raise SystemExit(pre)
    dut, _ = ost.read_dut()
    extra = ()
    if feedforward:
        if dut.count(b"\n.ends\n") != 1:
            raise ValueError("expected one output_stage subcircuit")
        dut = dut.replace(b"\n.ends\n", f"\n{MCFF_CARD}\n.ends\n".encode())
        extra = (MCFF,)
    point, = ost.build_grid(ost.resolve_corners(["tt"]), [27.0], [5.5])
    work.mkdir(parents=True, exist_ok=False)
    (work / "traces").mkdir()
    exporting, _ = ost.exporting(tb, "traces")
    result = ost.run_point(exporting, pdk, point, work, num_threads=1, extra_subckts=ost.dut_lines_from(dut))
    if result.status != "ok":
        raise ValueError(f"{result.status}: {result.message} (see {result.log_path})")
    trace = work / ost.TRACE
    digest = hashlib.sha256(trace.read_bytes()).hexdigest()
    times, traces = ost.read_wrdata(trace, expected_sha256=digest)
    measured = ost.evaluate_traces(bench, times, traces, point.vdd, extra)
    misses = int(measured["soa_violations"])
    _, peak = soa1_readout(bench, times, traces, extra)
    print(json.dumps({
        "soa1": "miss" if misses else "pass",
        "bench": bench, "point": point.corner_id, "variant": "MCFF" if extra else "reference",
        "ngspice": pre[0], "pdk": pdk.version, "dut_sha256": hashlib.sha256(dut).hexdigest(),
        "trace_sha256": digest,
        "measurements": measured, "peak": peak,
    }, indent=2))
    return int(misses != 0)


def high_line_points():
    return [point.corner_id for point in gd.p45_grid() if point.vdd == 5.5]


def render(bench, work):
    """Replay just the 15 archived high-line decks through the batch fleet."""
    source = ost.SIM_DIR / bench / "corners" / RECORDS[bench]
    work.mkdir(parents=True, exist_ok=False)
    decks = []
    timeout, _ = ost.FLEET[bench]
    for unit in high_line_points():
        filename = f"{unit}.spice"
        (work / filename).write_bytes((source / filename).read_bytes())
        decks.append({"id": unit, "deck": filename, "outputs": [ost.TRACE], "timeout_s": timeout})
    request = {
        "backend": "batch", "models": {"pdk": "sky130A"}, "decks": decks,
        "batch": {"capacity_wait_s": 600}, "options": {"max_workers": 2},
    }
    (work / "request.json").write_text(json.dumps(request, indent=2) + "\n")


def collect(bench, out, destination, source_record=None):
    """Append a peak table derived from the exact traces of a graded P45 record."""
    source_record = source_record or ost.SIM_DIR / bench / "records" / f"{RECORDS[bench]}.md"
    source = source_record.stem
    record = source_record.read_text()
    lines = record.splitlines()
    if f"**Experiment**: {bench}" not in lines:
        raise ValueError(f"{source}: expected a {bench} record")
    if f"- **DUT sha256**: {ost.read_dut()[1]}" not in lines:
        raise ValueError(f"{source}: use the recorded DUT and its terminal mapping for this readout")
    soa_rules = [line.partition(";")[0] for line in lines if line.startswith("- **SOA limits**:")]
    if soa_rules != [P45_SOA1_EVIDENCE]:
        raise ValueError(f"{source}: expected the P45 magnitude-based SOA.1 rule in the SOA limits evidence")
    rows = []
    for point in high_line_points():
        pattern = rf"^- `{re.escape(point)}` ok: .*?\bsoa_violations=(\d+)(?=\s).*?\[trace sha256 ([a-f0-9]{{64}})\]$"
        matches = re.findall(pattern, record, re.MULTILINE)
        if len(matches) != 1:
            raise ValueError(f"{source}: expected one measured count and trace digest for {point}")
        count_text, digest = matches[0]
        recorded_count = int(count_text)
        trace = out / point / ost.TRACE
        times, traces = ost.read_wrdata(trace, expected_sha256=digest)
        count, peak = soa1_readout(bench, times, traces)
        if count != recorded_count:
            raise ValueError(f"{source}: {point}: SOA.1 count differs (recorded {recorded_count}, measured {count})")
        rows.append({
            "record": source, "point": point, "soa1": "miss" if count else "pass", "soa1_readings": count,
            "grading_rule": P45_SOA1_RULE,
            **peak, "trace_sha256": digest,
        })
    with destination.open("x", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=rows[0], lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    probe_cmd = sub.add_parser("probe", help="measure one full-duration HH bench")
    probe_cmd.add_argument("bench", choices=RECORDS)
    probe_cmd.add_argument("work", type=Path, help="new scratch directory")
    probe_cmd.add_argument("--feedforward", action="store_true", help="add the experimental MCFF")
    render_cmd = sub.add_parser("render", help="prepare the 15 original high-line decks for batch")
    render_cmd.add_argument("bench", choices=RECORDS)
    render_cmd.add_argument("work", type=Path, help="new batch directory")
    collect_cmd = sub.add_parser("collect", help="supplement a P45 record from its verified traces")
    collect_cmd.add_argument("bench", choices=RECORDS)
    collect_cmd.add_argument("out", type=Path, help="fleet output directory containing the unit directories")
    collect_cmd.add_argument("destination", type=Path, help="new evidence CSV")
    collect_cmd.add_argument("--source-record", type=Path, help="use a P45 record for this DUT with the #27 SOA.1 rule")
    args = parser.parse_args()
    try:
        if args.command == "probe":
            return probe(args.bench, args.work, args.feedforward)
        elif args.command == "render":
            render(args.bench, args.work)
        else:
            collect(args.bench, args.out, args.destination, args.source_record)
    except (OSError, ValueError) as exc:
        parser.exit(1, f"{parser.prog}: {exc}\n")


if __name__ == "__main__":
    raise SystemExit(main())
