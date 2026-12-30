# Target specification — sky130-gate-driver

**Status: RATIFIED in part.** Only the rows marked **RATIFIED** in the §4
table are ratified, with §1, §2, the SOA.1 and SOA.2 rules of §3.4, the §5
definitions and pass rules, and the §6 controls that say how they are read. **Every row marked
`proposed` is not ratified**, and no number in it is a limit anyone may cite.
A §6 pass rule that quotes a `proposed` row's number is `proposed` too. The
scope is set by
[`decision-records/DR-0003-ratification-scope.md`](decision-records/DR-0003-ratification-scope.md)
(DR-0003); it takes effect through the procedure in `CLAUDE.md`, when this
status is merged.

Every value is a design target, never a measured result ("no claim without a
testbench"), and a ratified row is not a claim that the block meets it. The
decisions behind each row, the alternatives weighed and the screening probe
that grounds the drive-strength numbers are in
[`decision-records/DR-0001-target-spec.md`](decision-records/DR-0001-target-spec.md)
(DR-0001). DR-0003 identifies the completed component grids. The integrated
P45 and mismatch records remain open in #7 and #8.

## 1. Block function and interface

A single-channel low-side CMOS gate driver: a 1.8 V logic input (`IN`) becomes
a 5 V gate-drive swing (`OUT`) that charges and discharges a nanofarad-class
external power-FET gate, and `OUT` is held low whenever a supply is unusable.
Not built here: a floating bootstrap high-side channel, and the PWM loop
(`2AMLogic/sky130-buck` owns it).

| Port | Direction | Domain | Function |
|---|---|---|---|
| `VDDH` | power | 5 V | driver supply; the UVLO senses this rail only |
| `VDDL` | power | 1.8 V | logic supply |
| `GND` | power | — | the one ground return (the substrate is common) |
| `IN` | input | 1.8 V | non-inverting control |
| `OUT` | output | 5 V | gate-drive output, rail-to-rail on `VDDH` |

## 2. Verification conditions (apply to every row)

**Grid P45** = process {`tt`, `ff`, `ss`, `fs`, `sf`} × temperature {−40, 27,
125} °C × supply point {LL: `VDDL` 1.62 V with `VDDH` 4.50 V; NOM: 1.80 V with
5.00 V; HH: 1.98 V with 5.50 V} = 45 points. **Nominal point N0** = `tt`, 27 °C,
NOM. The two supplies move together, so the cross pairs (1.62 V with 5.50 V,
1.98 V with 4.50 V) are not in P45; rows that depend on both rails also take **both** cross pairs at
`tt`, 27 °C, including IN.1, IN.3, IQ.1, IQ.2, TIM.* and SOA.*. Apply both IN.3 conditions (floating input
and pull-down current with `IN` high) and both static input states for each
quiescent rail current. The 1.62 V / 5.50 V pair exercises the level shifter
with the weakest logic drive at maximum driver supply. For the UVLO rows
`VDDH` is the swept variable and the supply point fixes `VDDL` only. FS.1 and
FS.2 run at the 15 process × temperature points with `VDDH` ramped, plus a
step to each of the three `VDDH` levels (45 runs).

**Mismatch Monte Carlo.** 200 runs at each of the 45 points (9,000 per
testbench) with the library's `<section>_mm` form (`MC_MM_SWITCH=1`), a
recorded seed, and the same limits. The model's mismatch term scales as
`1/sqrt(L·W·mult)`: `W` is an instance's whole width, and `mult` scales the
statistics but not the current. Fingers of one device therefore go in as `nf`
with the full `W`. For independent parallel MOS devices, netlist one subcircuit
instance per physical device, each with its own geometry, `m=1` and `mult=1`.
The continuous model evaluates the random threshold term once per instance.
An instance with `m=N` shares one draw across its copies, and `m` is absent
from the denominator [L1].
Every MC record carries two controls and a declaration:

- determinism: mismatch off reproduces the nominal run bit-for-bit;
- known-bad: `mismatch_factor` raised to 2.5 with an independent seed is
  detected, with the spread scaling accordingly;
- which device families drew mismatch (MOS, resistor, MIM, BJT), with
  SkyWater's own "data" or "estimated" label for each coefficient.

**Grading.** A row's N0 bound is checked at N0. Its any-point bound is checked
at all 45 points, and no sample among the 9,000 MC runs may violate it. The
UVLO threshold rows are graded by §5 instead. `sigma_upper = s·1.0904` is the
one-sided 95 % upper confidence limit on the standard deviation of 200 runs.

**Model set.** `sky130A` as built by open_pdks `f6eeac7dad085ffcc829ccfd721f7b4ce39edcf7`
— the pin `2AMLogic/sky130-buck` and `2AMLogic/sky130-ldo` use — through
`libs.tech/combined/sky130.lib.spice` (sections `tt` `ff` `ss` `fs` `sf`, and
their `_mm` forms), ngspice 47 or later. The same build ships a second,
legacy binned model set (`libs.tech/ngspice/sky130.lib.spice`) that disagrees
with the first for the 5 V devices (§3.3), so a record names the library file,
its SHA-256, the section and the `SOURCES` line it ran against. The UVLO
threshold levels of UVL.1 and UVL.2 have to hold on both sets: the legacy
library is run with mismatch off at all 45 points of P45 too (all three `VDDL`
levels), and a divergence is recorded as a finding, not averaged away. UVL.3 and
UVL.1's statistical floor (§5) are graded on the continuous set only: the
legacy set gives the 5 V devices no threshold mismatch (§3.3), so a 3-sigma
figure from it would omit the term §5 calls the live risk. Those two statistical
rules therefore have no second model set behind them: they rest on the
continuous set alone, whose PMOS threshold-mismatch coefficient SkyWater labels
"estimated" (§3.3).

## 3. Device safe-operating-area mapping

### 3.1 What the PDK publishes — and what it does not

The SkyWater device pages give the voltages over which each SPICE model is
valid [W1]. They are not absolute-maximum or stress ratings: no gate-oxide
reliability limit, no current-density or SOA curve, and no failure current is
published for any device here. This spec therefore uses model validity as the
operating ceiling and calls any excursion a bounded exception; it invents no
stress limit.

### 3.2 Audit of the candidate devices

| Device | Model validity (V) [W1] | Decision |
|---|---|---|
| `sky130_fd_pr__nfet_g5v0d10v5` | `VDS` 0…11.0, `VGS` 0…5.5, `VBS` 0…−5.5 | **selected**: output pull-down and every `VDDH`-domain NMOS |
| `sky130_fd_pr__pfet_g5v0d10v5` | `VDS` 0…−11.0, `VGS` 0…−5.5, `VBS` 0…+5.5 | **selected**: output pull-up and every `VDDH`-domain PMOS |
| `sky130_fd_pr__nfet_01v8`, `pfet_01v8` | `VDS`, `VGS` 0…±1.95; `VBS` +0.3…−1.95 and −0.1…+1.95 | **selected** for the `VDDL` input domain, under SOA.2 |
| `sky130_fd_pr__nfet_g5v0d16v0`, `pfet_g5v0d16v0` | `VDS` 0…16 / −16 at `VGS` = 0, 0…11 / −10 conducting; `VGS` 0…±5.5; "subject to SOA limitations" | rejected: drain headroom a 5.5 V block cannot use; composite subcircuit model |
| `sky130_fd_pr__nfet_20v0` | `VDS` 0…22, `VGS` 0…5.5; laid out in pairs | rejected: as above |
| `sky130_fd_pr__nfet_05v0_nvt` | `VDS`, `VGS` 0…5.5; L ≥ 0.9 µm; native threshold | rejected: no drain margin at 5.5 V, and a native device leaks with `OUT` high |
| `sky130_fd_pr__esd_nfet_g5v0d10v5`, `esd_pfet_g5v0d10v5` | `VDS` 0…11.0, `VGS` 0…5.0; fixed geometries | rejected: ESD structures with a narrower `VGS` range |
| `sky130_fd_sc_hvl` | timing and layout views only in this install | not a source of simulation primitives |
| `sky130_fd_pr__pnp_05v5` | `VCE` and `VBE` magnitudes 0…5.0 V; 0.01…10 µA/µm² | allowed for the UVLO reference; it needs guard rings [W1] |

### 3.3 Facts the selected devices set for this block

- **Gate oxide and geometry [L1].** `toxe` = 11.6 nm at `tt` (10.9…12.3 nm
  across the five sections). The legacy models are binned over L = 0.5…100 µm
  and W = 0.42…100 µm per instance (88 bins); every instance stays in a
  modeled bin.
- **Drive [L1, probe].** At 5 V, `tt`, 27 °C: saturation current 0.62 mA/µm
  (NMOS) and 0.34 mA/µm (PMOS); linear-region resistance 1.79 kΩ·µm and
  5.05 kΩ·µm. The published e-test table lists 1.73 and 1.00 mA/µm at the
  7/0.5 geometry without stating its bias; the installed models return 0.36 and
  0.34 of those figures, and this audit could not reconcile them (§7, item 6).
- **Threshold [W1, L1].** `nfet_g5v0d10v5` at 7/0.5: 0.822 V (`tt`),
  0.711…0.933 V across sections; `kt1` ≈ −0.44 V at L = 0.5 µm, about
  −1.45 mV/°C.
- **Mismatch [L1].** In the continuous set the 5 V devices draw threshold
  mismatch of 8.2 mV·µm (NMOS, "data") and 12 mV·µm (PMOS, "estimated"), the
  1.8 V devices 3.36 and 5.86 mV·µm; poly resistors (1…12 %·µm) and MIM
  capacitors (0.47 %·µm) also vary. The legacy set gives the 5 V devices no
  threshold mismatch at all (spread through `toxe`, `voff`, `nfactor` only)
  and orders the NMOS threshold corners the other way round.
- **Latch-up [L2].** N-diffusion to P-tap and P-diffusion to N-tap must each be
  under 15 µm (`LU.2`, `LU.3`). The published periphery rules defer
  electromigration limits to the electrical design rules [W3].

### 3.4 Terminal rules

SOA.1 and SOA.2 are **RATIFIED**. **SOA.3 and SOA.4 are `proposed`**: their
±0.20 V values are not ratified (SOA.3's power-down test window is, through
DR-0002).

`VBS` is signed and equals body voltage minus source voltage.

| ID | Rule | Bound | Basis |
|---|---|---|---|
| SOA.1 | every `*_g5v0d10v5` terminal, in every analysis | `VGS` and `VGD` magnitudes ≤ 5.5 V; `VDS` ≤ 11.0 V; NMOS −5.5 V ≤ `VBS` ≤ 0 V, PMOS 0 V ≤ `VBS` ≤ +5.5 V | model validity [W1] |
| SOA.2 | every `*_01v8` terminal, in every analysis | `VGS`, `VGD` and `VDS` magnitudes ≤ 1.95 V (≤ 1.98 V between two `VDDL`-referenced nodes); NMOS −1.95 V ≤ `VBS` ≤ +0.30 V, PMOS −0.10 V ≤ `VBS` ≤ +1.95 V | model validity [W1]; the 30 mV excess is a bounded exception (§7, item 1) |
| SOA.3 | any `VDDH`-domain node | not above `VDDH` + 0.20 V nor below −0.20 V | provisional |
| SOA.4 | any internal `VDDL`-domain node, with `VDDL` in its SUP.1 range | not above `VDDL` + 0.20 V nor below −0.20 V | provisional |

**`VDDL`-referenced nodes (SOA.2).** `IN`, `VDDL`, `GND` and every node of
the `VDDL` domain whose logic levels are `GND` and `VDDL`, whether it is
static or switches full-swing. At the HH point an ordinary `*_01v8` gate
therefore sees `VDDL` = 1.98 V, 30 mV past model validity. A magnitude above
1.98 V on `VGS`, `VGD` or `VDS` is a violation, overshoot included, and so is
a magnitude above 1.95 V on those pairs if either node is outside the
`VDDL`-referenced set. `VBS` always uses the signed range above.

For SOA.1, `VDDH,max` equals the 5.5 V gate limit, so the output stage's
full-swing gate differences have no margin at the HH point and any
overshoot there is outside model validity. SOA.3 bounds node excursions
relative to the rail.

SOA.2 has the same property on the `VDDL` domain: at the HH point `VDDL` =
1.98 V equals its ceiling, so a full-swing node has 0 mV of overshoot margin.
SOA.4 is SOA.3's counterpart there, a bound on node excursion past the rails.
It does not raise SOA.2's ceiling: an overshoot that takes a terminal
difference above 1.98 V violates SOA.2 whether or not it passes SOA.4. The
[recorded level shifter](../design/level_shifter.md) uses thick-oxide devices
on both sides. If a circuit using `*_01v8` devices misses SOA.2 at HH, the remedy is a circuit change or a new decision record (§7, item 1).

**SOA.3 test condition during power-down.** Apply SOA.3 to every
`VDDH`-domain node throughout the falling `VDDH` ramp, through its endpoint,
including samples below 2.0 V. At every sample, −0.20 V ≤ `Vnode` ≤
`VDDH`(t) + 0.20 V, where `VDDH`(t) is that sample's own rail. The fall of
the §5 ramp and of the dead-start variant (UVL.8) are both graded, and an
out-of-bound sample anywhere on it is a miss. SOA.1 is graded in every
analysis. The rationale for grading the whole fall and the evidence needed
for a separate power-down bound are in
[`decision-records/DR-0002-soa3-power-down.md`](decision-records/DR-0002-soa3-power-down.md)
(DR-0002).

## 4. Target table

| ID | Parameter | Target | Stretch | Definition and condition | Status |
|---|---|---|---|---|---|
| SUP.1 | `VDDL` | 1.8 V ± 10 % (1.62–1.98 V) | — | grid axis | **RATIFIED** |
| SUP.2 | `VDDH` | 5.0 V ± 10 % (4.50–5.50 V) | — | grid axis | **RATIFIED** |
| SUP.3 | Operating temperature | −40 °C to +125 °C | — | grid axis {−40, 27, 125} °C | **RATIFIED** |
| IN.1 | Logic input levels | `VIL` ≤ 0.3·`VDDL`, `VIH` ≥ 0.7·`VDDL`, every point | — | `IN` swept 0 ↔ `VDDL`; `OUT` full-swing for `IN` ≥ `VIH` and for `IN` ≤ `VIL` | **RATIFIED** |
| IN.2 | Input hysteresis | ≥ 10 % of `VDDL` (≥ 180 mV at 1.8 V), every point | — | rising minus falling `IN` trip point | **RATIFIED** |
| IN.3 | Floating input | `IN` unconnected → `OUT` < 0.2 V | — | with both supplies in range; the internal pull-down draws ≤ 10 µA at `IN` = `VDDL` | **RATIFIED** |
| DRV.1 | Reference load | `C_LOAD` = 1.0 nF, ideal, to `GND` | — | all TIM.*, ST.*, DT.* rows | **RATIFIED** |
| DRV.2 | Peak source current `I_PK,SRC` | ≥ 0.30 A at N0; ≥ 0.15 A every point | ≥ 0.45 A at N0 | `OUT` held at 0 V, `IN` rising, UVLO released | proposed |
| DRV.3 | Peak sink current `I_PK,SNK` | ≥ 0.25 A at N0; ≥ 0.12 A every point | ≥ 0.40 A at N0 | `OUT` held at `VDDH`, `IN` falling | proposed |
| DRV.4 | Pull-up resistance `R_ON,P` | ≤ 10 Ω at N0; ≤ 20 Ω every point | ≤ 5.6 Ω at N0 | `OUT` forced to `VDDH`/2, `IN` high: (`VDDH` − `V_OUT`)/`I_OUT` | proposed |
| DRV.5 | Pull-down resistance `R_ON,N` | ≤ 10 Ω at N0; ≤ 20 Ω every point | ≤ 6.3 Ω at N0 | `OUT` forced to `VDDH`/2, `IN` low: `V_OUT`/`I_OUT` | proposed |
| TIM.1 | Propagation delay `t_pd` | ≤ 25 ns at N0; ≤ 50 ns every point | ≤ 15 ns; ≤ 30 ns | `IN` 50 % to `OUT` 50 %, both edges; `IN` edges 1 ns, 100 kHz, 50 % duty | proposed |
| TIM.2 | Rise time `t_r` | ≤ 20 ns at N0; ≤ 40 ns every point | ≤ 12 ns; ≤ 24 ns | `OUT` 10 %…90 % of `VDDH`, into `C_LOAD` | proposed |
| TIM.3 | Fall time `t_f` | ≤ 20 ns at N0; ≤ 40 ns every point | ≤ 12 ns; ≤ 24 ns | as TIM.2 | proposed |
| TIM.4 | Delay mismatch: `t_pd,LH` minus `t_pd,HL`, absolute | ≤ 5 ns at N0; ≤ 10 ns every point | — | provisional: PWM duty fidelity | proposed |
| DT.1 | Break-before-make dead-time `t_DT` | ≥ 2 ns, every point and every MC sample | — | provisional: between the output devices' gate drives crossing 50 % of `VDDH` | proposed |
| ST.1 | Shoot-through charge `Q_ST` | ≤ 0.25 nC per edge, every point and every MC sample | ≤ 0.10 nC | provisional (5 % of a 5 nC load charge): charge drawn from `VDDH` during one `OUT` edge beyond the load charge | proposed |
| UVL.1 | UVLO rising threshold `V_UVLO,R` | 3.6…4.3 V, every point | — | §5 pass rules | **RATIFIED** |
| UVL.2 | UVLO hysteresis `V_HYS` | ≥ 150 mV, every point; ≤ 350 mV so that `V_UVLO,F` ≥ 3.25 V | — | `V_UVLO,R` − `V_UVLO,F`; the upper bound is provisional | proposed |
| UVL.3 | Statistical ceiling | `V_UVLO,R`: mean + 3·`sigma_upper` ≤ 4.40 V at every point | — | 200 MC runs per point, continuous set (§2); 100 mV below the 4.50 V low line | **RATIFIED** |
| UVL.4 | No lock-out at low line | at `VDDH` = 4.50 V, `IN` high drives `OUT` ≥ 0.9·`VDDH`, every point and every MC sample | — | the cold low-line failure this spec exists to prevent | **RATIFIED** |
| UVL.5 | Held low under UVLO | with `IN` high, `OUT` < 0.2 V through the rising clamp boundary and from the falling clamp boundary (§5) | — | §5 thresholds, NC-2 | **RATIFIED** |
| UVL.6 | UVLO response `t_UVLO` | ≤ 500 ns, every point | ≤ 250 ns | `VDDH` steps from the point's level to `V_UVLO,F` − 0.3 V in 10 ns; from the crossing to `OUT` < 0.5 V | **RATIFIED** |
| UVL.7 | Independence of `VDDL` | `V_UVLO,R` moves ≤ ±50 mV over the three `VDDL` levels | — | provisional | proposed |
| UVL.8 | Start-up state | from any initial condition, including an unstarted reference, `OUT` < 0.2 V through the rising clamp boundary, then a single release edge (§5) | — | NC-2, dead-start variant | **RATIFIED** |
| FS.1 | `VDDL` absent | `VDDL` = 0 V: `OUT` < 0.2 V (peak) | — | NC-1 | **RATIFIED** |
| FS.2 | `IN` current, `VDDL` absent | ≤ 10 µA at `IN` = 1.98 V | — | provisional | proposed |
| IQ.1 | Quiescent current, `I_VDDH` | ≤ 80 µA, every point, `IN` = 0 and `IN` = `VDDL` | ≤ 40 µA at N0 | static, `OUT` open, UVLO released, settled 10 µs | **RATIFIED** |
| IQ.2 | Quiescent current, `I_VDDL` | ≤ 10 µA, every point, both `IN` states | — | as IQ.1 | **RATIFIED** |
| SOA.1 | Terminal voltages | §3.4 rule SOA.1, every point and every MC sample | — | §3.4 | **RATIFIED** |
| SOA.2 | Terminal voltages | §3.4 rule SOA.2, every point and every MC sample | — | §3.4 | **RATIFIED** |
| SOA.3 | Terminal voltages | §3.4 rule SOA.3, every point and every MC sample | — | §3.4 | proposed |
| SOA.4 | Terminal voltages | §3.4 rule SOA.4, every point and every MC sample | — | §3.4 | proposed |
| LT.1 | Latch-up | output fingers enclosed by continuous guard taps; every diffusion-to-tap distance < 15 µm | — | layout evidence [L2]; `klt` checks no latch-up rule today, so the check method is recorded with the layout | **RATIFIED** |
| LT.2 | Electromigration | `met3`/`met4`/`met5` output straps pass the SkyWater electrical-DR limits at the peak currents of DRV.2 and DRV.3 | — | no number here: the limits are not in the published periphery rules [W3]; bound at layout time | proposed |
| AREA.1 | `Area` | ≤ 0.060 mm² | ≤ 0.035 mm² | bounding-box area of the DRC-clean, LVS-matched block, guard rings and power metal included, pads and sealring excluded; provisional: no floorplan or device-area derivation is recorded | proposed |
| AREA-EFF | `Area-Eff` | `bbox_tightness` = 1.0; dead margin ≤ 5 µm per edge; largest empty region ≤ 10 % of the box | — | `klt economy` AREA-EFF bounds [S1]; no utilization floor yet (below 0.25 is a flag); all three numbers provisional | proposed |

Stretch values are goals and take their row's status.

A provisional bound is a reasoned starting value with no external source. §7
lists them for the reviews to accept, move or strike.

## 5. UVLO window and the cold-corner margin proof

**Definitions.** `VDDH` ramps 0 → 5.5 V → 0 at 1 V/ms with `IN` high and `VDDL`
at the grid point's level. `V_UVLO,R` is the rising-rail level at which `OUT`
first exceeds 0.5 V; `V_UVLO,F` the falling-rail level at which it drops back.
The slow ramp makes the threshold quasi-static; dynamic error stays in UVL.6.

**Hold-low windows (UVL.5, UVL.8, NC-2).** On each ramp use the companion
`IN`-high trace at the same PVT, ramp rate and initial condition. Interpolate
linearly between trace samples for the two 0.5 V trips and the two rail
boundaries below. A missing edge or an out-of-range release fails the
commanded-on calibration. Use its boundaries for the toggling-input leg as
well. Report the §5 threshold levels on the 1 V/ms ramp.

| Ramp | Guaranteed clamp, including its boundary | Permitted transition with `IN` high |
|---|---|---|
| Rising | From start-up through `VDDH = V_UVLO,R − 1 mV`, `OUT < 0.2 V` | Once `OUT` reaches 0.2 V it rises monotonically to the 0.5 V release crossing. |
| Falling | From `VDDH = V_UVLO,F − 1 mV` through the end of the fall, `OUT < 0.2 V` | From the falling 0.5 V crossing, `OUT` falls monotonically through 0.2 V and stays below it. |

Grade the whole clamped interval, including its interpolated endpoint. The
1 mV rail interval is the existing UVLO bench allowance on either edge
(1 µs at 1 V/ms and 1 ns at 1 V/µs). A separate pulse reaching 0.2 V
in either window or its transition fails. With `IN` held high, `OUT` stays
at or above 0.5 V between trips. With `IN` toggling, `OUT` follows `IN`
while released and stays clamped in the same guaranteed windows. A data
edge cannot establish a new trip. UVL.6 retains its separate step-response test.

**Pass rules for the threshold rows.** `sigma_upper` is §2's.

| Row | Runs | Pass rule, on `V_UVLO,R`, at each point |
|---|---|---|
| UVL.1 | mismatch off: all 45 points, on the continuous set and on the legacy set | 3.60 V ≤ `V_UVLO,R` ≤ 4.30 V |
| UVL.1, statistical floor | 200 MC runs, continuous set | mean − 3·`sigma_upper` ≥ 3.60 V |
| UVL.3 | the same 200 MC runs | mean + 3·`sigma_upper` ≤ 4.40 V |

Single MC samples are not graded against UVL.1's 3.6…4.3 V; UVL.4 still
grades every sample at the low line.

**Why the floor is 3.60 V.** It keeps `OUT` from releasing while the external
FET would be under-driven, since `OUT` can swing no higher than `VDDH`. No
device limit fixes the number and this spec names no external FET: 3.60 V is a
design choice, 0.4 V below the typical 4 V threshold of the three drivers in
§8. It does not promise that a given FET is fully enhanced at release, and the
drive rows are specified only over SUP.2 (4.50…5.50 V).

**Why the ceiling is 4.50 V.** `VDDH` may legitimately sit at 4.50 V. If the
release level reaches it, the block stays locked out at a legal operating
point and the switch never turns on. `2AMLogic/gf180-gate-driver` measured
exactly that at its slow, −40 °C corner (release at 5.115 V against a 4.50 V
low line; its decision records 0018 and 0022) [G1], so this spec treats it as
a failure to design out, not a corner to check later.

**A threshold-derived reference cannot meet the window.** Take the published
thresholds of `nfet_g5v0d10v5` [W1] and the BSIM temperature term
`Vth(T) = Vth0 + kt1·(T/303.15 − 1)` with `kt1` = −0.44 V [L1]:

| Quantity | Value |
|---|---|
| threshold, 7/0.5, across sections | 0.711 V (`sf`) … 0.933 V (`fs`); 0.822 V `tt` |
| shift at −40 °C / at 125 °C | +0.10 V / −0.14 V |
| cold-high to hot-low ratio | (0.933 + 0.10)/(0.711 − 0.14) = 1.81 |
| ratio the window allows | 4.30/3.60 = 1.19 |

A release level proportional to a threshold, centred at 4.00 V, lands at
5.03 V on the cold high-threshold corner — 0.53 V above the low line — and at
2.78 V on the hot low-threshold corner. A stack of threshold elements scales
the same way (gf180 record 0023 measured no improvement). The trip level must
therefore come from a reference whose voltage does not derive from a MOS
threshold or gate-source voltage.

**A budget that closes.** On gf180mcu, a `Vbe`/`dVbe` reference held its
falling-trip level within 91 mV over 15 corners and released no higher than
3.988 V (record 0024) — about ±1.3 %, where this budget needs ±5.0 %. That is
the class of reference this spec expects; the sky130 result has to be
measured. The budget the design has to fit inside:

| Element | Allocation, rising threshold |
|---|---|
| nominal target | 4.00 V |
| process and temperature, mismatch-off runs | ±0.20 V → 3.80…4.20 V (inside UVL.1's 3.6…4.3 V) |
| mismatch, 3·`sigma_upper` at any point | ≤ 0.20 V |
| statistical floor (UVL.1) | ≥ 3.60 V |
| statistical ceiling (UVL.3) | ≤ 4.40 V, 100 mV under the low line |

**Mismatch is the live risk.** The allowed spread follows the design's own
trip level: at each point, 3·`sigma_upper` ≤ min(4.40 V − mean, mean − 3.60 V).
With `sigma_upper = s·1.0904`, a mean within 3.80…4.20 V and the 0.20 V
allocation give a measured standard deviation `s` of at most 61 mV; at a mean
of 3.70 V or 4.30 V the limit is 30 mV. The same gf180 candidate failed
there (record 0025: 0.47…0.57 V per corner) because a loop-amplifier offset
was amplified about ten times before it reached the trip point. Any reference
proposal here carries an offset-gain table — every offset source and its gain
to the trip point — and the design review checks the root-sum-square against
that limit, taken at the design's nominal trip level at each point, before a
Monte Carlo run is spent.

**Start-up.** A `Vbe`/`dVbe` core has a zero-current state in which the output
is released (gf180 record 0026). UVL.8 makes the safe state independent of
start-up.

## 6. Negative controls

The controls are defined here; their testbenches belong to issue #2. Each one
names a stimulus, a measurement, a pass rule and a known-bad variant that must
make the check fail. A control whose known-bad variant passes is a broken
control, not a passing block.

| ID | Name | Stimulus and measurement | Pass rule | Known-bad variant that must fail |
|---|---|---|---|---|
| NC-1 | Power-up glitch, `VDDL` absent | `VDDL` = 0 V; `VDDH` ramps 0 → 5.5 V (10 ms, 1 ms, 1 µs) and steps 0 → 4.50/5.00/5.50 V in 1 ns; `IN` unconnected, and driven 0 ↔ 1.8 V at 100 kHz; peak `V_OUT` | < 0.2 V | fail-safe pull-down removed: `OUT` rises above 0.2 V |
| NC-2 | UVLO ramp holds `OUT` low | `VDDH` triangle 0 → 5.5 V → 0 at 1 V/ms and 1 V/µs, `IN` high and `IN` toggling; `V_OUT` against `VDDH`; dead-start initial conditions for UVL.8 | `V_OUT` < 0.2 V throughout both §5 clamp windows, including dead start; only the §5 transition edges are permitted; `OUT` follows `IN` while released | UVLO pull-down disabled: `OUT` follows `IN` at 2 V |
| NC-3 | Shoot-through overlap | the TIM.1 edge train; charge from `VDDH` per edge, and the overlap of the two output gate drives | `Q_ST` ≤ 0.25 nC; no overlap | dead-time set to 0: `Q_ST` exceeds the bound |
| NC-4 | Corner switching is live | the harness self-test, normal and `sabotage`d | the sabotaged run's per-axis sensitivity checks fail | by construction |
| NC-5 | Mismatch is live | the MC controls of §2 | off reproduces nominal exactly; ×2.5 is detected | by construction |
| NC-6 | Low-line lock-out regression | UVL.4 at `VDDH` = 4.50 V over P45 and the MC | `OUT` ≥ 0.9·`VDDH` wherever `IN` is high | divider ratio shifted 15 % high: at least one point locks out |

NC-6 is the gf180 failure replayed: a block that locks out only at one cold
corner passes every nominal check and fails NC-6.

## 7. Open items for the EE and market reviews

The options, recommendations and evidence are in
[`decision-records/DR-0003-ratification-scope.md`](decision-records/DR-0003-ratification-scope.md)
(DR-0003). The items as drafted, each with its disposition:

1. **`VDDL` upper bound.** The issue says ± 10 %, so 1.98 V. The 1.8 V devices
   are modeled to 1.95 V and the foundry's own LV rail is 1.60…1.95 V [W1, W2].
   Keep ± 10 % with SOA.2's 30 mV exception, or cap `VDDL` at 1.95 V (+8.3 %)?
   This draft keeps the issue's envelope.
   **Resolved: keep ± 10 % (DR-0003 D2; [W1, W2]).**
2. **Drive strength.** The README draft paired ≥ 150 mA source / ≥ 200 mA sink
   with 20 ns edges into 1 nF. A 20 ns 10 %…90 % edge on 5 V needs 200 mA of
   average current before any sag; the probe puts the need at 0.30 A and
   0.25 A. This draft raises the currents and keeps the edge times.
   **Resolved: keep the raised currents (DR-0003 D2; DR-0001 D5 and the #6 N0 records).**
3. **Any-corner timing factor.** The 2× step from N0 to any-point bounds is an
   estimate from the published corner spread and the models' temperature
   terms. The completed output-stage grid (#27) supplies component ratios
   (DR-0003 D2). **Open until #7 records the integrated grid and a decision
   record settles the factor. TIM.1…TIM.3 and DRV.2…DRV.5 stay `proposed`.**
4. **Provisional bounds:** DT.1, ST.1, TIM.4, the upper bound of UVL.2, UVL.7,
   FS.2, SOA.3, SOA.4, AREA.1, AREA-EFF.
   **Open: each row stays `proposed` until the event in DR-0003 D1 (#4, #5, #7, #8, a recorded area derivation or layout, a first `klt economy` run).**
5. **Two model sets, one build.** They disagree on 5 V-device corner order and
   on mismatch structure (§3.3). §2 requires the UVLO thresholds to hold on
   both; the reviews should confirm that is the right call.
   **Resolved: both sets required for the threshold levels (UVL.1, UVL.2); UVL.3 on the continuous set only (DR-0003 D2; §3.3, DR-0001 A.2).**
6. **Published versus modeled drive.** The e-test table and the installed
   models differ 2.8× on saturation current (§3.3). Sizing follows the models;
   silicon would decide.
   **Open, blocks no row: silicon characterization settles it.**
7. **Utilization floor for AREA-EFF** waits for a first `klt economy` run.
   **Open: the first `klt economy` run settles it; AREA-EFF stays `proposed`.**

## 8. Commercial context

Checked against three low-side drivers on 2026-12-19 [C1–C3]. All three hold
their outputs low under UVLO with a typical threshold of 4 V, on a minimum
supply of 4.0…4.5 V — the same "release below the 4.5 V floor" discipline that
UVL.1…UVL.3 encode — and hold the output low when the input floats (IN.3).
Their drive is 4…6 A and their edges 4…9 ns into unstated loads, so this block
is a much smaller on-chip driver, not a replacement for them; the market
review decides whether that scope is worth a block.

## 9. Sources

All read on 2026-12-19. Web pages were fetched once and hashed; model facts
are from the installed build named in §2.

| Tag | Source |
|---|---|
| W1 | SkyWater PDK docs, "Device details": <https://skywater-pdk.readthedocs.io/en/main/rules/device-details.html> (sha256 `0a7ec559…`) |
| W2 | `sky130_fd_io` user guide: <https://skywater-pdk.readthedocs.io/en/main/contents/libraries/sky130_fd_io/docs/user_guide.html> (sha256 `eda03b6d…`) |
| W3 | SkyWater periphery rules: <https://skywater-pdk.readthedocs.io/en/main/rules/periphery.html> (sha256 `f2ec8ca0…`) |
| L1 | `~/.ciel/sky130A` = open_pdks `f6eeac7…`: `libs.ref/sky130_fd_pr/spice/*.spice`, `libs.tech/combined/{sky130.lib.spice,continuous/*}`; the `g5v0d10v5` files are byte-identical in the volare build `c6d73a35…` |
| L2 | same build, `libs.tech/magic/sky130A.tech` lines 4319…4325 |
| C1 | <https://www.ti.com/product/UCC27517> (sha256 `d01f5196…`) |
| C2 | <https://www.ti.com/product/UCC27524> (sha256 `656f4efa…`) |
| C3 | <https://www.ti.com/product/UCC27611> (sha256 `325fa5c4…`) |
| G1 | `2AMLogic/gf180-gate-driver` at `a92212a1`: `spec/gate-driver.md`; decision records 0001, 0018, 0020, 0022…0026 |
| S1 | `2AMLogic/sky130-ldo` `sim/pdk.json`; `2AMLogic/sky130-buck` `sim/{pdk,limits}.json`; `2AMLogic/sky130-io-ring` `spec/review-2026-10.md`; `2AMLogic/pdks` `pdks/sky130/README.md`; `2AMLogic/gf180-buck` `manifests/design-evidence-tiers.md` (AREA-EFF convention) |
