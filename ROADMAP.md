# Roadmap

`sky130-gate-driver` is an open-source canary block: a single-channel low-side
5 V CMOS gate driver on the sky130 open PDK that turns a 1.8 V logic input into
a 5 V gate-drive swing into a nanofarad-class load, and holds its output low
whenever a supply is unusable ([`README.md`](README.md),
[`spec/target-spec.md`](spec/target-spec.md) §1). It is driving toward an
integrated transistor-level driver (level shifter, UVLO supervisor,
break-before-make output stage). The schematic milestone calls for append-only
records of the driver's electrical performance across the 45-point PVT grid
and under mismatch ([#3](https://github.com/2AMLogic/sky130-gate-driver/issues/3)).
The driver must turn on at the cold low-line corner (`VDDH` = 4.50 V, −40 °C)
without a UVLO lockout (spec §5, row UVL.4). Under the friction protocol, file
gaps in `klayout-tools` in its tracker, describing the tool behaviour in
general terms. Report other tooling problems to the owner of the affected
tool or service, as with the fleet batch-capacity issue below
([`CLAUDE.md`](CLAUDE.md)).

Status as of 2026-12-26 (`main` at `1d35c77`), with the SOA.1 disposition
updated 2026-12-29. This file orders the work; it is not evidence and sets no limit. The evidence of record is the append-only
records under [`sim/`](sim/README.md), the limits are the rows of
[`spec/target-spec.md`](spec/target-spec.md) and the decisions are in
[`spec/decision-records/`](spec/README.md). `WORK_PLAN.md` is a generated
snapshot of the tracker, not direction.

## Where it stands

Done and on `main`:

- **Target spec, drafted and not ratified.** `spec/target-spec.md`, DR-0001 and
  DR-0002 all carry `Status: proposed` ([`spec/README.md`](spec/README.md));
  until a ratifying pull request merges, every row is a design target and no
  number in it is a limit anyone may cite (#1, #17).
- **Measurement harness and CI.** Hermetic extractors for timing, peak current,
  `R_ON`, UVLO thresholds, shoot-through charge and terminal SOA, with
  planted-fault negative controls, run on every pull request
  ([`sim/README.md`](sim/README.md), #2).
- **Output stage, recorded over grid P45.** The break-before-make pre-driver
  and push-pull output stage is drawn, netlisted and recorded at N0 (`tt`,
  27 °C, 5.00 V), where it meets every target and N0 stretch value it was
  measured against, and the NC-3 known-bad variant fails as it must
  ([`design/output_stage.md`](design/output_stage.md), #6). Its three
  component benches are recorded at all 45 points as component evidence
  against the proposed limits, every point against the every-point column and
  N0 against the N0 column (#27); the N0-to-worst ratios of the timing rows
  are input to spec §7 item 3.
- **SOA.1 misses at all 15 high-line points.** At 5.50 V each point has
  111 above-limit terminal pairs on the timing bench and 119 on forced
  output. At `tt`, 27 °C, one feedforward capacitor reduced the gate peaks
  to 5.6210 and 5.6376 V. Both still exceed 5.5 V, and #34 retains the
  schematic. Over the 15 points the worst peak is `VGD` on `MNX` (`GNB`) at
  `ff`, 125 °C: 5.6411 V timing and 5.6638 V forced output
  ([peak record](sim/output_stage_sweep/records/20261229-eefc0fd-high-line-peaks.md)).
  DR-0004 proposes keeping SOA.1 at high line. [Design attempt](design/output_stage.md#the-hh-point-a-recorded-miss-against-soa1) · [Proposed DR-0004](spec/decision-records/DR-0004-soa1-high-line.md)

Not on `main`: the level shifter, the UVLO supervisor, the integrated driver,
its 45-point grid record, any mismatch Monte Carlo record, any layout. The
README's `Design stage` field reads `spec` and its area field `not yet
measured`.

## Now

- **Level shifter** ([#4](https://github.com/2AMLogic/sky130-gate-driver/issues/4),
  `loom:important`; PR #12). Fail-safe 1.8 V to 5 V shifter with the
  `VDDL`-absent behaviour proven in isolation (FS.1, FS.2). Nominal design and
  bench are repaired; the two P45 matrices and the powered cross-supply record
  are outstanding.
- **UVLO supervisor** ([#5](https://github.com/2AMLogic/sky130-gate-driver/issues/5);
  PR #16). `Vbe`/`dVbe`-referenced supervisor with the start-up path of UVL.8.
  Review findings are repaired at N0; the replacement P45 runs for the ramp and
  dead-start benches are outstanding.

Both are held on the same thing; see Blocked and waiting.

## Next

- **Integrate and record the full grid**
  ([#7](https://github.com/2AMLogic/sky130-gate-driver/issues/7)). Compose the
  three components into `design/gate_driver.sch` and record 45 unique PVT
  points. Measure propagation delays and rise/fall times into 1.0 nF, peak
  source/sink currents, on-resistance, shoot-through and dead-time. Record UVLO
  thresholds and hysteresis, cold low-line operation, the `VDDL`-absent output
  clamp, quiescent currents and device terminal voltages. Two SOA checks
  carry over from the component benches.
  - SOA.3 graded over the whole `VDDH` fall on the integrated driver, including
    samples below 2.0 V, with any remaining miss carried into a mitigation
    assessment (DR-0002 D5). The two UVLO component tails recorded so far are
    misses under that condition (DR-0002 D3).
  - SOA.1 on the integrated driver at 5.50 V. Record each above-bound
    point as a miss. While any remain, #7's zero-violation criterion is unmet.
- **Mismatch Monte Carlo and cold UVLO margin**
  ([#8](https://github.com/2AMLogic/sky130-gate-driver/issues/8)). Use the PVT
  record to justify the mismatch conditions. Run 200 samples per point on the
  integrated driver and report distributions and 3-sigma margins for UVLO
  thresholds and hysteresis, the fail-safe clamp, timing, drive and quiescent
  currents, shoot-through and terminal SOA. Check for zero cold low-line
  lockouts and zero 5 V SOA violations, and retain failed seeds.
- **Replace the any-corner timing estimate.** The 2× step from N0 to any-point
  timing bounds is an estimate that the first full-grid run replaces through a
  decision record (spec §7 item 3). The output stage's component grid (#27)
  measures the N0-to-worst ratio of each timing row as input to that record;
  the integrated driver's grid (#7) decides it.

## Later

After #7 and #8, the README's stage ladder puts layout before extracted
verification, with silicon characterization possible after tape-out. Whether
the project will proceed to layout or tape-out is open (question 4).

- **Layout, DRC and LVS through `klt`** ([`layout/README.md`](layout/README.md)),
  including the layout-time rows: LT.1 guard taps (the check method is recorded
  with the layout, since `klt` checks no latch-up rule today), LT.2
  electromigration on the output straps (bound at layout time), AREA.1
  (≤ 0.060 mm² target) and AREA-EFF, whose utilization floor waits for a first
  `klt economy` run (spec §4, §7 item 7).
- **Extracted verification**, the `extracted-verified` rung of the README ladder.
- **Silicon characterization.** [`measurements/`](measurements/README.md) is
  empty until tape-out.

## Blocked and waiting

- **PR #12 and PR #16: batch capacity for the P45 grids.** Both submissions
  stopped before upload because the submitting host lacked the batch submission
  profile. Named blocker:
  [2AMLogic/2am#9353](https://github.com/2AMLogic/2am/issues/9353). Release
  condition, from the PR threads: run both pull requests' outstanding grids on
  a batch-capable host, resolve any failed limit, then re-review.
- **#3, #7, #8: sequencing.** #7 waits on #4 and #5; #8 waits on #7; #3 is the
  parent and closes with them.
- **Ratification of spec rows and bounds.** Open the ratifying PR with
  `Status: proposed`. Before requesting review, push `Status: RATIFIED` or
  mark the individual rows for partial ratification. Obtain an EE review and
  a market review on that commit from two distinct reviewers independent of
  the PR and design authors. The operator then ratifies that commit. Merge it
  once `2am/ratification` passes.
  A later push requires fresh reviews and operator ratification on the new
  head ([`CLAUDE.md`](CLAUDE.md),
  [DR-0002](spec/decision-records/DR-0002-soa3-power-down.md)). Spec §7 lists
  seven open items for those reviews, including the `VDDL` upper bound, the
  raised drive currents and eight provisional bounds.
- **A separately bounded power-down condition: evidence.** It stays open until
  device evidence and system evidence exist that this repository does not have
  (DR-0002 D4). Until then SOA.3's bounds hold over the whole fall.

## Not planned

- A high-voltage (> 20 V) floating bootstrap high-side level shifter
  ([`README.md`](README.md)).
- A PWM controller loop or current-sense comparator; `sky130-buck` owns
  converter loop control ([`README.md`](README.md)).
- A threshold-referenced UVLO trip; spec §5 excludes it by arithmetic.
- Relaxing a spec bound to make a result pass, or redefining a recorded miss
  ([`CLAUDE.md`](CLAUDE.md), #15).
- A power-down bound written with a placeholder number (DR-0002 D4, rejected).

## Open direction questions

1. Which pull request or issue carries the ratification of DR-0001 and DR-0002? Issue #1 is closed with the spec still `Status: proposed`, and no open issue tracks the EE review, the market review or the operator's ratification.
2. Must the spec be ratified before #7 and #8 record full-grid evidence against it, or may that evidence be recorded against proposed rows and re-graded after ratification?
3. Does the operator confirm the automated selections on #15, #17 and #34? #34's bounded circuit attempt still misses SOA.1. DR-0004 proposes keeping the bound at 5.50 V, and #7 owns the integrated measurement. Ratification remains open.
4. Is layout (DRC and LVS through `klt`, LT.1, LT.2, AREA.1) the committed stage after #8, and is a tape-out intended for this block? The README ladder names `silicon` but nothing in the repository commits to it.
5. The README says "Design stage: spec" and "Nothing is designed yet" while `main` carries an output-stage schematic with recorded benches. Does the stage token advance only when the integrated driver of #7 is recorded, or should the prose be updated now?
