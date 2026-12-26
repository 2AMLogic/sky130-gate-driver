# output_stage: break-before-make pre-driver and 5 V push-pull output stage

Issue #6, a child of #3. `output_stage.sch` is the xschem source and
`output_stage.spice` is its `klt netlist` export; the two are checked against
each other, never edited apart:

```
klt netlist design/output_stage.sch -o design/output_stage.spice --block \
    --pdk sky130A --rcfile design/xschemrc --relative-paths --canonical-wrap
klt netlist design/output_stage.sch -o design/output_stage.spice --check --block \
    --pdk sky130A --rcfile design/xschemrc --relative-paths --canonical-wrap   # match
```

## Interface

| Port | Direction | Domain | Function |
|---|---|---|---|
| `IN` | input | `VDDH` | data, non-inverting: the `VDDH`-domain output of the level shifter (#4), 0 to `VDDH` |
| `EN` | input | `VDDH` | active-high enable / fail-safe hold-low, driven by the UVLO supervisor (#5); `EN` at 0 V forces `OUT` low whatever `IN` does |
| `VDDH`, `GND` | power | 5 V | the only supply and return of the block |
| `OUT` | output | `VDDH` | gate-drive output, rail to rail on `VDDH` |

Subcircuit card: `.subckt output_stage IN EN VDDH GND OUT`. Every device is a
`sky130_fd_pr__*_g5v0d10v5` primitive at `L = 0.5 um`; there is no source,
switch or behavioural element inside the DUT and no `VDDL`-domain device: the
block takes the level shifter's 5 V output, not the 1.8 V pad input.

Load seen at the inputs: about 60 fF each on `IN` and `EN` (the gate
capacitance of one NAND input, 10 um NMOS + 20 um PMOS; estimated from
geometry, not measured). Load driven: the ideal 1.0 nF of spec DRV.1.

## Topology

```
N1  = nand(EN, IN)            ACT = not N1
GN  = not G1                  G1  = nand(N1, GP)
GP  = nand(ACT, GNB)          GNB = not GN
OUT = push-pull of MP1||MP2 (gate GP) and MN1||MN2 (gate GN)
```

- `ACT = EN and IN` is the gated data. `EN` low makes `ACT` low, which forces
  `GP` high (pull-up off); with `GP` high `G1` falls and `GN` rises (pull-down
  on). So the disabled state is `OUT` low through the same cross-coupled gating
  that makes the dead time, not through a separate clamp.
- Break-before-make is by feedback, not by a delay line. On an `IN` rise `N1`
  falls and `G1` rises at once: `GN` falls and the pull-down turns off. `GP`
  cannot fall until `GNB` (= not `GN`) has risen, and `GNB` rises only once
  `GN` has fallen below the low trip point of its inverter (about 1.7 V, below
  the pull-down's 0.8 V threshold plus margin), then slowly, through the
  3 um pull-up of that inverter into the 320 um gate it drives. On an `IN`
  fall `ACT` falls and `GP` rises at once: the pull-up turns off. `G1` cannot
  fall until `GP` has risen enough for its 2 um series NMOS in the `G1` NAND
  to beat the 80 um PMOS beside it (about 3.5 V), and `GP` rises slowly
  through the 8 um pull-up of its NAND. Both dead times are gate delays, so
  they track process, supply and temperature.
- Every gate is a NAND or an inverter. The first design used NORs and a
  skewed sense inverter; their series-PMOS midpoint floated above `VDDH`
  (+0.46 V) and their outputs were kicked 1.4 V below ground by the
  falling output-gate drive, both outside SOA.3. NAND and inverter stacks
  have their floating midpoint on the ground side, where the same coupling
  only lifts it a few tens of millivolts.

## Sizing

Widths in microns, all at `L = 0.5 um`. Drive figures are spec section 3.3 at
`tt`, 27 C, 5 V: 0.62 and 0.34 mA/um saturation, 1.79 and 5.05 kohm.um
resistance for NMOS and PMOS.

| Reference | Device | W | nf | Role and why |
|---|---|---|---|---|
| `MNNA`, `MNNB` | NMOS | 10 | 1 | series stack of the `N1` NAND; 3 mA into the 200 fF of `N1` |
| `MPNA`, `MPNB` | PMOS | 20 | 1 | parallel pull-ups of `N1` |
| `MNA`, `MPA` | NMOS 10, PMOS 20 | | 1 | `ACT` inverter, drives the `ACT` inputs of the `GP` NAND (about 50 fF) |
| `MNGA` | NMOS | 2 | 1 | sense input of the `G1` NAND (gate `GP`); its ratio to `MPGB` sets the 3.5 V trip |
| `MNGB` | NMOS | 10 | 1 | bottom of the `G1` stack (gate `N1`), fully on when switching |
| `MPGA`, `MPGB` | PMOS | 20, 80 | 1 | `G1` pull-ups; `MPGB` (gate `GP`) is the 80 um the 2 um sense device must beat |
| `MNG`, `MPG` | NMOS 40, PMOS 30 | | 1 | `GN` driver: 1.8 pF of pull-down gate falls in 0.4 ns, rises in 0.7 ns |
| `MNX`, `MPX` | NMOS 10, PMOS 3 | | 1 | `GNB` sense inverter: strong pull-down (fast turn-off of the `GP` stack), 3 um pull-up gives `GNB` its 2.5 ns rise; that 3 um is also what sets the `GNB` excursion at HH, and DT.1 is why it stays (below) |
| `MNP1`, `MNP2` | NMOS | 24 | 1 | series stack of the `GP` NAND: 3.6 pF of pull-up gate falls in 1.5 ns |
| `MPP1` | PMOS | 8 | 1 | `GP` pull-up on gate `ACT`; deliberately weak so `GP` rises over 7 ns, which is where the falling-edge dead time comes from at no cost to `t_f` |
| `MPP2` | PMOS | 320 | 1 | second `GP` pull-up (gate `GNB`); its gate is the load that slows `GNB` |
| `MP1`, `MP2` | PMOS | 1000 each | 100 each | pull-up, 2000 um total: 0.34 mA/um x 2000 um = 0.68 A, twice the 0.30 A of DRV.2 for corner margin; two instances because 1000 um is the widest modelled bin |
| `MN1`, `MN2` | NMOS | 500 each | 50 each | pull-down, 1000 um total: 0.62 A against the 0.25 A of DRV.3 |

Fingers go in as `nf` with the whole width, as spec section 2 asks; the two
parallel output devices per side are separate instances, each with its own
mismatch draw.

The taper is `IN` (about 60 fF) into the `N1` NAND, whose 10/20 um devices
drive the 200 fF of `N1`, then the 10/20 um `ACT` inverter and the 10/20 um
`G1` NAND, each stage driving roughly three to four times its own input
capacitance. The last stages are sized by the output gates they charge, not by
a taper ratio: 24 um series NMOS for 3.6 pF, 40/30 um for 1.8 pF.

## Evidence at N0 (tt, 27 C, 5.00 V)

From `sim/`, run `python3 -m harness.output_stage run output_stage
--subset-reason "N0 component characterization"` to record the nominal point.
Each record names the library file, its SHA-256, the corner section and the
`SOURCES` line. Limits are the proposed N0 column of `spec/target-spec.md`.

| Row | Target at N0 | Measured | Record |
|---|---|---|---|
| TIM.1 `t_pd`, worst data edge | <= 25 ns | 11.906 ns (`LH` 8.424, `HL` 11.906) | [N0 timing record](../sim/output_stage/records/20261220-084914-385f0fa.md) |
| TIM.2 `t_r` into 1.0 nF | <= 20 ns | 9.02 ns | same |
| TIM.3 `t_f` into 1.0 nF | <= 20 ns | 8.03 ns | same |
| TIM.4 data delay mismatch | <= 5 ns | 3.482 ns | same |
| DT.1 minimum dead time across data and enable edges | >= 2 ns | 3.37 ns, no overlap | same |
| ST.1 `Q_ST`, maximum per direction | <= 0.25 nC | 0.00320 pC (`HL`), 0.0000156 pC (`LH`) | same |
| Hold-low, `OUT` peak with `EN` at 0 V | < 0.2 V | 9e-9 V (`IN` high and toggling) | same |
| SOA.1, SOA.3 at N0 | 0 violations | 0, 0 | same |
| DRV.2 `I_PK,SRC` | >= 0.30 A | 0.658045 A (rising IN) | [N0 forced-output record](../sim/output_stage_forced/records/20261220-084858-b3d27f4.md) |
| DRV.3 `I_PK,SNK` | >= 0.25 A | 0.599381 A (falling IN) | same |
| DRV.4 `R_ON,P` | <= 10 ohm | 4.50 ohm | same |
| DRV.5 `R_ON,N` | <= 10 ohm | 4.40 ohm | same |

`t_pd` uses the 50 % crossings of XDRV's data input and output. XENR, with
`IN` held high, measures the enable path separately. Its rising and falling
delays are 8.389 ns and 11.935 ns. The level shifter's delay belongs to #4
and the end-to-end measurement to #7. Every N0 stretch
value of the target table is met as well: `t_pd` 15 ns, `t_r`/`t_f` 12 ns,
`I_PK` 0.45/0.40 A, `R_ON` 5.6/6.3 ohm, `Q_ST` 0.10 nC.

Across both instances, pull-up charge on rising edges ranges from 1.00083 to
1.00089 times `C_LOAD × VDDH`. Pull-down charge on falling edges ranges from
1.00161 to 1.00163 times that value. Every edge meets the 0.98–1.02 probe
check.

### The HH point: a recorded miss against SOA.1

The [HH record](../sim/output_stage/records/20261220-084952-ba4317e.md)
covers the same bench at `VDDH` = 5.50 V, tt, 27 C. Timing, dead time
(3.27 ns), charge and hold-low pass. **SOA.1 fails** with 111 device-terminal
readings above 5.5 V. The worst reaches
5.651 V (`|V_GD|` of `MNX`/`MPX`, whose drain `GNB` overshoots to 5.651 V
when `GP` rises), the rest 5.50 to 5.57 V. SOA.3 passes: every node stays
within `VDDH` + 0.151 V and -0.069 V.

The cause is the one spec section 3.4 names: `VDDH,max` equals the 5.5 V gate
limit, so any overshoot on any internal node is outside model validity. With
1 ns edges every CMOS gate in the block couples a few tens of millivolts
beyond the rails; the 0.15 V on `GNB` is the largest. It is reported as a
miss, not redefined; whether SOA.3's 0.20 V bound is the governing row for
these excursions at HH is for the spec owners to decide through a decision
record.

### What sizing can do about `GNB`: measured, not assumed

The [sizing sweep](../sim/output_stage_sweep/README.md) (#26) ran 37 design
points at HH and N0, and the dead time of three of them at the cold fast
corners. Every number below is from its committed tables. It changed no
sizing: no point both lowers the excursion and meets DT.1 at every point,
and none brings SOA.1 at HH to zero.

- **The excursion is a resistive drop, not a capacitive divider.** On an
  `IN` fall `GP` rises at a steady 0.84 V/ns through `MPP1`. That ramp
  drives the off-state drain-gate capacitance of `MPP2` (about 107 fF) as a
  current of about 90 uA into `GNB`, which drops about 0.15 V across `MPX`'s
  on-resistance (about 1.7 kΩ). So it scales as 1/W(`MPX`): 276 mV at
  1.5 um, 151 mV at 3 um, 101 mV at 4.5 um, 46 mV at 10 um, 16 mV at 40 um.
  It grows with the `GP` ramp: a stronger `MPP1` (16 um) reads 275 mV.
- **A capacitor on `GNB` does not remove it.** 160 um of MOS capacitance
  tied to `VDDH` lower the peak by 5 mV and add two SOA.1 readings of their
  own per instance (117 against 111).
- **`MPX` trades the excursion against DT.1**, at 55 to 65 mV per nanosecond
  of `t_DT`, because the same resistance charges `GNB` into `MPP2`'s gate,
  which is the rising-edge dead time. `MPX` at 4.5 um reads 5.601 V at HH
  and passes every N0 limit the sweep's deck evaluates (`t_DT` 2.44 ns
  against 2 ns), but at ff, -40 C, 5.50 V its `t_DT` is 1.989 ns, and DT.1
  holds at every point and every MC sample. At 6 um `t_DT` is 1.98 ns at
  HH already. The committed 3 um reads 2.66 ns or more at every cold fast
  corner probed, and its `GNB` excursion is 123 to 151 mV at every probed
  point, inside SOA.3's 0.20 V.
- **Below `GNB` the readings do not go away.** `GPM`, the floating midpoint
  of the `GP` NAND, is kicked 69 mV below ground and puts `|V_GS|` of `MNP1`
  at 5.5666 V; `N1` moves by 37 mV; and so on through nine nodes. Every one
  of the 37 points still has 111 readings above 5.5 V at HH. The lowest
  worst reading in the sweep is 5.556 V, with a `t_DT` of 0.92 ns. A slower
  `GP` is the other way out, and TIM.4 stops it: `MPP1` at 4 um reads
  5.582 V with a delay mismatch of 9.14 ns against 5 ns.

### NC-3: the known-bad variant fails

The [NC-3 record](../sim/output_stage_nc3/records/20261220-073432-c3705eb.md)
uses the same edge train and output devices with two inverters in place of
the cross-coupled feedback. Dead time reaches −3.53 ns, with two overlapping
transitions. Falling-edge `Q_ST` reaches 0.683 nC against the 0.25 nC limit.
The pull-down conducts up to 1.13957 times `C_LOAD × VDDH`, exceeding the
1.02 upper bound.

## Simulation notes

- The decks use `.options method=gear`. With ngspice's default trapezoidal
  rule the small internal nodes ring by a few hundred millivolts at the gate
  edges (`ACT` to -0.24 V in an unrecorded bring-up probe at N0); gear gives
  the same timing to 1 ps without the ringing.
- The device currents are read from the simulator's device probes
  (`@m.<instance>.xmp1...[id]`), which ngspice only keeps as time series when
  listed in a `save` line before the analysis. A `save` line also drops every
  unlisted vector, so the manifest saves `all` plus the probes.
- `ngspice` runs with `num_threads=1`; its OpenMP default made the same 100 ns
  deck take four minutes instead of seven seconds on this host.
- Tool friction, filed on the tool tracker as `2AMLogic/klayout-tools#10029`:
  `klt netlist` with only `--pdk` cannot resolve xschem's stock `devices/`
  symbols (port pins, labels), which is why `design/xschemrc` exists.

## Not done here

Grid P45 and mismatch Monte Carlo evidence, the integrated driver, layout,
DRC, LVS, and the electromigration and latch-up rows belong to #7, #8 and
later issues.
