# DR-0002: SOA.3 test condition during `VDDH` power-down

- **Status**: RATIFIED (the test condition only; SOA.3's ±0.20 V values
  remain proposed)
- **Date**: 2026-12-20
- **Author**: Builder agent, issue #17
- **Decides**: the test condition of row SOA.3 of
  [`spec/target-spec.md`](../target-spec.md) §3.4 while `VDDH` falls

## Status notes

This record opened `proposed`. Its status takes effect only through the path
in "Review path" below. It ratifies when SOA.3 is graded, not the row's
bounds ([DR-0003](DR-0003-ratification-scope.md)). It changes no bound and supersedes no row
of [DR-0001](DR-0001-target-spec.md): §3.4 lists SOA.3's bounds without a test
window, and this record states one. Once ratified it is append-only: a later
record supersedes a decision here, never an edit.

## Context

SOA.3 bounds every `VDDH`-domain node to `VDDH` + 0.20 V and −0.20 V, and §4
grades it at every point and every MC sample. As drafted, the row names no test
window. It was written for overshoot above the rail (DR-0001, D4); what those
nodes may do while `VDDH` itself collapses was not stated.

The UVLO component bench (PR #16) answered that for itself. It graded SOA.3 on
the supervisor's nodes only while `VDDH` was at or above 2.0 V, because the
reference regulates from about 1.75 V, and reported what the nodes did below
2.0 V as a separate quantity, `soa_rail_tail_excursion_v`, "not counted as a
violation". Both P45 records pass, with `soa_rail_violations` 0 at all 45
points. The same records show the tail reaching 0.403858 V and 0.439771 V
beyond the SOA.3 bounds, both at `ss`, −40 °C.

So the 2.0 V cutoff is the grading window of one bench, not a condition of the
spec. Whether it should become one is the question this record settles.

The selection is recorded on issue #17 (2026-12-20): option
`grade-power-down`, auto-selected under `--yolo` (confidence 75 %) in the
attended `/fleet:decide` round `20261220-r46` (`r46-d01`), not an operator
ruling. It keeps the existing SOA.3 bounds over the whole fall, counts the two
recorded tails as misses, hands their integrated measurement to #7, and leaves
a separately bounded power-down condition open as a later, evidence-backed
change.

## Evidence

Two P45 reports of the UVLO supervisor (`design/uvlo.spice` driving the #6
output stage), read at `2AMLogic/sky130-gate-driver` commit `d51fb6d` on
`feature/issue-5` [R1, R2]. PR #16 was unmerged when this record was written,
and the same files are at its later head `42301ea`. Each record retains its
manifest and netlist fragment under `corners/<id>/frozen/`.

| | UVLO ramp [R1] | Dead start [R2] |
|---|---|---|
| Record | `sim/uvlo/records/20261220-173630-8e5ae83.md` | `sim/uvlo_deadstart/records/20261220-174103-8e5ae83.md` |
| Frozen source `VVH` | `PWL(0 0 5.5m 5.5 11m 0)`: 0 → 5.5 V → 0 at 1 V/ms | `PWL(0 3.5 2m 3.5 4m 5.5 6m 0)`: 3.5 V → 5.5 V by 4 ms, then 5.5 V → 0 from 4 ms to 6 ms, 2.75 V/ms |
| Batch job | `klt-sim-2dec38b8889f` | `klt-sim-591092c9fd98` |
| `soa_rail_violations`, graded while `VDDH` ≥ 2.0 V | 0 at all 45 points | 0 at all 45 points |
| `soa_rail_tail_excursion_v`, `VDDH` < 2.0 V | min 0.024 V, mean 0.230 V, **max 0.403858 V** | min 0.070 V, mean 0.267 V, **max 0.439771 V** |
| Corner of the maximum | `ss_-40c_4.50v` | `ss_-40c_4.50v` |
| Result as recorded | pass | pass |

Frozen inputs, SHA-256:

- `sim/uvlo/corners/20261220-173630-8e5ae83/frozen/tb.json`:
  `f0039623ae20d33d63736dc9d1a97757b1b839c753fe5d0ccdff3abc3e8b7a1d`
- `sim/uvlo/corners/20261220-173630-8e5ae83/frozen/uvlo_tb.spice`:
  `c5eea0cb4a6af383cfdd104f034cf7f425f1c5df918995df199f77c7ee1f3b13`
- `sim/uvlo_deadstart/corners/20261220-174103-8e5ae83/frozen/tb.json`:
  `3653790694a630e5cee4f7156bb33e6a08dc51e6754e8fa5aaf1063f74c82985`
- `sim/uvlo_deadstart/corners/20261220-174103-8e5ae83/frozen/uvlo_deadstart_tb.spice`:
  `6666cd6ace993f82937c6b2f32eaa455a11dfb75bb1512969cda0fd7a09a60fa`

Both ran 45 of 45 points on the batch fleet with `uvlo.spice` sha256
`55229724…`, `output_stage.spice` sha256 `f9ce446d…`, the combined library
`libs.tech/combined/sky130.lib.spice` sha256 `48de7c76…` at `SOURCES`
`open_pdks f6eeac7dad085ffcc829ccfd721f7b4ce39edcf7`, ngspice 47 and `klt`
0.10.0. `soa_violations`, SOA.1 on every terminal of both blocks, is 0 at every
point in both.

What the recorded tail covers, and what it does not (`sim/harness/uvlo.py`,
`_off_rail`, at the same commit [H1]):

- It is the largest amount by which a node of the UVLO supervisor lies outside
  `VDDH`(t) ± 0.20 V, over every sample at which `VDDH` is below 2.0 V. The
  output stage's nodes on the same records are counted separately
  (`load_soa_rail_*`); they are #6's and #7's finding, not this one's.
- It does not say which side of the window the node left, which node it was, or
  the time and `VDDH` of the sample.
- On the dead start the source is never below 2.0 V before its final fall, so
  its tail lies entirely on the falling ramp. On the 1 V/ms ramp the samples
  below 2.0 V include the start of the rise, so 0.403858 V is an upper bound on
  the falling segment there. The records describe the tail as the ramp
  collapsing the rail under node capacitances.
- The records are not rewritten. They remain the evidence of the window they
  were graded in; this record classifies the same numbers differently, which is
  why it is a record.

## Decisions

### D1 — SOA.3 is graded throughout the fall

The wording added to §3.4: apply SOA.3 to every `VDDH`-domain node throughout
the falling `VDDH` ramp, through its endpoint, including samples below 2.0 V;
at every sample, −0.20 V ≤ `Vnode` ≤ `VDDH`(t) + 0.20 V.

- The upper bound is the sample's own `VDDH`(t), never the ramp's peak or the
  grid point's supply level. Whatever a node does while the rail falls, it is
  measured against the rail it has at that sample.
- The fall of the §5 ramp (1 V/ms) and of the dead-start variant (UVL.8) are
  both graded. One recorded tail comes from each.
- Unchanged: the ±0.20 V bounds, SOA.3's provisional basis (§7, item 4), and
  SOA.1's terminal checks in every analysis. The SOA.1 excursions at 5.50 V are
  #15's decision (`keep-soa1`, closed) and are independent of this one.

### D2 — Why the whole fall is graded

- **It keeps the published row.** §3.4 bounds any `VDDH`-domain node to its
  rail and §4 grades the row at every point; neither excludes a rail level. A
  2.0 V cutoff would be a new condition, added after the fact so that a
  recorded result passes. `CLAUDE.md` keeps agents from relaxing the
  *ratified* spec to make a result pass; this bound is still proposed, and the
  recorded selection holds it to the same discipline: a proposed bound is not
  loosened before evidence justifies it.
- **Nothing yet justifies a cutoff.** The bench chose 2.0 V because the
  reference regulates from about 1.75 V. That says where the block works, not
  which node voltages its 5 V devices tolerate while the rail collapses. The
  PDK publishes model validity, not a stress rating (§3.1), so no device
  evidence bounds a power-down excursion, and no system evidence says which
  fall rates and endpoints the driver must survive.
- **The excursions are not small.** With the 0.20 V margin added, the worst
  node sits about 0.60 V and 0.64 V from its nearer rail, three times the
  margin the row allows, at the coldest corner of the grid, on both benches.
- **Counting hides nothing and costs nothing.** The samples are already in the
  exported traces. Grading them changes the verdict, not the measurement, and
  puts the miss in front of the people who can assess it.

Rejected: keep the bench window, grading at or above 2.0 V only. It passes
today's records by not looking at where they fail. Also rejected: declare the
tail a property of the stimulus. Whether it is one is what a discharge-path or
operating-constraint assessment would have to show; calling it one now assumes
that result.

### D3 — The two recorded tails are misses

Under D1 an out-of-bound sample anywhere on the fall is a miss. The two
recorded tails, 0.403858 V (UVLO ramp) and 0.439771 V (dead start), both at
`ss`, −40 °C, are therefore SOA.3 misses of the UVLO supervisor as measured,
and the `pass` in those records is a pass of the window they were graded in.
On the 1 V/ms ramp the recorded tail is an upper bound on the falling segment
(Evidence); the dead start's lies entirely on the fall.

- The records stand as written: result, `soa_rail_violations` and tail values
  alike. The classification changes here, not there.
- Neither record names the node or the sample. Until #7 measures it, the miss
  is known by its size and its corner only.

### D4 — A separately bounded power-down condition stays open

Not decided here, and not excluded: a condition that bounds `VDDH`-domain
nodes differently while `VDDH` falls, for instance a wider allowance below a
stated rail level or a stated fall rate. It would be a new bound on SOA.3 or a
new row, and it needs evidence this repository does not have:

- **Device evidence**: a voltage, current or duration that the selected 5 V
  devices tolerate at each terminal during a collapse, with a source. The PDK
  gives model validity only (§3.1), so this comes from outside it or from a
  reliability argument the EE review accepts.
- **System evidence**: the fall rates and endpoints the driver must survive in
  its application, and what the external FET's gate must do during them.

If both arrive, the change takes this same path: a new record, the spec-row
review, operator ratification. Until then SOA.3's bounds hold over the whole
fall, and a miss below 2.0 V is mitigated, not redefined.

Rejected: write the power-down condition now with a placeholder bound. A
number without a source is what §3.1 and DR-0001 (D4) refuse.

### D5 — #7 owns the integrated measurement

Issue #7 integrates the gate driver and records the complete 45-corner
evidence; it grades SOA.3 on the integrated driver. The handoff:

- Grade SOA.3 on all integrated `VDDH`-domain nodes across the full falling
  segment of the applicable UVLO scenarios, including the dead-start variant.
- Use each sample's instantaneous `VDDH` for the upper bound and −0.20 V for
  the lower bound.
- Count out-of-bound samples, report failing nodes and their time and `VDDH`
  at the worst excursion, and include failures below 2.0 V in the SOA.3
  verdict.
- Preserve the original component records as evidence of the earlier bench
  window.

Carry any remaining miss into mitigation assessment, using the failing node,
waveform and corner to evaluate a discharge path or a candidate operating
constraint. Circuit changes, new simulation evidence and approval of any
operating constraint fall outside #17.

## Review path

This record changes the test condition of a spec row, SOA.3, so it takes the
spec-row path in `CLAUDE.md`, and nothing here is binding until that path
completes:

- The pull request opens with `Status: proposed`, in this record and in the
  spec.
- The ratifying head carries the status change, `Status: RATIFIED` or only the
  ratified rows marked, pushed before any review is requested.
- An EE review and a market review, by two distinct reviewers, neither of
  whom authored the pull request or the design. They follow the centrally
  pinned review instructions and record their reviews against that head.
- Operator ratification and a passing `2am/ratification` check on that head;
  then that head is merged, and the status line merges with it. A push after
  the reviews repeats them on the new head before the operator ratifies it.
- Reviewer files stay out of this repository.

## Consequences

- SOA.3 now has a test condition for power-down, and none of the fall is
  excluded. A bench that ramps `VDDH` down cannot pass the row on a window that
  stops at 2.0 V.
- The UVLO supervisor carries two recorded SOA.3 misses, 0.403858 V and
  0.439771 V at `ss`, −40 °C, known by size and corner. They are the input to
  #7's measurement and, from there, to a mitigation assessment.
- Nothing is binding by this record. Until the ratifying head merges, every
  number in the spec is still a target.
- Not settled here: the node, time and `VDDH` of either miss; whether a
  discharge path or an operating constraint removes them; any separately
  bounded power-down condition (D4); the SOA.1 excursions at 5.50 V (#15).

## Sources

All read on 2026-12-20 at `2AMLogic/sky130-gate-driver` commit `d51fb6d`
(`d51fb6daf424b80b786d37e43217fae1c180c460`), on `feature/issue-5` (PR #16).

| Tag | Source |
|---|---|
| R1 | UVLO ramp record, P45: <https://github.com/2AMLogic/sky130-gate-driver/blob/d51fb6daf424b80b786d37e43217fae1c180c460/sim/uvlo/records/20261220-173630-8e5ae83.md>; frozen inputs `sim/uvlo/corners/20261220-173630-8e5ae83/frozen/` |
| R2 | Dead-start record, P45: <https://github.com/2AMLogic/sky130-gate-driver/blob/d51fb6daf424b80b786d37e43217fae1c180c460/sim/uvlo_deadstart/records/20261220-174103-8e5ae83.md>; frozen deck <https://github.com/2AMLogic/sky130-gate-driver/blob/d51fb6daf424b80b786d37e43217fae1c180c460/sim/uvlo_deadstart/corners/20261220-174103-8e5ae83/frozen/uvlo_deadstart_tb.spice> |
| H1 | `sim/harness/uvlo.py` at the same commit: `SOA3_WINDOW_V`, `_off_rail`, `soa_summary` |
| I1 | Issue #17, selection comment of 2026-12-20 (`/fleet:decide` round `20261220-r46`, `r46-d01`) |
| I2 | Issue #15, closed: `keep-soa1`, SOA.1 at the 5.50 V transient point |
