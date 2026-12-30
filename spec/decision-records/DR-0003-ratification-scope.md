# DR-0003: Scope of the first ratification

- **Status**: RATIFIED
- **Date**: 2026-12-25
- **Author**: Builder agent, issue #25
- **Decides**: which rows of [`spec/target-spec.md`](../target-spec.md) are put
  forward for ratification, and the disposition of each of its §7 open items

## Status notes

This record sets the first ratification scope and revises grading in
response to the EE reviews (D4). It keeps the stimulus waveforms, adds
SOA.4 as a `proposed` row and leaves DRV.2…DRV.5 `proposed`. The review at
`dd08b98` led to polarity-specific `VBS` ranges, directional UVLO grading
and a strict LT.1 bound. D4 supersedes parts of [DR-0001](DR-0001-target-spec.md)
D4 and D6. The power-down window of [DR-0002](DR-0002-soa3-power-down.md)
still applies. A status of `RATIFIED` here or in the files it covers takes
effect only when that head has passed the EE review, the market review, the
operator's ratification and `2am/ratification` (`CLAUDE.md`) and is merged.

## Context

The spec, DR-0001 and DR-0002 were all `proposed`, and no issue carried their
ratification (issue #25). Component work is measured against the rows, so a
late change means grading records again. Issue #27 recorded the selected output
stage over all 45 PVT points on the [timing](../../sim/output_stage/records/20261226-091420-5c72c9b.md),
[forced-output](../../sim/output_stage_forced/records/20261226-095524-b3d754a.md)
and [NC-3](../../sim/output_stage_nc3/records/20261226-095524-b3d754a.md)
benches. The [level shifter](../../design/level_shifter.md) also has powered
and fail-safe P45 records and powered cross-supply measurements. The
[UVLO supervisor](../../design/uvlo.md) has nominal ramp and dead-start
records for the updated load. Its older grids used a different load and
hold-low guard. The integrated driver P45 (#7), mismatch (#8) and layout
remain outstanding.

A ratified row is a ratified *target*. It is not a statement that the block
meets it.

## Decisions

### D1 — Partial ratification, by row

A row is put forward when its value does not wait on an open item and is not
marked provisional. A row is marked whole: where one bound of a row is open,
the row stays `proposed`, so that no half of it can be read as settled.

**Put forward for ratification (19 rows):** SUP.1, SUP.2, SUP.3, IN.1, IN.2,
IN.3, DRV.1, UVL.1, UVL.3, UVL.4, UVL.5, UVL.6,
UVL.8, FS.1, IQ.1, IQ.2, SOA.1, SOA.2, LT.1.

With them go the text that defines how they are read: §1 (interface), §2 (grid,
Monte Carlo, grading, model set), the SOA.1 and SOA.2 rules of §3.4, the
definitions and pass rules of §5 and the controls of §6. A §6 pass rule that quotes a
`proposed` row's number (NC-3 quotes ST.1) carries that row's status. §5's
budget table is a design allocation, not a bound. Stretch values are goals and
take their row's status.

**Left `proposed` (18 rows):**

| Row | Why | What settles it |
|---|---|---|
| TIM.1, TIM.2, TIM.3 | any-point bounds rest on the 2× estimate (item 3) | completed component grid #27 informs the decision record after the integrated grid #7 |
| DRV.2, DRV.3, DRV.4, DRV.5 | any-point bounds rest on the same factor of two from N0 as item 3 | completed forced-output grid #27 informs the decision record after #7 |
| TIM.4 | provisional | #7's 45-point record |
| DT.1, ST.1 | provisional | #7's 45-point record and #8's Monte Carlo |
| UVL.2 | upper bound (350 mV) provisional | the supervisor's 45-point record (#5) and #8 |
| UVL.7 | provisional | the supervisor's 45-point record (#5), confirmed by #7 |
| FS.2 | provisional | review the completed fail-safe P45 record (#42) in a later ratification |
| SOA.3 (±0.20 V) | provisional, with recorded UVLO misses against it (DR-0002 D3) | #7's integrated measurement and any mitigation assessment |
| SOA.4 (±0.20 V) | provisional logic-domain rail margin | review the level-shifter records (#42) and #7's integrated node measurements |
| AREA.1 | no derivation is recorded: DR-0001 D9 only keeps the draft's bounds, and there is no floorplan, device-area or guard-ring estimate | a recorded area derivation, or a DRC-clean, LVS-matched layout |
| LT.2 | no limit is identified, and see D3 | the layout's electromigration check |
| AREA-EFF | no utilization floor, three provisional numbers (item 7) | a first `klt economy` run |

UVL.2's 150 mV floor is not itself provisional. A review that wants it binding
now can say so; the row would then need splitting in a new record.

### D2 — Disposition of the §7 items

**Item 1, `VDDL` upper bound: resolved, keep ± 10 % (1.98 V).**
Options: (a) keep 1.98 V with SOA.2's 30 mV rail-tracking exception; (b) cap at
1.95 V. Recommendation: (a). The 1.8 V ± 10 % envelope is what the block's
interface was asked to meet (DR-0001 D2), and the excess is 30 mV, limited to
differences between `VDDL`-referenced nodes (D4), which includes ordinary
full-swing gates. The cost of (a) is that HH-point results on those nodes are 30 mV outside model validity [W1] and above the foundry's
1.60…1.95 V LV rail [W2] (DR-0001 A.4). A review that does not accept that
takes (b), which changes SUP.1, SOA.2 and the grid and needs a new record.

**Item 2, drive strength: resolved, keep the raised currents.**
Options: (a) 0.30 A / 0.25 A with 20 ns edges; (b) 0.15 A / 0.20 A with edges
relaxed to about 39 / 23 ns. Recommendation: (a). The README pair could not
both hold (DR-0001 D5 and Appendix B). The output stage at N0 has since
recorded 0.658 A and 0.599 A
([record](../../sim/output_stage_forced/records/20261220-084858-b3d27f4.md))
with `t_r` 9.02 ns and `t_f` 8.03 ns into 1 nF
([record](../../sim/output_stage/records/20261220-084914-385f0fa.md)), so (a)
is reachable at that point. Item 3 gives the selected sizing over P45.

**Item 3, the 2× any-point timing factor: open.**
For the selected sizing, #27 measures worst/N0 ratios of 1.29, 1.32 and
1.33 for propagation delay, rise and fall time, respectively (1.37 for delay
mismatch). For the four drive rows the adverse ratios are 1.41 and 1.43
(N0/worst source and sink current) and 1.30 and 1.31 (worst/N0 pull-up
and pull-down resistance). These component results replace the earlier hand
estimate. The level shifter and supervisor are outside those benches.
#7 measures the integrated driver over P45, then a decision record settles
the any-point factors. TIM.1…TIM.3 and DRV.2…DRV.5 stay proposed in full.
[Measurements and sizing](../../design/output_stage.md#over-grid-p45-issue-27)

**Item 4, provisional bounds: open, all ten.**
DT.1, ST.1, TIM.4, UVL.2 (upper), UVL.7, FS.2, SOA.3, SOA.4, AREA.1 and AREA-EFF. Options for
each: accept, move or strike. Recommendation: none of the three yet; the
settling events are in D1's table. The N0 values on record for DT.1 (3.37 ns),
ST.1 (0.0032 pC) and TIM.4 (3.482 ns) are from the original single-point record. #27 supplies the selected sizing’s
component grid. Integrated and mismatch results remain open.

**Item 5, two model sets: resolved, require both for the UVL.1 and UVL.2
levels; UVL.3 on the continuous set only.**
Options: (a) both sets; (b) the combined set only, legacy as information.
Recommendation: (a). The sets reverse the NMOS threshold corner order and
differ in mismatch structure (§3.3; DR-0001 A.2), and the UVLO window is the
rows' safety property. The legacy leg is run with mismatch off at all 45
points of P45 (all three `VDDL` levels), which checks corner order at each
level. It cannot grade a statistical row (D4).

**Item 6, published versus modeled drive: open, blocks no row.**
The rows are bounds graded in simulation on the pinned models, and sizing on
the lower modeled current is the safe direction for the DRV minimums
(DR-0001 D5). Settled by silicon characterization. Higher silicon current would
raise peak and shoot-through current above the simulated values, which layout
(LT.2) has to allow for.

**Item 7, AREA-EFF utilization floor: open.**
Settled by the first `klt economy` run on a layout.

### D3 — Why LT.2 stays `proposed`

LT.2 asks the straps to pass at "the peak currents of DRV.2 and DRV.3". Those
rows are minimums (0.30 A, 0.25 A), and the drawn stage delivers 0.658 A and
0.599 A at N0. Read literally, straps could be sized for less than half the
current they carry. The wording is not changed here; the layout work should
replace it, by record, with the simulated worst-case peak.

### D4 — Grading changes from the EE review

The EE review at head `74f3e63` requested changes. At that review, the base had no UVLO or P45 record. These
changes preceded the component records cited above.

1. **UVL.1 pass rule (spec §5).** §2 sent the threshold rows to §5, which gave
   none. Now: 3.6…4.3 V on every mismatch-off run, and mean − 3·`sigma_upper`
   ≥ 3.60 V over the MC, mirroring UVL.3. Rejected: mismatch-off runs only,
   which leaves the released-too-early tail unbounded and repeats what DR-0001
   D6 refused; every MC sample inside 3.6…4.3 V, which is a second statistical
   criterion on the upper side beside UVL.3.
2. **UVL.3 and the legacy set (spec §2).** The legacy set gives the 5 V devices
   no threshold mismatch, so UVL.3 and the UVL.1 floor are graded on the
   continuous set only. This supersedes the legacy cross-check of DR-0001 D6
   for the statistical rules; it stays for the mismatch-off levels.
3. **SOA.2 exception (spec §3.4).** "Nodes that only track the `VDDL` rail"
   did not cover a full-swing gate, which sees 1.98 V at every HH point, so the
   row could not be met with the devices DR-0001 D3 selects. The exception now
   covers any difference between `VDDL`-referenced nodes. This is wider than
   the text reviewed, with the same 1.98 V ceiling, and supersedes that wording
   in DR-0001 D4. The alternative is item 1 option (b), a 1.95 V cap.
4. **§5 budget and mismatch gate.** The single 67 mV figure omitted the 1.0904
   factor and held only at 3.95 V. The gate now follows the design's trip
   level. With the floor of point 1, the allocation moves from 3.95 ± 0.25 V to
   4.00 ± 0.20 V so that it closes with 0.20 V of mismatch (±5.0 %, was
   ±6.3 %). This supersedes those figures in DR-0001 D6. It is an allocation,
   not a bound.
5. **Basis of the 3.6 V floor (spec §5).** Stated as a design choice with no
   device limit behind it.

The EE review at head `aa5e976` requested changes again. No measurement on
a `VDDL`-domain node, UVLO bench or layout on `main` motivates these:

6. **Legacy leg's `VDDL` levels (spec §2, §5).** The leg named "15 process ×
   temperature points" and no `VDDL` level, while UVL.7 (independence of
   `VDDL`) is `proposed`. It now runs at all 45 points. Rejected: naming one
   `VDDL` level, which would rest on UVL.7.
7. **SOA.4, a `VDDL`-domain overshoot row (spec §3.4).** `proposed`, the
   counterpart of SOA.3. It does not relax SOA.2, so SOA.2 keeps 0 mV of
   overshoot margin at HH, as SOA.1 does on `VDDH`. The `GNB` overshoot on
   record ([`design/output_stage.md`](../../design/output_stage.md)) is on a
   `VDDH`-domain node; it shows the coupling mechanism, not a `VDDL` result.
   Rejected: the 1.95 V cap of item 1 option (b), which changes SUP.1 and the
   grid.
8. **AREA.1 left `proposed` (D1).** Rejected: writing a derivation now; there
   is no floorplan to derive it from.

The EE review at head `c698d02` requested changes a third time (its drive-row
finding is in D2 item 3):

9. **SOA.2's exception is one ceiling, not a bound per node: a stated
   divergence.** `2AMLogic/gf180-gate-driver` gives each of its oxide-overshoot
   exceptions its own numeric bound and declines the foundry's duty-cycle
   (TDDB) overshoot allowance [G1 of the spec]. SOA.2 instead applies one
   1.98 V ceiling, SUP.1's maximum, to every difference between
   `VDDL`-referenced nodes, switching nodes included, on model validity [W1]
   alone. It relies on no duty-cycle allowance and grants nothing above the
   rail maximum. It is not bounded per node because the base then lacked
   a `VDDL`-domain circuit. The level shifter since measured uses thick oxide
   throughout. A later record with thin-oxide terminal data can narrow it.
10. **No second source for the statistical UVLO rules.** Point 2 drops the
    legacy cross-check for UVL.3 and the UVL.1 floor and nothing replaces it.
    Both rest on the continuous set alone, whose PMOS threshold-mismatch
    coefficient SkyWater labels "estimated" (spec §3.3). NC-5 shows mismatch is
    live, not that the coefficient is right. Rejected: a scaled-coefficient
    sensitivity leg, since no source says what factor to scale by. Silicon
    settles it.
11. **§5 reference arithmetic** is restated at point 4's 4.00 V centre (5.03 V
    cold, 2.78 V hot). The conclusion is unchanged.

The [EE review at `dd08b98`](https://github.com/2AMLogic/sky130-gate-driver/pull/30#issuecomment-8074750902)
requested three corrections:

12. **Signed `VBS` (SOA.1, SOA.2).** Use the device-specific ranges in [W1]
    as transcribed in spec §3.2. The harness checks both signed extrema to
    detect forward bias that a magnitude check misses. The 1.98 V exception
    from points 3 and 9 now applies only to `VGS`, `VGD` and `VDS`.
13. **Hold-low windows (UVL.5, UVL.8, NC-2).** The 0.5 V crossings measure
    the trips. The guarantee of `OUT < 0.2 V` extends through the rising
    rail crossing at `V_UVLO,R − 1 mV` and starts again at the falling rail
    crossing at `V_UVLO,F − 1 mV`. This uses the existing 1 mV bench guard.
    Interpolate both boundaries and grade the transition between each boundary
    and its trip as a single monotonic edge above 0.2 V. A separate glitch
    there fails. Spec §5 defines the `IN`-high calibration used also for NC-2
    with toggling input. UVL.6 grades the step response independently.
14. **Strict tap spacing (LT.1).** Require less than 15 µm, as specified by
    LU.2 and LU.3 in [L2].

The EE review at `b8e432c` also corrected two verification conditions:

15. **Cross-supply grading (§2).** Add IN.3 and both static input states of
    IQ.1 and IQ.2 at both cross pairs. P45 couples the two rails and misses
    the minimum logic drive at maximum driver supply. #7 owes the integrated
    measurements in addition to the 45 coupled points.
16. **Independent mismatch (§2).** The continuous 5 V NMOS model [L1] draws
    its threshold perturbation once per instance, scaled by
    `1/sqrt(L·W·mult)`. Electrical multiplicity `m` does not enter that
    expression. Netlist independent parallel devices as separate instances
    with unit multiplicities. #8 must record that geometry and its MC controls.

## Recorded misses against rows in scope

- **SOA.1, original sizing (2026-12-20).** At `tt`, 27 °C, 5.50 V the
  timing bench recorded 111 above-limit pairs and a 5.651 V peak with a
  320 µm `MPP2`. The count used the magnitude rule for `VBS`.
  [Original HH record](../../sim/output_stage/records/20261220-084952-ba4317e.md)
- **SOA.1, selected sizing (240 µm `MPP2`, #26).** Under the same magnitude
  rule, both #27 grids miss at **all 15 high-line points out of 45**. At each
  of the 15 there are 111 above-limit pairs on timing and 119 on forced output.
  At all 30 lower-supply points those records counted zero. Worst `|VGD|` on
  `MNX` at `ff`, 125 °C, 5.50 V is 5.641081 V on timing and 5.663755 V on
  forced output. #34 closed after its feedforward capacitor trial still
  missed on both benches. The selected circuit was retained. DR-0004 proposes retaining the
  5.5 V bound. #7 must report each integrated miss and meet its zero-violation
  criterion. Operator disposition of #15 and #34 remains open.
  [Grid peaks](../../sim/output_stage_sweep/records/20261229-eefc0fd-high-line-peaks.md) · [DR-0004](DR-0004-soa1-high-line.md)
- **SOA.1 under the signed rule (point 12).** The original timing deck gives
  seven violations at N0 and 118 at HH. For the selected sizing at `tt`,
  27 °C, the timing and forced-output counts are 7 and 9 at N0, and 118 and
  128 at HH. All four trace hashes match #27. The other 43 points on each
  bench still need signed counts. Every magnitude-rule miss also violates
  the signed rule, so the 15 high-line misses per bench stand.
  The N0 UVLO ramp and dead-start benches, including their output-stage load,
  give ten and eight respectively.
  [Signed-terminal measurements](../../sim/output_stage_sweep/records/20261230-signed-soa1.md)
- **SOA.3, left proposed.** DR-0002 D3 carries the UVLO tail excursions of
  0.404 V and 0.440 V beyond the bounds. On the level-shifter fast fall,
  `LATB` exceeds the upper bound by 0.172 V. #7 owns the whole-fall integrated
  measurement. The operator must decide the SOA.1 and SOA.3 dispositions.
  [DR-0002](DR-0002-soa3-power-down.md) · [Level-shifter power-down record](../../sim/level_shifter_powerdown/records/20261229-092823-d61ed7d.md)

## DR-0002 alongside an unratified SOA.3

DR-0002 is put forward. It decides *when* SOA.3 is graded (the whole `VDDH`
fall), not the ±0.20 V values, which stay `proposed`. Fixing the window before
#7 measures the integrated driver keeps it from being chosen to fit a result.

## Consequences

- Points 12 and 13 change how SOA.1, SOA.2, UVL.5, UVL.8 and NC-2 are
  graded. The [signed re-grade](../../sim/output_stage_sweep/records/20261230-signed-soa1.md)
  supplements the original timing records
  [`20261220-084914-385f0fa`](../../sim/output_stage/records/20261220-084914-385f0fa.md)
  and [`20261220-084952-ba4317e`](../../sim/output_stage/records/20261220-084952-ba4317e.md).
  Other traces graded with magnitude-only `VBS` or the earlier clamp windows
  are owed a re-grade when recovered or reproduced. Preserve the original
  records, rules and coverage alongside each new readout.
- IN.3, IQ.1 and IQ.2 need the cross-pair coverage in point 15. A mismatch
  record using shared draws for independent devices needs new samples under
  point 16 before it can grade the statistical UVLO bounds.
- Records graded against the 18 `proposed` rows may have to be graded again.
