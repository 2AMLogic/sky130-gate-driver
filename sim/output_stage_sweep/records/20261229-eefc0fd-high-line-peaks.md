# Output-stage SOA.1 peaks at all 15 high-line points of grid P45

**Result — miss at all 30 readings (15 points on each of two benches).** The
grid-wide worst is 5.641081 V on timing and 5.663755 V on forced output, both
at `ff`, 125 °C, 5.50 V. Both are peak absolute `VGD` on `MNX`, with `GNB`
above supply. The limit is 5.5 V.

This supplements, and does not replace, the #27 records and the
[one-point comparison record](20261229-3829014-high-line.md) (#34). It is
component evidence for the output stage alone with the reference schematic
(DUT SHA-256 `eef4d995417a15d4cd2c37645641ec2762b91d21ec426233322fb400a898ef38`).

## Tables

One row per point: SOA.1 reading count, worst voltage, instance and device,
terminal pair, time, both node voltages at that sample, largest absolute VDS,
trace SHA-256 and grading rule.

| Bench | Table | #27 record | Readings per point |
|---|---|---|---:|
| `output_stage` | [timing](20261229-100441-output_stage-high-line.csv) | [20261226-091420-5c72c9b](../../output_stage/records/20261226-091420-5c72c9b.md) | 111 |
| `output_stage_forced` | [forced output](20261229-104323-output_stage_forced-high-line.csv) | [20261226-095524-b3d754a](../../output_stage_forced/records/20261226-095524-b3d754a.md) | 119 |

| Bench | Worst over 15 points | At | Instance, pair | Gate `GN` (V) | Drain `GNB` (V) | Lowest per-point peak | At |
|---|---:|---|---|---:|---:|---:|---|
| Timing | 5.641081 V | `ff`, 125 °C | `xenr.MNX`, GD | −0.000033 | 5.641049 | 5.618524 V | `ss`, −40 °C |
| Forced output | 5.663755 V | `ff`, 125 °C | `xf0.MNX`, GD | −0.000055 | 5.663700 | 5.638660 V | `ss`, −40 °C |

At every point on both benches the worst 5.5 V pair is `VGD` on an `MNX`
instance. The largest absolute VDS over all 30 traces is 5.663700 V, against
the 11.0 V bound.

**Grading rule** (the one #27 used): each device-terminal pair counts one
reading if its peak absolute difference over the whole trace exceeds 5.5 V for
GS, GD and BS, or 11.0 V for DS. It is magnitude-based. A different rule, such
as the signed `VBS` range proposed in PR #30, would need its own readout.

## Evidence and provenance

The #27 traces were not retained, so the 15 archived high-line decks of each
bench were replayed on the batch fleet on 2026-12-29. `high_line.collect`
accepted each table only after every replayed trace matched the SHA-256 in the
#27 record and its recomputed count matched the recorded count. All 30 matched,
so the #27 records remain the source and no difference is to be reported.

| Bench | Replay job | Runner |
|---|---|---|
| Timing | `klt-sim-a12f7ff500dd` | c7i.4xlarge Spot, runner klt 0.10.0 |
| Forced output | `klt-sim-f86d3546b698` | c7i.4xlarge Spot, runner klt 0.10.0 |

Both jobs: 15 of 15 units passed, ngspice 47 (binary SHA-256
`b53a1e335ff21d2f323fcc433dc74e6d3f28f8e1004ed3525c8511c3cf784c9e`), sky130A
`open_pdks f6eeac7dad085ffcc829ccfd721f7b4ce39edcf7`, submitted with
`--require-pdk-match` by klt 0.10.15.dev965+g3666c94f6c85. Source was
`eefc0fd` plus the `grading_rule` column added to `high_line.collect`. The
replay commands are at the end of the comparison record.
