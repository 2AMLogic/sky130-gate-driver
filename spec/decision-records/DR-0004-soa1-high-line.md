# DR-0004 — SOA.1 at the maximum operating supply

**Status: proposed**

2026-12-29 · Issue #34 · Applies to SOA.1 at the 5.50 V endpoint of SUP.2.

## Proposed disposition

Keep the SOA.1 terminal checks in force throughout each transient at
`VDDH,max`, including switching edges. A gate can sit exactly at the 5.5 V
bound at DC. During a transition, either terminal can move, so the quantity
to compare is the gate-to-source or gate-to-drain difference at the same
sample. The separate SOA.3 rail window of ±0.20 V supplies no extra gate
voltage rating. [Target specification, §§3.4 and 4](../target-spec.md)

Until ratification, #7 should record each integrated 5.50 V point at which a
terminal exceeds its bound as a miss. Preserve the reading count, device,
terminal pair and worst voltage at each point. Its zero-violation criterion
remains unmet while any such miss remains. The component measurements below
identify a failure mode for #7 to check on the integrated driver.

## Evidence

The full-duration output-stage P45 timing and forced-output benches have
111 and 119 SOA.1 readings, respectively, at **each** of the 15 high-line
points. Both have zero at all 30 lower-supply points. Both passed SOA.3 at
every point. These counts use the magnitude-based GS/GD/BS check at 5.5 V
and DS check at 11.0 V on `main` at `3829014`. PR #30 separately proposes
signed BS bounds in DR-0003. A later change of rule must identify which rule
produced each result. [Timing grid](../../sim/output_stage/records/20261226-091420-5c72c9b.md) · [Forced-output grid](../../sim/output_stage_forced/records/20261226-095524-b3d754a.md)

Issue #34 tested one circuit change at `tt`, 27 °C, 5.50 V. Coupling
`ACT` into `GNB` through a 40 µm NMOS capacitor lowered the peak absolute
VGD from 5.6304 to 5.6210 V on timing and from 5.6521 to 5.6376 V on forced
output. The candidate missed on both benches and added six and nine
above-limit terminal pairs, respectively. Retain the current schematic.
[Full-duration comparison](../../sim/output_stage_sweep/records/20261229-3829014-high-line.md)

Over the 15 high-line points with the current schematic, the grid-wide worst is
`VGD` on `MNX`, with `GNB` above supply, at `ff`, 125 °C: 5.641081 V on timing
and 5.663755 V on forced output. Both miss the 5.5 V bound. [Per-point peaks](../../sim/output_stage_sweep/records/20261229-eefc0fd-high-line-peaks.md)

## Alternatives and ratification

| Choice | Consequence |
|---|---|
| Keep SOA.1 and SUP.2 as written (proposed) | Preserve the 4.50–5.50 V operating range and the device model limits. A design that meets both must demonstrate zero terminal violations on the integrated grid. |
| Lower `VDDH,max` | A lower rail would provide transient headroom and narrow the guaranteed supply range. Choosing an endpoint requires application tolerance evidence and verification across the revised grid and mismatch conditions. The passing 5.00 V points alone cannot establish a new maximum. |
| Allow a transient excursion at 5.50 V | This would need device-specific evidence for the permitted terminal, voltage, duration and repetition rate. The present simulations establish a miss against the model limit and supply no rating for excursions. |

The `both` selection on #34 authorized the experiment and this proposal
through an automated choice. Operator confirmation remains open. Any change
to a spec row or bound requires the EE and market reviews by two distinct
reviewers independent of the PR and design authors, then operator ratification
on the same head and a passing `2am/ratification` check. [Selection on #34](https://github.com/2AMLogic/sky130-gate-driver/issues/34#issuecomment-8173020102) · [Ratification process](../../CLAUDE.md)
