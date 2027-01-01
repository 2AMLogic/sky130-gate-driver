# sim

Testbenches and PVT corner results (ngspice). `harness/` carries the generic
sim-harness-core scaffold (see `harness/README.md`) plus `gate_driver.py`, the
block's measurement layer on top of it; `tests/` is the hermetic suite that
proves those measurements read a waveform correctly.

The [level-shifter benches](level_shifter/README.md) exercise the level-shifter
schematic as a standalone component, and the output-stage component records are
listed below. The measurement machinery comes with a proof that it is right: an
extractor that mis-reads a trace would turn every later record into a confident
wrong number, so the extractors are proven first, on synthetic waveforms with
analytically known answers.

| Path | What it is |
|---|---|
| `harness/` | Generic sim-harness-core: PDK discovery, the five-corner sweep, deck composition, append-only evidence records (`harness/README.md`). |
| `harness/gate_driver.py` | Block-specific measurements on top of the core: timing, peak current, `R_ON`, UVLO thresholds, shoot-through charge, terminal SOA, and the grid-P45 helper. Stdlib only; imports the core's `corners` and never restates it. |
| `tests/` | Hermetic `unittest` suites on synthetic waveforms. No ngspice, no PDK, no `klt`. |
| `harness/output_stage.py` | Output-stage component bench driver (issue #6): inlines the DUT netlist, exports traces, and derives DT.1 dead time (`gate_dead_time`), ST.1 shoot-through charge, timing, hold-low, forced-output drive and terminal SOA from them with the `gate_driver` extractors. Its `render` / `collect` pair records the three benches over grid P45 through `klt sim` (issue #27), grading every point against the every-point column of the spec and N0 against the N0 column. |
| `harness/level_shifter.py` | Level-shifter component bench driver (issue #4): composes the deck with the exported netlist and grades levels, FS.1/FS.2 and terminal SOA. |
| `level_shifter/`, `level_shifter_failsafe/`, `level_shifter_powerdown/` | the level-shifter benches and their append-only `records/` (`level_shifter/README.md`). |
| `output_stage/`, `output_stage_forced/`, `output_stage_nc3/` | the output-stage benches (manifest, fragment) and their append-only `records/`: single-point records and, each, one 45-point record of the full-duration bench; `design/output_stage.md` reads them. |
| `output_stage_sweep/` | the `GNB` sizing sweep (issue #26): `sweep.py` renders decks for a grid of design points and tabulates the fleet's traces through the same extractors; `results/` holds the committed tables and `klt sim` reports; `README.md` is the result. Those tables are exploratory comparisons. The [full-duration high-line record](output_stage_sweep/records/20261229-3829014-high-line.md) compares the reference with one feedforward capacitor at `tt`, 27 °C, 5.50 V (#34). The [high-line peak record](output_stage_sweep/records/20261229-eefc0fd-high-line-peaks.md) gives the reference circuit's worst voltage and node at all 15 high-line points (#34). |
| `harness/uvlo.py` | UVLO-supervisor component bench driver (issue #5). Inlines the UVLO DUT with the output stage as its load and derives thresholds, hold-low, low-line, quiescent-current, PNP validity and SOA measurements from exported traces. Runs one point locally (`run`) or the grid on the batch fleet (`grid`). |
| `uvlo/`, `uvlo_deadstart/` | The UVLO ramp and dead-start (UVL.8) benches, with manifests, fragments and append-only `records/`. Each grid evidence bundle includes the fleet report, decks and logs. See `design/uvlo.md`. |

## Running the hermetic checks

From the repository root, with nothing but `python3`:

```
python3 -m unittest discover -s sim/tests -v
python3 scripts/reuse-check.py
```

These are exactly the two commands `.github/workflows/ci.yml` runs on every
pull request, merge-queue trial merge and push to `main`. The first is the
extractor suite with its planted-fault negative controls. The second checks
that `gate_driver.py` still reuses the core's `corners` module and its
45-point grid rather than a copy, and that `layout/toolchain.json` is a
well-formed pin: valid JSON with no key declared twice, a non-empty list of
`klt` command names, a full 40-hex commit that the install URL is pinned to
(never a branch or a short sha), and a non-empty `klayout` package floor. It
validates the shape of the pin; it installs nothing.

Running the harness itself (`python3 -m harness.cli ...` from `sim/`) needs a
PDK; see `harness/README.md`.

From `sim/`, run `python3 -m harness.output_stage run output_stage --no-write`
to check the N0 point (tt, 27 °C, 5.00 V). To record the same run, replace
`--no-write` with `--subset-reason "N0 component characterization"`.
`--corners`, `--temps` and `--supplies` each accept one local override.
Submit multi-point grids with `klt sim --wait-for-capacity 600`. Both local
modes evaluate the manifest limits and exit with status 1 for a failed check.

To record an output-stage bench over all 45 points, render its decks, submit
them to the batch fleet and collect the run into one append-only record. The decks are
the full-duration bench, unchanged, so a grid point reads as the single-point
record of the same netlist; the derived rows come back from the traces the
fleet returns, through the same `evaluate`:

```
python3 -m harness.output_stage render output_stage output_stage/_build/grid
klt sim output_stage/_build/grid/request.json --wait-for-capacity 600 \
    --require-pdk-match -o output_stage/_build/grid/out \
    --report-out output_stage/_build/grid/report.json
python3 -m harness.output_stage collect output_stage output_stage/_build/grid
```

`collect` refuses a bench that changed since `render`, a deck whose SHA-256
is not the one the report says ran, and a worker on another PDK revision.
Every requested point gets a result; a unit that did not run, did not pass or
did not export its trace is a failed point in an error record, never dropped.
The record grades every point against the every-point column of the spec and
N0 against the N0 column; the manifests themselves carry the N0 column only.

For the UVLO benches, `python3 -m harness.uvlo run uvlo --no-write` checks
a single point and `python3 -m harness.uvlo grid uvlo` records the full
matrix. The grid command composes one portable deck per point and submits
them in a single `klt sim` request with a 600 s capacity wait and the PDK
revision gate. Add `--dry-run` to stage and validate the decks before
submission. Use `uvlo_deadstart` for the dead-start bench.

## Waveform input contract

Every extractor in `gate_driver.py` takes one time axis and the traces sampled
on it. A trace is a sequence of real numbers, one per sample: **time in
seconds, voltages in volts, currents in amperes**. A trace is refused, with an
error naming the trace and the sample, if it has fewer than two samples, if
any trace differs in length from the time axis, if any sample is not a finite
real number (`nan`, `inf`, a boolean), or if time is not strictly increasing.

A trace that runs but does not contain what the measurement needs is refused
too, never patched: an output edge that never starts or never completes, or a
driver that never releases on a UVLO ramp, is a `MissingCrossingError`. A
missing crossing is never skipped, extrapolated or replaced by a default.

Crossings are located between two samples and interpolated linearly, so a
piecewise-linear trace is measured exactly. Supply levels are supplied per
trace (`vddl`, `vddh`) and are the levels *that trace* ran at; a nominal
constant is never assumed.

`crop(t, traces, t_start, t_stop)` cuts a window out of a trace pair and adds
interpolated samples at both bounds, for per-edge quantities and for interval
checks.

## Conventions and measurements

**Current sign.** `i_out` (through the load or the source holding OUT) is
**positive when the driver sources** current into the load and **negative when
it sinks**. A bench whose current probe is wired the other way round reports a
source peak of zero or less and fails its bound.

`i_pullup` and `i_pulldown`, the output devices' own currents, are each
**positive when conducting the way the device is meant to**: the pull-up from
`VDDH` toward OUT, the pull-down from OUT toward `GND`.

| Quantity | Function | Definition |
|---|---|---|
| `t_pdLH`, `t_pdHL` | `timing` | IN crossing 50 % of `VDDL` to OUT crossing 50 % of `VDDH`, each input edge paired with the output edge of the same direction |
| `t_r`, `t_f` | `timing` | OUT between 10 % and 90 % of `VDDH`, per edge (spec TIM.1–3 read them into `C_LOAD` = 1.0 nF) |
| Peak source / sink current | `peak_currents` | `max(i_out)` and `-min(i_out)`, as amplitudes (spec DRV.2–3, with OUT forced) |
| `R_ON` pull-up | `pullup_resistance` | `(VDDH - V_OUT) / I_OUT`, OUT forced, IN high; the current must be sourcing |
| `R_ON` pull-down | `pulldown_resistance` | `V_OUT / (-I_OUT)`, OUT forced, IN low; the current must be sinking |
| `Q_ST` | `shoot_through_charge` | integral of `max(0, min(i_pullup, i_pulldown)) dt`: the charge through both output devices at once, per edge window |
| `V_UVLO` rising / falling | `uvlo_thresholds` | the `VDDH` at which OUT first exceeds, and drops back below, 0.5 V on a commanded-on rise-then-fall ramp |
| `V_HYS` | `UvloThresholds.hysteresis_v` | rising threshold minus falling threshold |
| Peak `OUT` | `hold_low_check` | the maximum over the full supplied interval, transients included. The UVLO benches include the interpolated clamp boundaries and check each transition per spec §5. |

A wrong-signed current into an on-resistance is an error, not a large
resistance: it means the input is on the wrong side or the probe is reversed.

**Shoot-through needs the device currents.** The load current alone cannot
show crowbar charge: with both output devices on equally the net output
current is zero while the crowbar charge is not. The extractor integrates the
*simultaneous* conduction of the two device currents.

## Checks

Plain bounds (a delay under a maximum, a current over a minimum) are the
generic evaluator's job: `report.evaluate_checks` over a `PointResult`, and
`Timing.summary()`, `PeakCurrent.as_dict()` and `UvloThresholds.as_dict()`
produce exactly that shape. Two checks are relations instead and live in
`gate_driver.py`:

- `operating_supply_gate` -- the UVLO rising threshold must sit **strictly
  below** the minimum operating `VDDH`. At or above it the block stays locked
  out at a legal supply, the cold-corner trap this block exists to avoid. The
  low line defaults to the lowest point of the harness's own supply grid.
- `soa_check` checks each device's peak `|V_GS|`, `|V_GD|` and `|V_DS|`
  against separate magnitude limits. When given a body node, it checks both
  signed `V_BS` extrema against the device's inclusive `(min_v, max_v)`
  tuple. The caller supplies every terminal's limit for every device.

No spec bound is built into the module. The limits the tests use are fixture
values, and the block's own bounds are whatever `spec/target-spec.md` says
once it is ratified; a caller passes them in.

## Grid P45

`gate_driver.p45_grid()` is the 45-point verification grid -- process {`tt`,
`ff`, `ss`, `fs`, `sf`} x temperature {-40, 27, 125} degC x `VDDH`
{4.50, 5.00, 5.50} V -- built by the core's own `corners.build_grid`, with
unique per-point ids. `VDDL` is not a grid axis: it rides with `VDDH`
(`gate_driver.vddl_of`), at 1.62 / 1.80 / 1.98 V.

## What the hermetic suite proves

`tests/test_gate_driver.py` checks every extractor against hand-computed
values, in both polarities and at every supply point, and checks that each
planted fault is rejected:

| Planted fault | Rejected by |
|---|---|
| UVLO rising threshold at 4.55 V, or at 4.50 V exactly | `operating_supply_gate` |
| 1.2 V power-up glitch on a trace that settles low | `hold_low_check` (0.2 V bound) |
| Shoot-through overlap of 0.3 nC | the 0.25 nC bound, through `report.evaluate_checks` |
| Gate overshoot to `|V_GS|` = 5.7 V; a 10 V drain kick | `soa_check`, naming the device and terminal |
| Forward body bias within the old magnitude limit | `soa_check`, using signed `V_BS` |
| Output edge that never starts, or is cut off before 90 % | `timing` (`MissingCrossingError`) |
| Ramp that never releases the output | `uvlo_thresholds` (`MissingCrossingError`) |
| Non-finite sample, ragged traces, non-monotonic time | every extractor (`TraceError`) |

Each negative test also shows what a lazy checker would have done -- read the
settled value, time against a nominal rail, take one rating for every
terminal -- and that the extractor does not.

`tests/test_offline_checks.py` does the same for `scripts/reuse-check.py` and
pins that the CI workflow runs both commands on all three events.
