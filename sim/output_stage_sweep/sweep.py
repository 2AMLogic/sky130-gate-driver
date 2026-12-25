"""Sizing sweep of the GNB overshoot (issue #26): render decks, then tabulate.

Run from ``sim/``::

    python3 output_stage_sweep/sweep.py render <dir>
    klt sim <dir>/request.json --wait-for-capacity 600 -o <dir>/out --report-out <dir>/report.json
    python3 output_stage_sweep/sweep.py tabulate <dir> <table.csv>

``render`` writes one deck per (design point, VDDH) from the committed DUT with
the named parts resized or added. ``tabulate`` reads the exported traces back
through :mod:`harness.output_stage`, so every column uses the same extractors as
the recorded bench. The stimulus is the ``output_stage`` bench's with the quiet
time between edges cut from microseconds to about 100 ns; this table is a
design-exploration comparison, not a spec record.
"""

from __future__ import annotations

import csv
import hashlib
import json
import re
import sys
from pathlib import Path

SWEEP_DIR = Path(__file__).resolve().parent
SIM_DIR = SWEEP_DIR.parent
sys.path.insert(0, str(SIM_DIR))

from harness import gate_driver as gd  # noqa: E402
from harness import output_stage as ost  # noqa: E402
from harness.corners import build_grid, resolve_corners  # noqa: E402
from harness.pdk import find_pdk  # noqa: E402
from harness.runner import compose_deck  # noqa: E402
from harness.testbench import load  # noqa: E402

SLUG = "output_stage"
SUPPLIES = (5.5, 5.0)
#: Longest edge ramp :func:`compressed` carries over unscaled.
MAX_RAMP_NS = 10
#: CSV columns; a failed unit fills only the first two and ``worst_at``.
FIELDS = (
    "point", "vddh_v", "worst_v", "worst_at", "worst_node", "over_5v5_count",
    "soa1_violations", "soa3_violations", "gnb_peak_v", "t_pd_ns", "t_r_ns",
    "t_f_ns", "t_pd_mismatch_ns", "dt_min_ns", "q_st_max_pc", "node_excess_mv",
)
#: The design the sweep started from; pinned so the table stays reproducible
#: after the schematic changes.
BASE_WIDTHS = {"MPX": 3.0, "MPP1": 8.0, "MPP2": 320.0, "MNX": 10.0}

#: point id -> (width overrides, GNB capacitor or None as (rail, width um))
POINTS: dict[str, tuple[dict[str, float], tuple[str, float] | None]] = {}


def _point(name, widths=None, cap=None):
    POINTS[name] = (widths or {}, cap)


_point("base")
for w in (1.5, 2, 4.5, 6, 10, 20, 40):
    _point(f"mpx{w:g}", {"MPX": w})
for p1, p2 in ((8, 240), (8, 160), (8, 80), (8, 40), (4, 320), (16, 320), (12, 240), (16, 160), (24, 80)):
    _point(f"p1_{p1}_p2_{p2}", {"MPP1": p1, "MPP2": p2})
for w in (10, 40, 160):
    _point(f"cvddh{w}", cap=("VDDH", w))
    _point(f"cgnd{w}", cap=("GND", w))
for x in (6, 10, 20):
    for p1, p2 in ((8, 160), (16, 160), (8, 80)):
        _point(f"mpx{x}_p1_{p1}_p2_{p2}", {"MPX": x, "MPP1": p1, "MPP2": p2})
    _point(f"mpx{x}_cvddh40", {"MPX": x}, ("VDDH", 40))
for x, mnx in ((6, 20), (10, 30)):
    _point(f"mpx{x}_mnx{mnx}", {"MPX": x, "MNX": mnx})


def set_width(dut: str, ref: str, width: float) -> str:
    """The netlist with one nf=1 card resized, diffusion terms following W."""
    geometry = (
        f"W={width:.15g} nf=1 ad={0.29 * width:.15g} as={0.29 * width:.15g} "
        f"pd={2 * (width + 0.29):.15g} ps={2 * (width + 0.29):.15g} "
        f"nrd={0.29 / width:.15g} nrs={0.29 / width:.15g}"
    )
    out, count = re.subn(rf"(?m)^(X{ref} .*?L=0\.5 )W=.*?(?= sa=)", rf"\g<1>{geometry}", dut)
    if count != 1:
        raise ValueError(f"{ref}: expected one netlist card, found {count}")
    return out


def cap_card(rail: str, width: float) -> str:
    """A MOS capacitor from GNB to ``rail``: D, S and B tied to the rail."""
    model = "pfet" if rail == "VDDH" else "nfet"
    card = (
        f"XMCGNB {rail} GNB {rail} {rail} sky130_fd_pr__{model}_g5v0d10v5 L=0.5 W=1 nf=1 "
        "ad=1 as=1 pd=1 ps=1 nrd=1 nrs=1 sa=0 sb=0 sd=0 mult=1 m=1"
    )
    return set_width(card, "MCGNB", width)


def variant(dut: str, name: str) -> str:
    widths, cap = POINTS[name]
    for ref, width in {**BASE_WIDTHS, **widths}.items():
        dut = set_width(dut, ref, width)
    # Drop any capacitor already in the committed DUT, then add this point's.
    dut = re.sub(r"(?m)^XMCGNB .*\n", "", dut)
    if cap:
        head, end, tail = dut.rpartition("\n.ends")
        dut = head + "\n" + cap_card(*cap) + end + tail
    return dut


def compressed(fragment: str) -> str:
    """The bench fragment with its PWL times mapped to 40 ns per microsecond.

    Each time must be a point of the 0.5 us grid plus a ramp of at most
    ``MAX_RAMP_NS``, and the mapped times of each PWL must stay strictly
    increasing. Anything else raises: ngspice accepts a distorted or
    non-monotonic PWL silently.
    """

    def pwl(line):
        mapped = []

        def time(match):
            value = float(match.group(1))
            whole = round(value * 2) / 2
            ramp_ns = round((value - whole) * 1000, 6)
            if not 0 <= ramp_ns <= MAX_RAMP_NS:
                raise ValueError(f"PWL time {match.group(0)} is off the 0.5 us grid: {line}")
            mapped.append(whole * 40 + ramp_ns)
            return f"{mapped[-1]:g}n"

        out = re.sub(r"(?<![\w.{])(\d+(?:\.\d+)?)u(?![\w])", time, line)
        if any(b <= a for a, b in zip(mapped, mapped[1:])):
            raise ValueError(f"compressed PWL times are not strictly increasing: {line}")
        return out

    return "\n".join(pwl(line) if "PWL(" in line else line for line in fragment.splitlines())


def render(out: Path) -> None:
    out.mkdir(parents=True, exist_ok=True)
    tb = load(SIM_DIR / SLUG)
    pdk = find_pdk(SIM_DIR)
    fragment = compressed(tb.include_path.read_text())
    tb_short = tb.__class__(**{
        **tb.__dict__,
        "analyses": tuple("tran 0.2n 880n 0 0.2n" if a.startswith("tran ") else a for a in tb.analyses),
    })
    exporting, _ = ost.exporting(tb_short, "traces")
    dut = ost.read_dut()[0].decode()
    decks = []
    for supply in SUPPLIES:
        point = build_grid(resolve_corners(["tt"]), [27.0], [supply])[0]
        for name in POINTS:
            unit = f"{name}__{supply:.2f}v"
            text = compose_deck(
                exporting, pdk, point, num_threads=1,
                extra_subckts=ost.dut_lines_from(variant(dut, name).encode()),
            )
            text = text.replace(str(pdk.path), f"$PDK_ROOT/{pdk.variant}")
            text = re.sub(r'(?m)^\.include ".*output_stage_tb\.spice"$', lambda _: fragment, text)
            (out / f"{unit}.spice").write_text(text)
            decks.append({"id": unit, "deck": f"{unit}.spice", "outputs": ["traces/0.dat"],
                          "timeout_s": 45})
    request = {"backend": "batch", "models": {"pdk": pdk.variant}, "decks": decks,
               "batch": {"capacity_wait_s": 600}, "options": {"max_workers": 8}}
    (out / "request.json").write_text(json.dumps(request, indent=2) + "\n")
    print(f"{len(decks)} decks in {out}")


def measure(traces_dir: Path, name: str, supply: float) -> dict:
    cap = POINTS[name][1]
    saved = ost.TRANSISTORS
    if cap:
        ost.TRANSISTORS = saved + (("MCGNB", "GNB", cap[0], cap[0], cap[0]),)
    try:
        m = ost.evaluate(SLUG, traces_dir, supply)
        t, traces = ost.read_wrdata(traces_dir / "0.dat")
        traces[ost.GND] = [0.0] * len(t)
        table = [d for instance in ost.INSTANCES[SLUG] for d in ost.devices(SLUG, instance)]
    finally:
        ost.TRANSISTORS = saved

    # Peak magnitude of each 5.5 V reading (VDS has its own 11 V limit).
    pairs = {(d.name, label): (a, b) for d in table for label, a, b in d.terminal_pairs()}
    stresses = [s for s in gd.terminal_stresses(t, traces, table) if s.terminal != "ds"]
    worst = max(stresses, key=lambda s: s.v_peak)

    def outside(node: str) -> float:
        rail = 0.0 if node == ost.GND else supply
        k = min(range(len(t)), key=lambda i: abs(t[i] - worst.t_peak))
        v = traces[node][k]
        return max(v - supply, -v, 0.0) if node not in (ost.GND, "vddh") else abs(v - rail)

    a, b = pairs[(worst.device, worst.terminal)]
    node = max((a, b), key=outside)
    over: dict[str, float] = {}
    for trace_name, values in traces.items():
        if "." in trace_name and not trace_name.startswith("@"):
            short = trace_name.split(".")[1].upper()
        elif trace_name.startswith("out"):
            short = "OUT"
        else:
            continue
        excess = max(max(values) - supply, -min(values))
        over[short] = max(over.get(short, 0.0), excess)
    gnb = max(max(traces[f"{i}.gnb"]) for i in ost.INSTANCES[SLUG])
    return {
        "point": name,
        "vddh_v": f"{supply:.2f}",
        "worst_v": f"{worst.v_peak:.4f}",
        "worst_at": f"{worst.device} V_{worst.terminal}",
        "worst_node": node.split(".")[-1].upper(),
        "over_5v5_count": sum(s.v_peak > 5.5 for s in stresses),
        "soa1_violations": int(m["soa_violations"]),
        "soa3_violations": int(m["soa_rail_violations"]),
        "gnb_peak_v": f"{gnb:.4f}",
        "t_pd_ns": f"{m['t_pd_s'] * 1e9:.3f}",
        "t_r_ns": f"{m['t_r_s'] * 1e9:.3f}",
        "t_f_ns": f"{m['t_f_s'] * 1e9:.3f}",
        "t_pd_mismatch_ns": f"{m['t_pd_mismatch_s'] * 1e9:.3f}",
        "dt_min_ns": f"{m['t_dt_min_s'] * 1e9:.3f}",
        "q_st_max_pc": f"{max(m['q_st_lh_c'], m['q_st_hl_c']) * 1e12:.5f}",
        # Node excursions beyond the rails, mV, largest first (SOA.1 listing).
        "node_excess_mv": " ".join(
            f"{k}:{v * 1e3:.0f}" for k, v in sorted(over.items(), key=lambda kv: -kv[1]) if v >= 0.001
        ),
    }


def tabulate(out: Path, table: Path) -> None:
    rows = []
    for supply in SUPPLIES:
        for name in POINTS:
            unit = out / "out" / f"{name}__{supply:.2f}v"
            try:
                rows.append(measure(unit / "traces", name, supply))
            except (OSError, ValueError, KeyError) as exc:
                rows.append({"point": name, "vddh_v": f"{supply:.2f}", "worst_at": f"FAILED: {exc}"})
    with table.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=FIELDS, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    print(f"wrote {table}: {len(rows)} rows, DUT sha256 {hashlib.sha256(ost.DUT_PATH.read_bytes()).hexdigest()}")


if __name__ == "__main__":
    command, *args = sys.argv[1:]
    if command == "render":
        render(Path(args[0]).resolve())
    else:
        tabulate(Path(args[0]).resolve(), Path(args[1]))
