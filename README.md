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

| ID | Parameter | Target | Stretch | Status |
|---|---|---|---|---|
| SUP.1 | `VDDL` | 1.8 V ± 10 % (1.62–1.98 V) | — | **RATIFIED** |
| SUP.2 | `VDDH` | 5.0 V ± 10 % (4.50–5.50 V) | — | **RATIFIED** |
| SUP.3 | Operating temperature | −40 °C to +125 °C | — | **RATIFIED** |
| IN.1 | Logic input levels | `VIL` ≤ 0.3·`VDDL`, `VIH` ≥ 0.7·`VDDL`, every point | — | **RATIFIED** |
| IN.2 | Input hysteresis | ≥ 10 % of `VDDL` (≥ 180 mV at 1.8 V), every point | — | **RATIFIED** |
| IN.3 | Floating input | `IN` unconnected → `OUT` < 0.2 V | — | **RATIFIED** |
| DRV.1 | Reference load | `C_LOAD` = 1.0 nF, ideal, to `GND` | — | **RATIFIED** |
| DRV.2 | Peak source current `I_PK,SRC` | ≥ 0.30 A at N0; ≥ 0.15 A every point | ≥ 0.45 A at N0 | proposed |
| DRV.3 | Peak sink current `I_PK,SNK` | ≥ 0.25 A at N0; ≥ 0.12 A every point | ≥ 0.40 A at N0 | proposed |
| DRV.4 | Pull-up resistance `R_ON,P` | ≤ 10 Ω at N0; ≤ 20 Ω every point | ≤ 5.6 Ω at N0 | proposed |
| DRV.5 | Pull-down resistance `R_ON,N` | ≤ 10 Ω at N0; ≤ 20 Ω every point | ≤ 6.3 Ω at N0 | proposed |
| TIM.1 | Propagation delay `t_pd` | ≤ 25 ns at N0; ≤ 50 ns every point | ≤ 15 ns; ≤ 30 ns | proposed |
| TIM.2 | Rise time `t_r` | ≤ 20 ns at N0; ≤ 40 ns every point | ≤ 12 ns; ≤ 24 ns | proposed |
| TIM.3 | Fall time `t_f` | ≤ 20 ns at N0; ≤ 40 ns every point | ≤ 12 ns; ≤ 24 ns | proposed |
| TIM.4 | Delay mismatch: `t_pd,LH` minus `t_pd,HL`, absolute | ≤ 5 ns at N0; ≤ 10 ns every point | — | proposed |
| DT.1 | Break-before-make dead-time `t_DT` | ≥ 2 ns, every point and every MC sample | — | proposed |
| ST.1 | Shoot-through charge `Q_ST` | ≤ 0.25 nC per edge, every point and every MC sample | ≤ 0.10 nC | proposed |
| UVL.1 | UVLO rising threshold `V_UVLO,R` | 3.6…4.3 V, every point | — | **RATIFIED** |
| UVL.2 | UVLO hysteresis `V_HYS` | ≥ 150 mV, every point; ≤ 350 mV so that `V_UVLO,F` ≥ 3.25 V | — | proposed |
| UVL.3 | Statistical ceiling | `V_UVLO,R`: mean + 3·`sigma_upper` ≤ 4.40 V at every point | — | **RATIFIED** |
| UVL.4 | No lock-out at low line | at `VDDH` = 4.50 V, `IN` high drives `OUT` ≥ 0.9·`VDDH`, every point and every MC sample | — | **RATIFIED** |
| UVL.5 | Held low under UVLO | with `IN` high, `OUT` < 0.2 V through the rising clamp boundary and from the falling clamp boundary (§5) | — | **RATIFIED** |
| UVL.6 | UVLO response `t_UVLO` | ≤ 500 ns, every point | ≤ 250 ns | **RATIFIED** |
| UVL.7 | Independence of `VDDL` | `V_UVLO,R` moves ≤ ±50 mV over the three `VDDL` levels | — | proposed |
| UVL.8 | Start-up state | from any initial condition, including an unstarted reference, `OUT` < 0.2 V through the rising clamp boundary, then a single release edge (§5) | — | **RATIFIED** |
| FS.1 | `VDDL` absent | `VDDL` = 0 V: `OUT` < 0.2 V (peak) | — | **RATIFIED** |
| FS.2 | `IN` current, `VDDL` absent | ≤ 10 µA at `IN` = 1.98 V | — | proposed |
| IQ.1 | Quiescent current, `I_VDDH` | ≤ 80 µA, every point, `IN` = 0 and `IN` = `VDDL` | ≤ 40 µA at N0 | **RATIFIED** |
| IQ.2 | Quiescent current, `I_VDDL` | ≤ 10 µA, every point, both `IN` states | — | **RATIFIED** |
| SOA.1 | Terminal voltages | §3.4 rule SOA.1, every point and every MC sample | — | **RATIFIED** |
| SOA.2 | Terminal voltages | §3.4 rule SOA.2, every point and every MC sample | — | **RATIFIED** |
| SOA.3 | Terminal voltages | §3.4 rule SOA.3, every point and every MC sample | — | proposed |
| SOA.4 | Terminal voltages | §3.4 rule SOA.4, every point and every MC sample | — | proposed |
| LT.1 | Latch-up | output fingers enclosed by continuous guard taps; every diffusion-to-tap distance < 15 µm | — | **RATIFIED** |
| LT.2 | Electromigration | `met3`/`met4`/`met5` output straps pass the SkyWater electrical-DR limits at the peak currents of DRV.2 and DRV.3 | — | proposed |
| AREA.1 | `Area` | ≤ 0.060 mm² | ≤ 0.035 mm² | proposed |
| AREA-EFF | `Area-Eff` | `bbox_tightness` = 1.0; dead margin ≤ 5 µm per edge; largest empty region ≤ 10 % of the box | — | proposed |

This table summarizes [`spec/target-spec.md`](spec/target-spec.md) §4, which
governs and holds each row's definition and condition; a test keeps the two in
step. Only rows marked **RATIFIED** are limits. The drive-strength, timing,
dead-time, shoot-through and several other rows are still `proposed`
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
