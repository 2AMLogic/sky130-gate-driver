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
     estimate — the ratified bound is the AREA row of the target-specification
     table below. Until a layout exists, the literal "not yet measured".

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

## Target specification (DRAFT — engineering to ratify, see issue #1)

| Parameter | Target | Stretch |
|---|---|---|
| Supplies (`VDDL` logic / `VDDH` driver) | `VDDL`: 1.8 V ± 10%; `VDDH`: 5.0 V ± 10% (`4.5–5.5 V`) across `-40 °C` to `125 °C` | — |
| Peak output source / sink current (`VDDH = 5.0 V`, `25 °C`) | ≥ 150 mA source and ≥ 200 mA sink without exceeding SKY130 5 V / DE-FET SOA | ≥ 300 mA |
| Propagation delay & rise/fall time (`C_LOAD = 1.0 nF`, `tt`, `25 °C`, `5.0 V`) | `t_pd <= 25 ns`; `t_r`, `t_f <= 20 ns` (10%–90%) | `t_pd <= 15 ns`; `t_r`, `t_f <= 12 ns` |
| `VDDH` UVLO rising threshold & hysteresis | Rising turn-on within `3.6–4.3 V`, hysteresis `>= 150 mV`, output actively held low below UVLO | — |
| Quiescent current (`IN = 0`, static, `5.0 V`, `25 °C`) | ≤ 80 µA on `VDDH`, ≤ 10 µA on `VDDL` | ≤ 40 µA on `VDDH` |
| Area (including latchup guard rings and low-IR power metal) | ≤ 0.060 mm² | ≤ 0.035 mm² |

Issue #1 takes this target spec through review. A separate EE reviewer and a
separate market reviewer, neither the author of the PR or of the design, read centrally pinned
instructions and record their reviews against the PR's current head; the
operator then ratifies, and the `2am/ratification` status turns green. The
review instructions are not stored in this repo, and a new push to the PR
starts the reviews over.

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
