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
  3 um pull-up of that inverter into the 240 um gate it drives. On an `IN`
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
| `MNX`, `MPX` | NMOS 10, PMOS 3 | | 1 | `GNB` sense inverter. The strong pull-down turns off the `GP` stack quickly. The 3 um pull-up sets the `GNB` charging time and its excursion at HH. The wider `MPX` variants miss DT.1 at the points described below. |
| `MNP1`, `MNP2` | NMOS | 24 | 1 | series stack of the `GP` NAND: 3.6 pF of pull-up gate falls in 1.5 ns |
| `MPP1` | PMOS | 8 | 1 | `GP` pull-up on gate `ACT`; deliberately weak so `GP` rises over 7 ns, which is where the falling-edge dead time comes from at no cost to `t_f` |
| `MPP2` | PMOS | 240 | 1 | second `GP` pull-up (gate `GNB`). Reduced from 320 um to lower the HH peak with N0 dead time above 2 ns. |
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
| TIM.1 `t_pd`, worst data edge | <= 25 ns | 11.838 ns (`LH` 7.764, `HL` 11.838) | [N0 timing record](../sim/output_stage/records/20261226-071909-37886bd.md) |
| TIM.2 `t_r` into 1.0 nF | <= 20 ns | 9.02 ns | same |
| TIM.3 `t_f` into 1.0 nF | <= 20 ns | 8.03 ns | same |
| TIM.4 data delay mismatch | <= 5 ns | 4.075 ns | same |
| DT.1 minimum dead time across data and enable edges | >= 2 ns | 2.719 ns, no overlap | same |
| ST.1 `Q_ST`, maximum per direction | <= 0.25 nC | 0.00356 pC (`HL`), 0.0000156 pC (`LH`) | same |
| Hold-low, `OUT` peak with `EN` at 0 V | < 0.2 V | 9e-9 V (`IN` high and toggling) | same |
| SOA.1, SOA.3 at N0 | 0 violations | 0, 0 | same |
| DRV.2 `I_PK,SRC` | >= 0.30 A | 0.658045 A (rising IN) | [N0 forced-output record](../sim/output_stage_forced/records/20261226-071909-37886bd.md) |
| DRV.3 `I_PK,SNK` | >= 0.25 A | 0.599381 A (falling IN) | same |
| DRV.4 `R_ON,P` | <= 10 ohm | 4.50 ohm | same |
| DRV.5 `R_ON,N` | <= 10 ohm | 4.40 ohm | same |

`t_pd` uses the 50 % crossings of XDRV's data input and output. XENR, with
`IN` held high, measures the enable path separately. Its rising and falling
delays are 7.727 ns and 11.869 ns. The level shifter's delay belongs to #4
and the end-to-end measurement to #7. Every N0 stretch
value of the target table is met as well: `t_pd` 15 ns, `t_r`/`t_f` 12 ns,
`I_PK` 0.45/0.40 A, `R_ON` 5.6/6.3 ohm, `Q_ST` 0.10 nC.

Across both instances, pull-up charge on rising edges ranges from 1.00091 to
1.00094 times `C_LOAD × VDDH`. Pull-down charge on falling edges ranges from
1.00160 to 1.00163 times that value. Every edge meets the 0.98–1.02 probe
check.

### The HH point: a recorded miss against SOA.1

The [HH record](../sim/output_stage/records/20261226-071910-37886bd.md)
covers the same bench at `VDDH` = 5.50 V, tt, 27 C. Timing, dead time
(2.637 ns), charge and hold-low pass. **SOA.1 fails** with 111 device-terminal
readings above 5.5 V. SOA.3 passes. The compressed-stimulus sizing sweep
measured the worst excursion at `GNB` when `GP` rises. Its HH peak fell
from 5.6507 V with the original 320 um `MPP2` to 5.6304 V with 240 um.
[HH sweep data](../sim/output_stage_sweep/results/20261226-8a84415eda0a/table.csv)

At 5.50 V a gate driven rail to rail has zero headroom against the
5.5 V terminal limit. The full-duration reference traces at `tt`, 27 °C
give peak absolute `VGD` on `MNX` of 5.630402 V on timing (`XENR`) and
5.652066 V on forced output (`XF0`). At each peak the drain `GNB` is
above supply and the gate `GN` is slightly below ground.

Over all 15 high-line points of grid P45 the worst reading is `VGD` on `MNX`,
with `GNB` above supply, at every point on both benches. The grid-wide worst is
5.641081 V on timing and 5.663755 V on forced output, both at `ff`, 125 C:
a miss against 5.5 V. [Per-point peaks](../sim/output_stage_sweep/records/20261229-eefc0fd-high-line-peaks.md)

Issue #34 tried one 40 µm NMOS capacitor from `ACT` to `GNB`. The peaks
fell to 5.620971 and 5.637618 V. SOA.1 still missed on both benches and
the capacitor itself added above-limit readings. The schematic retains the
reference circuit. The [comparison record](../sim/output_stage_sweep/records/20261229-3829014-high-line.md)
gives the simultaneous node voltages and hashes for all four runs.

[DR-0004](../spec/decision-records/DR-0004-soa1-high-line.md) proposes
keeping the SOA.1 terminal checks at high line. The disposition on #34 was
auto-selected and awaits operator confirmation. Until ratification, #7
reports each integrated point with an above-bound reading as a miss. Its
zero-violation criterion remains unmet while any remain.

### Measured sizing trade at `GNB`

The [sizing sweep](../sim/output_stage_sweep/README.md) (#26) ran 37 design
points at HH and N0. Its probe compared three designs at six PVT conditions.
The selected point reduces `MPP2` from 320 to 240 um with `MPP1` at 8 um
and `MPX` at 3 um. The full-duration N0 timing and forced-output benches
pass. At N0 the resize costs 0.65 ns of minimum dead time (3.370 to
2.719 ns). At HH it costs 0.64 ns (3.274 to 2.637 ns).

At ff, -40 C, 5.50 V the full-duration bench measured 2.233 ns across the
data and enable edges with zero overlaps. That leaves 0.233 ns above the
proposed 2 ns DT.1 floor at this point. The same run recorded 111 SOA.1
violations and zero SOA.3 violations. Over the full grid (#27) the minimum
is 2.151 ns at `ss`, -40 C, 5.50 V; the margin under mismatch (#8) remains
open.
[Cold-corner record](../sim/output_stage/records/20261226-074108-56ba64a.md)

- On an `IN` fall `GP` rises at 0.84 V/ns through `MPP1` in the original
  design. The ramp drives about 90 uA through the off-state drain-gate
  capacitance of the 320 um `MPP2` into `GNB`. That current drops about
  0.15 V across `MPX`'s on-resistance (about 1.7 kΩ). The `GNB` excursions
  at `MPX` widths of 1.5, 3, 4.5, 10 and 40 um are 276, 151, 101, 46
  and 16 mV, respectively.
- **A capacitor gives a small reduction.** 160 um of MOS capacitance
  tied to `VDDH` lower the peak by 5 mV and add two SOA.1 readings of their
  own per instance (117 against 111).
- **Widening `MPX` trades excursion against DT.1.** At 4.5 um the peak is
  5.601 V at HH and the dead time falls to 1.989 ns at ff, -40 C, 5.50 V.
  At 6 um alone, dead time is already 1.975 ns at HH.
- **Other terminals and timing set limits.** At the original HH point,
  `GPM` goes 69 mV below ground and `N1` moves 37 mV. At HH, 28 of the
  37 sweep rows have 111 readings above 5.5 V, three have 115, and six have
  117. The minimum peak is 5.5558 V with 0.919 ns of dead time. Reducing
  `MPP1` to 4 um yields 5.582 V at HH and misses TIM.4 at N0 with
  9.262 ns against 5 ns.

### NC-3: the known-bad variant fails

The [NC-3 record](../sim/output_stage_nc3/records/20261226-071909-37886bd.md)
uses the same edge train and output devices with two inverters in place of
the cross-coupled feedback. Dead time reaches −3.53 ns, with two overlapping
transitions. Falling-edge `Q_ST` reaches 0.683 nC against the 0.25 nC limit.
The pull-down conducts up to 1.13957 times `C_LOAD × VDDH`, exceeding the
1.02 upper bound.

## Over grid P45 (issue #27)

The three benches are recorded at every point of grid P45 (process {`tt`,
`ff`, `ss`, `fs`, `sf`} x {-40, 27, 125} C x `VDDH` {4.50, 5.00, 5.50} V)
on the netlist above (DUT SHA-256 `eef4d995…`), through the batch fleet with
the full-duration benches unchanged: the [timing record](../sim/output_stage/records/20261226-091420-5c72c9b.md)
(`output_stage`), the [forced-output record](../sim/output_stage_forced/records/20261226-095524-b3d754a.md)
and the [NC-3 record](../sim/output_stage_nc3/records/20261226-095524-b3d754a.md).
Each names the library file and its SHA-256, the `SOURCES` line, the fleet
job and the worker's PDK stamp, and every point's deck, log and trace digest.
They are component evidence against the proposed limits, graded every point
against the every-point column of spec section 4 and N0 against the N0
column; they do not grade the integrated driver (#7). `harness.output_stage
render` and `collect` are the path ([`sim/README.md`](../sim/README.md)).

**Worst value and its corner.** Each row is the worst of the 45 points in
the direction of its bound; the N0 column is the same point as the table above.

| Row | Bound, every point | N0 | Worst over P45 | At |
|---|---|---|---|---|
| TIM.1 `t_pd`, worst data edge | <= 50 ns | 11.838 ns | 15.314 ns | `ss`, 125 C, 4.50 V |
| TIM.2 `t_r` into 1.0 nF | <= 40 ns | 9.020 ns | 11.929 ns | `ss`, 125 C, 4.50 V |
| TIM.3 `t_f` into 1.0 nF | <= 40 ns | 8.026 ns | 10.687 ns | `fs`, 125 C, 4.50 V |
| TIM.4 data delay mismatch | <= 10 ns | 4.075 ns | 5.562 ns | `fs`, 125 C, 4.50 V |
| DT.1 minimum dead time | >= 2 ns | 2.719 ns | 2.151 ns | `ss`, -40 C, 5.50 V |
| ST.1 `Q_ST`, larger direction | <= 0.25 nC | 0.00356 pC | 0.05312 pC | `ff`, 125 C, 5.50 V |
| Hold-low, `OUT` peak with `EN` at 0 V | < 0.2 V | 9.23e-09 V | 1.49e-07 V | `fs`, 125 C, 5.50 V |
| SOA.1 readings above the limits | 0 | 0 | 111 | every 5.50 V point |
| SOA.3 readings outside the rails | 0 | 0 | 0 | every point |
| DRV.2 `I_PK,SRC` | >= 0.15 A | 0.658045 A | 0.465339 A | `ss`, 125 C, 4.50 V |
| DRV.3 `I_PK,SNK` | >= 0.12 A | 0.599381 A | 0.420168 A | `fs`, 125 C, 4.50 V |
| DRV.4 `R_ON,P` | <= 20 ohm | 4.50 ohm | 5.86 ohm | `ss`, 125 C, 4.50 V |
| DRV.5 `R_ON,N` | <= 20 ohm | 4.40 ohm | 5.75 ohm | `fs`, 125 C, 4.50 V |

Every timing, dead-time, charge, hold-low and drive row passes at every
point. **SOA.1 misses at every 5.50 V point**, 15 of 45, with 111 readings
each in the timing bench and 119 in the forced bench; the 4.50 V and 5.00 V
points have none. That is the HH miss of the previous section at every
corner, so it persists across the grid (#15); SOA.3 passes everywhere. The
[high-line peak record](../sim/output_stage_sweep/records/20261229-eefc0fd-high-line-peaks.md)
(#34) gives each point's worst voltage and node. The grid-wide worst is `GNB`
at `ff`, 125 C, 5.50 V: 5.641081 V on timing and 5.663755 V on forced output,
both misses.

Read against the N0 bounds, TIM.4 would also miss away from N0: at 125 C the
data delay mismatch is 5.17 to 5.56 ns at the `tt`, `ff`, `ss` and `fs`
corners, all three supplies. The every-point bound is 10 ns, so those are not
spec misses; they are recorded as information in the timing record.

**The N0-to-worst ratio against the 2x estimate (spec section 7, item 3).**
The spec's 2x is the step between the N0 bound and the every-point bound.
The measured step from N0 to the worst point is smaller for every timing
row, so the every-point bound keeps at least 44 % of its value in hand at
the worst corner.

| Timing row | N0 | Worst over P45 | Worst / N0 | Bound at N0 | Bound every point | Margin at the worst point |
|---|---|---|---|---|---|---|
| TIM.1 `t_pd` | 11.838 ns | 15.314 ns (`ss`, 125 C, 4.50 V) | 1.29 | 25 ns | 50 ns | 69 % |
| TIM.2 `t_r` | 9.020 ns | 11.929 ns (`ss`, 125 C, 4.50 V) | 1.32 | 20 ns | 40 ns | 70 % |
| TIM.3 `t_f` | 8.026 ns | 10.687 ns (`fs`, 125 C, 4.50 V) | 1.33 | 20 ns | 40 ns | 73 % |
| TIM.4 mismatch | 4.075 ns | 5.562 ns (`fs`, 125 C, 4.50 V) | 1.37 | 5 ns | 10 ns | 44 % |

DT.1 moves the other way: the minimum is 0.79 of N0, 2.151 ns at `ss`, -40 C,
5.50 V, with 0.151 ns above the 2 ns floor. The full-duration bench puts the
worst dead time at the slow corner, not at `ff` as the compressed-stimulus
probe did. Under mismatch that margin is #8's to measure.

**NC-3 over the grid.** The known-bad variant fails DT.1, the overlap check
or ST.1 at all 45 points: dead time is -4.48 ns (`ss`, 125 C, 4.50 V) to
-2.93 ns (`ff`, -40 C, 5.50 V), the gate drives overlap twice at every
point, and `Q_ST` on the falling edge reaches 0.828 nC against 0.25 nC.

**Agreement with the single-point records.** The grid's N0, HH (`tt`, 27 C,
5.50 V) and cold (`ff`, -40 C, 5.50 V) points read as the earlier records of
this netlist, `20261226-071909-37886bd`, `20261226-071910-37886bd` and
`20261226-074108-56ba64a`, to within 0.2 % on every row and exactly on every
count; `sim/tests/test_output_stage.py` holds the records to it.

The timing record's first 23 units ran in an earlier fleet job than the
other 22: the first submission was refused fleet capacity for its second
shard, and `klt sim --resume` reused the finished units. The record says so.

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

Mismatch Monte Carlo evidence, the integrated driver and its own grid,
layout, DRC, LVS, and the electromigration and latch-up rows belong to #7, #8
and later issues.
