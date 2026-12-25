# DR-0003: Scope of the first ratification

- **Status**: proposed
- **Date**: 2026-12-25
- **Author**: Builder agent, issue #25
- **Decides**: which rows of [`spec/target-spec.md`](../target-spec.md) are put
  forward for ratification, and the disposition of each of its §7 open items

## Status notes

This record changes no bound, test condition or stimulus, and supersedes no row
of [DR-0001](DR-0001-target-spec.md) or decision of
[DR-0002](DR-0002-soa3-power-down.md). An agent prepared it; it ratifies
nothing by itself. A status of `RATIFIED` here or in the files it covers takes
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

**Put forward for ratification (24 rows):** SUP.1, SUP.2, SUP.3, IN.1, IN.2,
IN.3, DRV.1, DRV.2, DRV.3, DRV.4, DRV.5, UVL.1, UVL.3, UVL.4, UVL.5, UVL.6,
UVL.8, FS.1, IQ.1, IQ.2, SOA.1, SOA.2, LT.1, AREA.1.

With them go the text that defines how they are read: §1 (interface), §2 (grid,
Monte Carlo, grading, model set), the SOA.1 and SOA.2 rules of §3.4, the
definitions of §5 and the controls of §6. A §6 pass rule that quotes a
`proposed` row's number (NC-3 quotes ST.1) carries that row's status. §5's
budget table is a design allocation, not a bound. Stretch values are goals and
take their row's status.

**Left `proposed` (12 rows):**

| Row | Why | What settles it |
|---|---|---|
| TIM.1, TIM.2, TIM.3 | any-point bounds rest on the 2× estimate (item 3) | the first full-grid run (#27 output stage alone, #7 integrated driver), then a decision record |
| TIM.4 | provisional | #7's 45-point record |
| DT.1, ST.1 | provisional | #7's 45-point record and #8's Monte Carlo |
| UVL.2 | upper bound (350 mV) provisional | the supervisor's 45-point record (#5) and #8 |
| UVL.7 | provisional | the supervisor's 45-point record (#5), confirmed by #7 |
| FS.2 | provisional | the level shifter's 45-point record (#4) |
| SOA.3 (±0.20 V) | provisional, with recorded UVLO misses against it (DR-0002 D3) | #7's integrated measurement and any mitigation assessment |
| LT.2 | no limit is identified, and see D3 | the layout's electromigration check |
| AREA-EFF | no utilization floor, three provisional numbers (item 7) | a first `klt economy` run |

UVL.2's 150 mV floor is not itself provisional. A review that wants it binding
now can say so; the row would then need splitting in a new record.

### D2 — Disposition of the §7 items

**Item 1, `VDDL` upper bound: resolved, keep ± 10 % (1.98 V).**
Options: (a) keep 1.98 V with SOA.2's 30 mV rail-tracking exception; (b) cap at
1.95 V. Recommendation: (a). The 1.8 V ± 10 % envelope is what the block's
interface was asked to meet (DR-0001 D2), and the excess is 30 mV, limited to
nodes that only track the rail. The cost of (a) is that HH-point results on
those nodes are 30 mV outside model validity [W1] and above the foundry's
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
DRV.2…DRV.5 also have any-point bounds a factor of two from N0. They are not
timing bounds and are put forward; the reviews should confirm that.

**Item 4, provisional bounds: open, all eight.**
DT.1, ST.1, TIM.4, UVL.2 (upper), UVL.7, FS.2, SOA.3 and AREA-EFF. Options for
each: accept, move or strike. Recommendation: none of the three yet; the
settling events are in D1's table. The N0 values on record for DT.1 (3.37 ns),
ST.1 (0.0032 pC) and TIM.4 (3.482 ns) are one point of 45 and no mismatch run.

**Item 5, two model sets: resolved, require both for UVL.1…UVL.3.**
Options: (a) both sets; (b) the combined set only, legacy as information.
Recommendation: (a). The sets reverse the NMOS threshold corner order and
differ in mismatch structure (§3.3; DR-0001 A.2), and the UVLO window is the
rows' safety property. The EE review should confirm that §2's legacy run at 15
process × temperature points is enough for UVL.3, a statistical row.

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

## Recorded misses against rows in scope

- **SOA.1, put forward, is not met at the HH point.** At `tt`, 27 °C, 5.50 V
  the output stage has 111 device-terminal readings above 5.5 V, worst 5.651 V
  ([record](../../sim/output_stage/records/20261220-084952-ba4317e.md)). It is
  a miss. #26 owns the circuit work. The selection that kept SOA.1 binding
  there (`keep-soa1`, #15) was automated, not an operator ruling; ratifying
  SOA.1 would confirm it.
- **SOA.3, left `proposed`, has two recorded misses**, 0.404 V and 0.440 V
  beyond its bounds on the unmerged UVLO benches (DR-0002 D3).

## DR-0002 alongside an unratified SOA.3

DR-0002 is put forward. It decides *when* SOA.3 is graded (the whole `VDDH`
fall), not the ±0.20 V values, which stay `proposed`. Fixing the window before
#7 measures the integrated driver keeps it from being chosen to fit a result.

## Consequences

- Records graded against the 24 rows need no re-grading unless a later record
  supersedes a row.
- Records graded against the 12 `proposed` rows may have to be graded again.
