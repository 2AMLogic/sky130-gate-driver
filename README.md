# sky130-gate-driver

A 5 V CMOS power-stage gate driver with UVLO and dead-time control on the [sky130](https://github.com/google/skywater-pdk) open PDK,
designed by AI agents driving
[klayout-tools](https://github.com/2AMLogic/klayout-tools) and the open-source
flow — xschem + ngspice, with layout, DRC, and LVS through klayout-tools.

It translates a 1.8 V digital PWM control signal into a high-current 5 V gate-drive swing capable of charging and discharging nanofarad external power-FET gates cleanly while holding the output low whenever supplies are under-voltage.

## Status

```
Area (measured, post-layout): not yet measured
Design stage: spec
```

<!-- The two fields above are correct as they stand for a repo where nothing is
     built yet, so there is nothing to fill in here — only to keep current. They
     are a fixed-location summary a chip-level integrator reads without parsing
     the prose below, so the keys, their spelling, and their order do not change.

     Area (measured, post-layout): the as-built area of a DRC-clean,
     LVS-matched layout, as a number with units (e.g. 1.059 mm²), taken from
     this repo's own committed measurement. Never a target, a plan, or an
     estimate — the target is row AREA.1 of spec/target-spec.md, still `proposed`. Until a layout exists, the literal "not yet measured".

     Design stage: exactly one token, from this ladder, in order —
     spec | schematic-sim | layout-DRC-LVS-clean | extracted-verified | silicon
     — describing what this repo has produced and recorded evidence for, never
     what it is aiming at. One token; not a range, not a hedge, not prose. -->

**Just opened, specification phase.** Nothing is designed yet, nothing has been
taped out, and nothing has been measured.

**Not being built yet:**
- **High-voltage (>20 V) floating bootstrap high-side level shifter.** This block operates from a 1.8 V logic supply (`VDDL`) and a 5.0 V gate-drive supply (`VDDH`) within SKY130's 5 V / drain-extended device SOA.
- **PWM controller loop or current-sense comparator** (`sky130-buck` owns converter loop control).

## Built agent-native

Every specification, decision record, testbench, and line of documentation in
this repo is produced by AI agents working from a ratified spec and an
append-only evidence trail — not human-authored work that agents merely
assisted with. Verification is the product: every claim traces to a recorded
result. Where the agents hit friction with the open-source tooling — most often
[klayout-tools](https://github.com/2AMLogic/klayout-tools) — that friction gets
filed as a public issue against the tool itself, so the fix benefits everyone
using sky130, not just this repo.

## Target specification (ratified in part)

The rows, their values and their status are in
[`spec/target-spec.md`](spec/target-spec.md) §4; they are not repeated here.
Only rows marked **RATIFIED** there are limits. The timing, dead-time,
shoot-through and several other rows are still `proposed`
([DR-0003](spec/decision-records/DR-0003-ratification-scope.md) says which and
why). A ratified row is a target, not a measured result.

A change to a spec row or bound takes a new decision record, an EE review, a
market review and the operator's ratification (`CLAUDE.md`).

## Repo layout

```
design/        schematics (xschem)
layout/        physical verification (DRC/LVS) + its tooling; artifact locations set by the adopted flow
measurements/  silicon characterization (empty until tape-out)
WORK_LOG.md    merged work history
WORK_PLAN.md   backlog snapshot
sim/           analog testbenches + PVT corner results
spec/          ratified spec + decision records
```

## License

Apache License 2.0 — see [LICENSE](LICENSE).
