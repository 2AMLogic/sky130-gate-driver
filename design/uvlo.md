# uvlo: VDDH under-voltage lockout supervisor

Issue #5, a child of #3. `uvlo.sch` is the xschem source and `uvlo.spice` is
its `klt netlist` export; the two are checked against each other, never
edited apart:

```
klt netlist design/uvlo.sch -o design/uvlo.spice --block \
    --pdk sky130A --rcfile design/xschemrc --relative-paths --canonical-wrap
klt netlist design/uvlo.sch -o design/uvlo.spice --check --block \
    --pdk sky130A --rcfile design/xschemrc --relative-paths --canonical-wrap   # match
```

The schematic carries labels only (no wires): every instance sits in a
two-column grid with a `lab_pin` on each terminal, grouped by the sections
below. That is deliberate for a block with 48 identical pnp units: the
netlist is unambiguous, and the labels are the connectivity.

## Interface

| Port | Direction | Domain | Function |
|---|---|---|---|
| `VDDH` | power | 5 V | the only sensed rail: `EN` follows `VDDH` alone |
| `GND` | power | — | the one ground return; pnp collectors and bases |
| `EN` | output | `VDDH` | active-high enable for the output stage (#6), the driver's fail-safe hold-low |

Subcircuit card: `.subckt uvlo VDDH GND EN`. Every device is a
`sky130_fd_pr__*` primitive: `*_g5v0d10v5` MOSFETs, `res_high_po_0p69` and
`res_xhigh_po_0p69` resistors, `cap_mim_m3_1`, and
`pnp_05v5_W0p68L0p68` for the reference. There is no source, switch or
behavioural element inside the DUT and no `VDDL`-domain device.

**Enable polarity and reset behaviour.** `EN` is active-high and is the
output stage's `EN`: `EN` at 0 V forces `OUT` low whatever `IN` does. `EN`
sits at 0 V from `VDDH` = 0 until `VDDH` passes the release level, through
every state the reference can be in, and rises to `VDDH` only once the
comparator has held `TAP` above `VREF` and the power-on reset has expired.
On the way down `EN` falls at the drop-out level and stays low. The block
takes no `VDDL`, so UVL.7 (independence of `VDDL`) holds by construction.

Load driven: the output stage's `EN` input, about 60 fF, through an edge of
about 2 ns (`CEN` with the 10/5 output inverter). Load seen at `VDDH`: the
quiescent current below. Drive seen by the divider: none, the comparator
input is a gate.

## Reference choice

The trip level is `VREF / alpha`, with `VREF` a `Vbe`/`dVbe` bandgap and
`alpha` a resistor ratio. `VREF` is the sum of a pnp `Vbe` and a
PTAT voltage:

```
VREF = Vbe(Q3) + I . R2,   I = dVbe / R1 = VT ln(24) / R1
```

with `dVbe` between one 2-unit pnp (`Q1A`, `Q1B`) and 48 units in parallel
(`Q201` to `Q248`): 24:1. At N0 the core runs 3.15 uA per arm, `VREF` =
1.2433 V, and over grid P45 it moves only 1.230 to 1.247 V (the
[grid record](../sim/uvlo/records/20261220-173630-8e5ae83.md)). A
threshold-derived trip cannot do this (spec section 5: 4.96 V on the cold
high-threshold corner). At N0 the three pnp branches span 0.142 to
3.408 uA/um2 at 5.00 V, within the 0.01 to 10 uA/um2 model range.
The maximum branch density across the original P45 records is
4.370 uA/um2. The peak absolute base-emitter voltage is 0.876179 V
on the ramp and 0.925141 V on the dead start.

**Guard rings (spec 3.4, layout requirement, not done here).** Each pnp
is a substrate device: the emitter is a `li`-contacted `p+` diffusion
inside the `n-well` base, the collector is the substrate. Lay the 52 units
out as one `n-well` block with the base tied to `GND`, surrounded by a
continuous `p-tap` guard ring tied to `GND` and every diffusion within
15 um of a tap (LT.1, LT.2).

## Topology

```
                      VDDH
   P1,P2,P3 ----+----+-----------------------------------+
                |    |                                   |
   I = dVbe/R1  A    B --R1--> E2                        VR --R2--> E3
   Q1 (2 units) |    |           Q2 (48 units)           Q3 (2 units)
                |    v                                   v
   amplifier:   +---> PA(gate B) -> N1 -> N2 -> NB --+--> P1..P3, PT (gates NB)
                +---> PB(gate A) -> NA (diode) --+--> MNA, MNB, NST, PSA..PSC, NQ (gates NA)
   start-up:    SU into N1 while DD is low; PSD charges DD once NB is below the rail, SD drains it
   power-on     PQ charges Q while DD is low; NQ drains Q once NA is up; NRST clamps X while Q is high
   reset:
   comparator:  NC1(gate TAP) / NC2(gate VREF), tail NST (copy of I), load PL2/PR, keeper RK on X
   divider:     VDDH --RT1--TM--RT2--TAP--RB--GND, SW shorts RT2 once EN is high (hysteresis)
   output:      X -> inverter -> NEN -> inverter (10/5) -> EN, CEN on EN
```

- **Core.** `P1`, `P2`, `P3` are one current mirror (gates `NB`): `P1`
  feeds `Q1`, `P2` feeds `R1` into `Q2`, `P3` delivers the same current to
  `R2` and `Q3`, which sums `Vbe + I R2` on `VR`. `PT`, another copy of the
  mirror, is the amplifier tail, so the tail current tracks the reference
  and the amplifier has no supply-dependent bias.
- **Two-stage amplifier.** A PMOS pair (`PA` on `B`, `PB` on `A`) with an
  NMOS mirror load (`MNA` diode, `MNB`) drives `N1`; NMOS `MN2` with the
  diode-connected `PL` as load drives `NB`. The PMOS pair is forced by its
  inputs: both sit at `Vbe`, about 0.6 to 0.9 V, where an NMOS pair has no
  overdrive. The second stage is needed because the pair's drains cannot
  rise above its sources, about `Vbe + |Vth_p| + Vov`: at `VDDH` = 5.5 V the
  sources have to be cut off by 1.35 V and a single-stage output cannot
  reach it. The loop is stable with `CC` (4.1 pF on `N1`): at tt, ss/-40 C
  and ff/125 C the reference shows no ringing at a 5 ns step and settles
  within 1 mV.
- **Comparator.** An NMOS pair reads `TAP` against `VREF` at their equal
  drain currents; the tail `NST` mirrors the amplifier's `NA` node, so the
  comparator has current only while the reference has current. The
  PMOS mirror load puts the pair's difference on `X`, and `RK` (10 Mohm to
  ground) holds `X` low when nothing drives it. Two inverters give `EN`.
- **Hysteresis.** While `EN` is low `SW` is off and the divider is
  `RT1 + RT2` over `RB`: the release level is 3.95 V at N0. When `EN`
  rises, `SW` shorts `RT2` and the divider becomes `RT1` over `RB`: the
  drop-out level is 3.75 V. Both levels derive from the same `VREF` and
  the same resistors, so the hysteresis is a ratio, 200 mV over the whole
  grid.

## Sizing

Widths and lengths in microns. Drive figures are spec section 3.3; the
resistor values are as simulated (471 ohm per micron of `L` plus a 390
ohm end, measured at tt, 27 C).

| Reference | Device | W x L | Role and why |
|---|---|---|---|
| `Q1A`, `Q1B` | pnp, 2 units | 0.68 x 0.68 | `Vbe` device: two units halve the `Is` mismatch share and keep the density at 3.4 uA/um2 |
| `Q201`..`Q248` | pnp, 48 units | 0.68 x 0.68 | 24:1 with `Q1`: `dVbe` = 87 mV, `VT ln 24` |
| `Q3A`, `Q3B` | pnp, 2 units | 0.68 x 0.68 | the `Vbe` summand of `VREF` |
| `R1A`, `R1B` | 27.7 k each, L = 116 | 0.69 wide, two in parallel | `I = dVbe / R1` = 3.15 uA; two strips in parallel halve the ratio mismatch |
| `R2A`, `R2B` | 156 k each, L = 662 | two in parallel | `I R2` = 0.49 V: `VREF` = 1.24 V, nearly flat over temperature |
| `MP1`..`MP3` | PMOS | 20 x 8 | current mirror; 160 um2 holds the pair's threshold mismatch to 0.95 mV at `Vov` = 0.33 V |
| `MPA`, `MPB` | PMOS | 50 x 8 | amplifier pair: 400 um2 so its 0.6 mV threshold mismatch is not amplified further |
| `MPT` | PMOS | 27 x 8 | tail = 4.2 uA as a fourth copy of the mirror |
| `MNA`, `MNB` | NMOS | 20 x 8 | mirror load; `NA` also biases the comparator tail and the bleeds |
| `MN2` | NMOS | 20 x 8 | second stage, `Vov` = 0.13 V at 0.8 uA |
| `MPL` | PMOS | 5 x 8 | second-stage load: small so the stage draws under 1 uA |
| `CC` | MIM | 45 x 45 | 4.1 pF on `N1`, the loop's dominant pole |
| `MPA`..`MPT` | | | sources at `TS` directly: no degeneration, see the offset table |

| Start-up and reset | Device | W x L | Role and why |
|---|---|---|---|
| `MSU` | PMOS | 0.42 x 8 | injector: about 5 uA into `N1` while `DD` is low, which turns `MN2` on and pulls `NB` down |
| `MPSD` | PMOS | 100 x 8 | charges `DD` once `NB` is more than `|Vth_p|` below the rail: the injector's off signal |
| `MSD` | NMOS | 0.42 x 20 | drains `DD` while `TAP` is above `Vth_n`: under 0.9 uA, far below `MPSD` at the slow-PMOS corner |
| `MPSA`..`MPSC` | PMOS | 0.42 x 20 | emitter bleeds, gates on `NA`: on only while `NA` is 0 and an emitter sits above `|Vth_p|`; off in operation (`Vsg` < 0) |
| `MPQ` | PMOS | 2 x 8 | holds `Q` at the rail while `DD` is low |
| `MNQ` | NMOS | 0.42 x 20 | drains `Q` once `NA` is up: 20 to 500 nA, a 25 to 200 us power-on reset |
| `CQ` | MIM | 22 x 22 | 1 pF, the reset capacitor |
| `CDD` | MIM | 16 x 16 | 0.5 pF on `DD`: stops the injector gate undershoot when `NB` collapses |
| `MNRST` | NMOS | 20 x 1 | clamps `X` low while `Q` is high: the comparator has no authority until the reset expires |

| Divider, comparator, output | Device | W x L or value | Role and why |
|---|---|---|---|
| `RT1` | 1141 k, L = 2422 | 0.69 wide | top of the divider; its spread sets the trip |
| `RT2` | 89 k, L = 189 | 0.69 wide | shorted by `SW` after release: 200 mV of hysteresis |
| `RB` | 570 k, L = 1208 | 0.69 wide | bottom of the divider; 2.2 uA at the release level |
| `MSW` | NMOS | 10 x 0.5 | hysteresis switch, gate `EN`; 0.3 kohm against 89 kohm |
| `MNC1`, `MNC2` | NMOS | 25 x 8 | comparator pair: 200 um2, `L` = 8 so the drain-voltage difference between `XL` and `X` adds little offset |
| `MNST` | NMOS | 30 x 8 | tail = 1.5 times the amplifier's `NA` current: 2.4 uA |
| `MPL2`, `MPR` | PMOS | 20 x 8 | comparator load |
| `RK` | 10 M, L = 3450 | xhigh_po | keeper on `X`: the not-released state when nothing drives it |
| `ME1P`, `ME1N` | PMOS 20, NMOS 10 | x 0.5 | first inverter |
| `ME2P`, `ME2N` | PMOS 10, NMOS 5 | x 0.5 | second inverter, sized with `CEN` for a 2 ns `EN` edge |
| `CEN` | MIM | 32 x 16 | 1 pF on `EN` |

Fingers go in as `nf` with the whole width, as spec section 2 asks; the
parallel pnp, `R1` and `R2` units are separate instances, each with its own
mismatch draw.

## Offset-gain table

Every offset source and its gain to `V_UVLO,R`, as
`uvlo.offset_sources()` in `sim/harness/uvlo.py` computes it from the
models' mismatch coefficients (spec 3.3) and the sizes above. The
`R2 / R1` ratio `M` = 5.64 is the gain of everything inside the reference
loop; the divider ratio `V_UVLO,R / VREF` = 3.18 is the comparator's.

| Source | 1-sigma at the source | Gain to `V_UVLO,R` | 1-sigma at `V_UVLO,R` |
|---|---|---|---|
| amplifier pair `MPA`/`MPB` threshold | 0.60 mV | `M V_UVLO,R / VREF` = 17.9 | 10.7 mV |
| PMOS source pair `MP1`/`MP2` threshold | 0.95 mV | `M VT (2 / Vov_p) V_UVLO,R / VREF` = 2.8 | 2.7 mV |
| NMOS mirror `MNA`/`MNB` threshold | 0.65 mV | `M n VT (2 / Vov_n) V_UVLO,R / VREF` = 10.0 | 6.5 mV |
| `R1`/`R2` ratio | 0.27 % | `I R2 V_UVLO,R / VREF` = 1.56 V | 4.2 mV |
| `dVbe` pair `Is` (`Q1` against `Q2`) | 1.20 % | `M VT V_UVLO,R / VREF` = 0.46 V | 5.6 mV |
| `Q3` `Vbe`, `Is` | 1.18 % | `VT V_UVLO,R / VREF` = 0.08 V | 1.0 mV |
| comparator pair `MNC1`/`MNC2` threshold | 0.58 mV | `V_UVLO,R / VREF` = 3.18 | 1.8 mV |
| divider ratio | 0.13 % | `V_UVLO,R - VREF` = 2.71 V | 3.6 mV |
| comparator systematic offset spread (keeper, drain voltages) | 1.6 mV | 3.18 | 5.1 mV |
| **root-sum-square** | | | **16 mV** |

The budget allows 67 mV per point (spec section 5: 0.20 V over 3 sigma).
No Monte Carlo run is spent here; UVL.3 is downstream in #3 and #8.

The dominant term is the amplifier pair's own threshold mismatch, at gain
`M`. Two earlier choices made it larger and were removed: source
degeneration of 20 kohm on the pair added 47 mV (the degeneration
resistors' own mismatch, `I dR`, at the same gain), and a single-unit `Q1`
against 24 units added 9 mV on the `dVbe` row.

## Start-up: why the output is held low from any initial condition

A `Vbe`/`dVbe` core has a zero-current state: the mirror's gates at the
rail, the amplifier's pair with no tail current, the emitter nodes wherever
leakage leaves them. In that state nothing pulls `NB` down and the
comparator has no current, so `EN` is low. Four mechanisms keep `EN` low
until the reference is up, and the [dead-start record](../sim/uvlo_deadstart/records/20261220-180416-300c89e.md)
starts the block from the wound-up state to show it:

1. **The injector breaks the zero-current state.** `MSD` holds `DD` at 0
   while the divider has voltage, so `MSU` pushes current into `N1`, `MN2`
   conducts and `NB` falls. Once `NB` is more than `|Vth_p|` below the rail
   `MPSD` overpowers `MSD` and `DD` rises: the injector is off in operation
   and adds no offset. `MPSD` is 100 um wide because the slow-PMOS,
   fast-NMOS corner (sf, -40 C) is where its pull-up is weakest against
   `MSD`; at 10 um the injector chattered there.
2. **The bleeds make an overcharged emitter harmless.** `MPSA`..`MPSC`
   discharge any emitter above `|Vth_p|` while `NA` is 0, so a core that
   starts with its emitters left high comes up; in operation their gates
   sit above their sources and they are off.
3. **The comparator has no current without the reference.** Its tail is a
   copy of `NA`, the amplifier's mirror node, and `RK` holds `X` at 0 V
   whenever the pair has no current. `EN`'s own chain starts with `X` = 0,
   the safe state.
4. **The power-on reset covers the start.** While the reference comes up
   `VREF` rises from a `Vbe` to 1.24 V and passes through the tap voltage:
   a hot-plug to 3.5 V with a live comparator would release for a few
   microseconds. `MNRST` clamps `X` until `Q` has drained, 25 to 200 us
   after `NA` rises, which is longer than the reference's start at every
   corner. The clamp only holds `X` low: the drop-out path is untouched.

During bring-up, with the first three alone, the dead-start bench released
at 3.5 V for a few microseconds (a local probe, not a record); with the
reset the grid record holds OUT under 0.4 mV at every point.

## Evidence

Records are append-only under `sim/uvlo/records/` and
`sim/uvlo_deadstart/records/`; each names the library file, its SHA-256,
the corner sections and the `SOURCES` line. The grid records were run on
the Spot batch fleet through `klt sim` and carry the job's report beside
the decks and logs. The N0 records below use the updated output-stage
load from `main`, the corrected density limits and a 1 mV hold-low guard.
The P45 column shows the original runs with the earlier output-stage load,
maximum density and a 25 mV guard. Both grids still need a run with the
updated load, both density limits and the 1 mV guard.
The P45 column is therefore not evidence for this revision. A rerun on
2026-12-29 was refused by the batch fleet for lack of capacity
(`batch_no_capacity`), so no job launched.

| Row | Bound | N0 (tt, 27 C, 5.00 V) | Grid P45 | Record |
|---|---|---|---|---|
| UVL.1 `V_UVLO,R` | 3.6 to 4.3 V | 3.9499 V | 3.9087 to 3.9626 V | [N0](../sim/uvlo/records/20261229-050114-cfaa8e2.md), [grid](../sim/uvlo/records/20261220-173630-8e5ae83.md) |
| UVL.2 `V_HYS` | 150 to 350 mV | 198.6 mV | 197.2 to 198.9 mV | same |
| UVL.2 `V_UVLO,F` | >= 3.25 V | 3.7513 V | 3.7115 to 3.7644 V | same |
| UVL.4 no lock-out | `OUT` >= 0.9 `VDDH` at 4.50 V; `V_UVLO,R` < 4.50 V | 4.500 V | 4.500 to 4.501 V; worst `V_UVLO,R` 3.9626 V | same |
| UVL.5 / UVL.8 / NC-2 hold-low | `OUT` < 0.2 V below the release level | 0.7 mV | <= 2.8 mV | same |
| IQ.1 `I_VDDH` | <= 80 uA (stretch 40 uA at N0) | 22.4 uA | 18.2 to 28.5 uA | same |
| UVL.7 `VDDL` independence | <= 50 mV over the supply points | — | by-axis check on the supply axis passes (the block takes no `VDDL`) | grid |
| SOA.1 | no terminal violation | 0 | 0 | same |
| SOA.3, supervisor nodes at `VDDH` >= 2.0 V | `VDDH` +/- 0.2 V | 0 | 0 | same |
| pnp model range (ramp) | absolute VBE <= 5 V, 0.01 to 10 uA/um2 at the operating supply | 0.7674 V, 0.142 to 3.408 uA/um2 | peak 0.8762 V, maximum 4.370 uA/um2 | same |
| UVL.8 dead start | `OUT` < 0.2 V until release | 3.49 nV | see the dead-start record | [N0](../sim/uvlo_deadstart/records/20261229-050235-9aad5e8.md) |

The cold corners (ss, sf at -40 C) release at 3.909 to 3.922 V, 0.58 V
under the 4.50 V low line; the hot corners at 3.953 to 3.963 V, 0.34 V
under the 4.30 V ceiling. At N0 the trip sits 20 mV above its divider
centre: the comparator's keeper current and the pair's drain-voltage
difference are a systematic offset, and the divider is cut 20 mV low for
it.

The dead-start bench holds VDDH at 3.5 V for 2 ms from the zero-current
state, rises at 1 V/ms, then falls at 2.75 V/ms. The
original grid measured `V_UVLO,R` of 3.9087 to 3.9626 V, `V_UVLO,F` of
3.7085 to 3.7613 V and hysteresis of 200.2 to 202.4 mV. `OUT` stayed
under 0.4 mV with the original 25 mV guard. [Dead-start grid record](../sim/uvlo_deadstart/records/20261220-174103-8e5ae83.md)

### Recorded misses and findings

- **SOA.3 below 2 V.** At ss, -40 C, the worst UVLO node exceeds the
  provisional rail bounds by 0.404 V on the ramp and 0.440 V on the
  dead start. The bench reports this as `soa_rail_tail_excursion_v`
  and counts violations separately at and above 2.0 V. The proposed
  [DR-0002](../spec/decision-records/DR-0002-soa3-power-down.md) classifies
  both excursions as SOA.3 misses and assigns full-fall grading to the
  integrated driver in #7.
- **The load's midpoints.** The output stage's gate-stack midpoints (`GPM`,
  `G1M`) kick below ground at the `EN` edges: 0.30 V beyond the bound at
  ss, -40 C on the ramp, 0.42 V at fs, -40 C on the dead start. That is
  the output stage's own SOA.3 (#6, #7); the bench
  reports it (`load_soa_rail_violations`, `load_soa_rail_worst_excursion_v`)
  and does not check it. `CEN` keeps the `EN` edge at about 2 ns; a
  0.4 ns edge made the kick 0.38 V at tt.
  With the updated load, the ramp's N0 point reads no load excursion
  (0.252 V before the load change); the corners have not been rerun.
- **SOA.1 at 5.5 V has no margin.** The ramp ends at 5.5 V, where `OUT`
  sits on the rail: a 38 nV round-off on `OUT` reads as a violation. The
  dead-start ramp therefore peaks and turns without a hold, as the main
  ramp does.

## Simulation notes

- The benches and the harness are in `sim/harness/uvlo.py`
  (`sim/README.md`). Grid P45 ran as a `klt sim` decks request, one deck
  per point, on the fleet (6 s per unit); nothing ran as a hand-launched
  grid.
- Resistor values: the `res_high_po_0p69` model gives 471 ohm per micron
  of `L` plus a 390 ohm end at tt, 27 C, not the 712 ohm per micron the
  sheet resistance and width suggest. The divider is sized on the measured
  figure; the ratios do not depend on it.
- Pin order, as `klt netlist` emits it: the pnp is `c b e`, the resistors
  `M P B`, the MIM capacitor `c1 c0`, both MOSFETs `D G S B`. A pnp wired
  `e b c` conducts through its base-collector diode and reads 0.2 V low.
- `uic` with `.ic` charges every device capacitance from zero and kicks
  `NB` a volt above the rail; the dead-start bench holds the `.ic` values
  in the operating point instead and starts from there.
- With `num_threads=1` and `method=gear`, as the output-stage benches.

## Not done here

Layout, DRC, LVS and the pnp guard rings; the legacy model set (spec
section 2); mismatch Monte Carlo and the UVL.3 statistical ceiling (#8);
UVL.6 drop-out response and the integrated driver with the level shifter
(#3, #7); the 1 V/us ramp of NC-2, which no `Vbe`/`dVbe` reference can
follow within its start time.
