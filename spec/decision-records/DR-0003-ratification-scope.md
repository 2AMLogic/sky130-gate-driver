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
late change means grading records again. The evidence on `main` is the output
stage at two single points, `tt`, 27 °C, 5.00 V and 5.50 V
([`design/output_stage.md`](../../design/output_stage.md)). There is no
45-point record, no mismatch Monte Carlo record and no layout. The UVLO and
level-shifter benches (PR #16, PR #12) are unmerged, and nothing here rests on
them.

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
| TIM.1, TIM.2, TIM.3 | any-point bounds rest on the 2× estimate (item 3) | the first full-grid run (#27 output stage alone, #7 integrated driver), then a decision record |
| DRV.2, DRV.3, DRV.4, DRV.5 | any-point bounds rest on the same factor of two from N0 as item 3 | the first full-grid forced-output run (#27, #7), then a decision record |
| TIM.4 | provisional | #7's 45-point record |
| DT.1, ST.1 | provisional | #7's 45-point record and #8's Monte Carlo |
| UVL.2 | upper bound (350 mV) provisional | the supervisor's 45-point record (#5) and #8 |
| UVL.7 | provisional | the supervisor's 45-point record (#5), confirmed by #7 |
| FS.2 | provisional | the level shifter's 45-point record (#4) |
| SOA.3 (±0.20 V) | provisional, with recorded UVLO misses against it (DR-0002 D3) | #7's integrated measurement and any mitigation assessment |
| SOA.4 (±0.20 V) | new and provisional; no `VDDL`-domain circuit record exists | the level shifter's 45-point record (#4) and #7's integrated measurement |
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
is reachable at that point. It says nothing about the other 44.

**Item 3, the 2× any-point timing factor: open.**
Settled by the first full-grid run, through a decision record. The spec named
issue #2 for that run; #2 closed without one, and #27 and #7 now carry it.
DRV.2…DRV.5 also have any-point bounds a factor of two from N0, so D1's
whole-row rule keeps them `proposed` too, N0 halves included. The EE review at
`c698d02` estimated the N0 to `ss`, 125 °C, 4.50 V derating by hand at 1.7 to
2.0×: the factor sits at its own bound with no margin. That estimate is not a
record. Rejected: putting the four rows forward with the estimate recorded,
which would ratify a bound with no shown margin; splitting each row to ratify
the N0 half, which D1 rejects. The N0 record (0.658 A, 0.599 A) does not
settle the any-point half.

**Item 4, provisional bounds: open, all ten.**
DT.1, ST.1, TIM.4, UVL.2 (upper), UVL.7, FS.2, SOA.3, SOA.4, AREA.1 and AREA-EFF. Options for
each: accept, move or strike. Recommendation: none of the three yet; the
settling events are in D1's table. The N0 values on record for DT.1 (3.37 ns),
ST.1 (0.0032 pC) and TIM.4 (3.482 ns) are one point of 45 and no mismatch run.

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

The EE review at head `74f3e63` requested changes. No measurement motivates
any of them: there is no UVLO or 45-point record on `main`.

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
   rail maximum. It is not bounded per node because `main` has no
   `VDDL`-domain circuit and so no node list or measurement to set such bounds
   from. The first `VDDL`-domain circuit record can narrow it by a new record.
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
13. **Hold-low windows (UVL.5, NC-2).** Apply the 0.2 V bound before first
    release on the rise and below `V_UVLO,F` on the fall. The driver stays
    released through the hysteresis band on the fall.
14. **Strict tap spacing (LT.1).** Require less than 15 µm, as specified by
    LU.2 and LU.3 in [L2].

## Recorded misses against rows in scope

- **SOA.1, put forward, is not met at the HH point.** At `tt`, 27 °C, 5.50 V
  the output stage has 111 device-terminal readings above 5.5 V, worst 5.651 V
  ([record](../../sim/output_stage/records/20261220-084952-ba4317e.md) for the
  count; [`design/output_stage.md`](../../design/output_stage.md) for the worst
  value). The count was graded under the `|V_BS| ≤ 5.5 V` magnitude rule that
  point 12 replaces, so it is a magnitude-rule count. It is a miss. #26 owns the circuit work. The selection that kept SOA.1 binding
  there (`keep-soa1`, #15) was automated, not an operator ruling; ratifying
  SOA.1 would confirm it.
- **SOA.3, left `proposed`, has two recorded misses**, 0.404 V and 0.440 V
  beyond its bounds on the unmerged UVLO benches (DR-0002 D3).

## DR-0002 alongside an unratified SOA.3

DR-0002 is put forward. It decides *when* SOA.3 is graded (the whole `VDDH`
fall), not the ±0.20 V values, which stay `proposed`. Fixing the window before
#7 measures the integrated driver keeps it from being chosen to fit a result.

## Consequences

- Points 12 and 13 change how SOA.1, SOA.2 and UVL.5 / NC-2 are graded.
  Records graded against these rows under the superseded magnitude `VBS` and
  undirected hold-low rules are owed a re-grade, when their traces are next
  produced. That set includes the output-stage records
  [`20261220-084914-385f0fa`](../../sim/output_stage/records/20261220-084914-385f0fa.md)
  (`soa_violations` 0 at `tt`, 27 °C, 5.00 V) and
  [`20261220-084952-ba4317e`](../../sim/output_stage/records/20261220-084952-ba4317e.md)
  (`soa_violations` 111 at HH). Both are magnitude-rule counts, so the 0 is not
  evidence that the signed rule passes. It also includes every other record
  whose `VBS` was graded by magnitude.
- Records graded against the rest of the 19 rows need no re-grading unless a
  later record supersedes a row.
- Records graded against the 18 `proposed` rows may have to be graded again.
