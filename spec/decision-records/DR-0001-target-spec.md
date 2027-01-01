# DR-0001: Target specification for the 5 V gate driver

- **Status**: RATIFIED in part, for the rows DR-0003 D1 lists; its decisions
  on every other row remain proposed. DR-0003 D4 supersedes parts of D4 and D6
- **Date**: 2026-12-19
- **Author**: Builder agent, issue #1
- **Decides**: every row of [`spec/target-spec.md`](../target-spec.md)

## Status notes

The status above covers only the rows that
[DR-0003](DR-0003-ratification-scope.md) puts forward, and takes effect when
the head carrying it is merged through the procedure in `CLAUDE.md`. Its text
on a row still `proposed` is not binding. Append-only: a later record
supersedes a row, never an edit.

## Context

Issue #1 asks for an evidence-backed target specification and device SOA
mapping for a 5 V CMOS gate driver on `sky130A`. The repo is pre-schematic and
has no `sim/` record, so nothing here rests on this block's own simulation.
The record stands on four kinds of input, each read on 2026-12-19:

- the SkyWater device pages, the `sky130_fd_io` user guide and the periphery
  rules [W1–W3];
- the installed models at open_pdks `f6eeac7…`, read directly [L1];
- `2AMLogic/gf180-gate-driver`'s specification and decision records [G1],
  read as the block class's lessons;
- a single-corner screening probe on the installed models (Appendix B).

Source tags ([W1], [L1]…) are those of §9 of the spec.

The probe is not evidence: one corner, ideal gate drives, no pre-driver, no
parasitics. It exists so the drive-strength rows cite something checkable
rather than a guess, the same role `sky130-ldo`'s DR-003 gives its screening
deck. No spec row is a measured result.

## Decisions

### D1 — Scope and interface

Single low-side channel, non-inverting, ports `VDDH` `VDDL` `GND` `IN` `OUT`,
one ground.

- Half-bridge with a floating high side stays out (the README already
  excludes it): a bootstrap domain and inter-channel dead-time are a second
  design, not a second row.
- Inverting polarity or an enable pin solves nothing for a single channel.
- gf180 split its ground into `GND_LOGIC` and `GND_DRV` at the pads. The
  sky130 substrate is common and `2AMLogic/sky130-io-ring` chose one `VSS`;
  return-path segregation is an integration matter, so this block exposes one
  `GND` and its testbench ties the returns at a star point.

### D2 — Supplies and grid

`VDDL` 1.8 V ± 10 %, `VDDH` 5.0 V ± 10 %, −40…125 °C, grid P45 with the two
rails moving together.

- **`VDDH,max` is the 5 V devices' gate limit.** 5.50 V equals the 5.5 V
  `VGS` validity of `*_g5v0d10v5`, so the output stage's gates have zero
  margin at HH. gf180 had a 6 V stretch rail above its 5.5 V nominal maximum
  and still needed seven records (0003, 0005…0007, 0013…0015) to bound its
  overshoot exceptions; here the excursion is declared up front, as SOA.3.
- **`VDDL,max` is 30 mV past the 1.8 V devices' limit.** 1.98 V against 1.95 V
  validity, and against the foundry's 1.60…1.95 V LV rail [W2]. The issue
  says ± 10 %, so the draft keeps it and bounds the excess in SOA.2. Capping
  `VDDL` at 1.95 V is the cleaner alternative and is left to the reviews
  (open item 1).
- A full 3 × 3 supply factorial would make 135 points and 27,000 MC runs per
  testbench. P45 keeps 45 and adds the two cross pairs only for the rows that
  read both rails.

### D3 — Device choice

`nfet_g5v0d10v5` and `pfet_g5v0d10v5` for everything on `VDDH`; `nfet_01v8` and
`pfet_01v8` for the `VDDL` input domain, clamped under SOA.2.

- **Rejected: `g5v0d16v0`, `nfet_20v0`.** Their extra drain rating is unused at
  5.5 V, their models are composite subcircuits, and their pages say "subject
  to SOA limitations" without quantifying it.
- **Rejected: `nfet_05v0_nvt`.** Valid to 5.5 V on the drain, so no margin at
  HH; a native threshold near 0.1 V cannot hold `OUT` off.
- **Rejected: building the input stage from 5 V devices** to avoid 1.8 V
  devices altogether. In the legacy binned set the NMOS mobility parameter at
  L = 0.5 µm spans 0.003…0.050 m²/V·s across sections, which leaves an input
  trip point at 1.62 V undefined by corner.
- **The PDK publishes validity, not ratings** (§3.1 of the spec). The spec
  says so in as many words rather than borrowing a stress number.

### D4 — Terminal rules

SOA.1…SOA.3 use model validity as the ceiling and declare the two excursions
this block cannot avoid: the rail-tracking 1.8 V nodes at 1.98 V (30 mV) and
`VDDH`-domain overshoot up to 0.20 V (provisional).

- Inventing a stress limit was rejected: none is published, and a number
  without a source is what the spec's own rules forbid.
- Omitting SOA rows was rejected: gf180's three overshoot exceptions arose
  from exactly this interface.

### D5 — Drive strength and edge times, made consistent

The README draft asked for ≥ 150 mA source and ≥ 200 mA sink *and* 10…90 %
edges ≤ 20 ns into 1 nF. Those cannot both hold: a 20 ns edge on 5 V needs
200 mA of average current before any sag. The probe (Appendix B) gives
`I_PK,SRC·t_r ≈ 5.9 A·ns` and `I_PK,SNK·t_f ≈ 4.7 A·ns` at the nominal point,
so the draft's pair produces a 39 ns rise and a 23 ns fall. The spec keeps
the issue's edge times and raises the currents:

| Row | Draft | This spec at N0 | Why |
|---|---|---|---|
| `I_PK,SRC` | ≥ 0.15 A | ≥ 0.30 A (stretch 0.45 A) | 5.9 A·ns / 20 ns, rounded |
| `I_PK,SNK` | ≥ 0.20 A | ≥ 0.25 A (stretch 0.40 A) | 4.7 A·ns / 20 ns, rounded |
| `t_pd`, `t_r`, `t_f` | 25 / 20 / 20 ns at nominal | same at N0; 50 / 40 / 40 ns any point | the issue's numbers, plus an all-corner guarantee |
| stretch timing | 15 / 12 / 12 ns | same; 30 / 24 / 24 ns any point | |

The draft's source current was the lower of the two; on sky130 the pull-up is
the side that needs more, because its knee voltage (1.7 V) exceeds the NMOS's
(1.1 V) and its edge has the longer resistive tail.

- Keeping the draft currents and relaxing the edges (39 / 23 ns) was the
  other coherent choice. It was not taken because the edge times are what the
  converter sees, and because 0.3 A costs about 1.3 mm of output-device width
  (`W_P` ≈ 0.9 mm, `W_N` ≈ 0.4 mm at N0), a small part of the area budget.
- Making 20 ns an all-corner bound needs about twice the current again and
  moves the draft's numbers further than the inconsistency requires.

Sizing follows the installed models, which give 0.36 (NMOS) and 0.34 (PMOS)
of the published e-test saturation currents (Appendix A.3). If silicon
behaves like the table, the output stage is about three times larger than it
needs to be; that is the safe direction for drive strength.

### D6 — UVLO window and the cold-corner proof

Rising threshold 3.6…4.3 V, hysteresis ≥ 150 mV, and a statistical ceiling of
4.40 V at three sigma above the mean at every grid point. The proof in §5 of
the spec has three steps:

1. **A threshold-derived reference is excluded by arithmetic.** Published
   thresholds plus the models' `kt1` put the cold-high to hot-low ratio at
   1.81; the window allows 1.19. Centred at 3.95 V such a reference releases
   at 4.96 V on the cold corner, above the 4.50 V low line — the gf180
   failure (5.115 V at its slow, −40 °C corner), arrived at from the
   published table and the model card.
2. **A bandgap-type reference fits.** gf180's `Vbe`/`dVbe` candidate held its
   trip level within about ±1.3 % over 15 corners; the budget needs ±6.3 %.
3. **Mismatch is where it is lost.** The budget allows 67 mV of per-point
   sigma at the trip point; gf180's candidate had 0.47…0.57 V because an
   amplifier offset was amplified ten times. Hence the offset-gain table and
   the UVL.3 ceiling, which is graded, not advisory.

UVL.4 is a functional check of the same failure — at `VDDH` = 4.50 V the
output must follow `IN` at every point and in every MC sample — so the
cold-corner claim does not rest on the statistics alone. UVL.8 and the
legacy-library cross-check follow from two more gf180 lessons: a `Vbe`/`dVbe`
core has a dead state that releases the output, and two model sets in one
build disagree on which NMOS corner has the high threshold (Appendix A.2).

- Widening the window was rejected: the 4.50 V floor is fixed by the supply
  tolerance, and gf180's records show a wider band hides the unsafe direction.
- Grading nominal corners only was rejected: gf180's candidate passed all 15
  nominal corners (record 0024) and still failed mismatch by a factor of ten
  (record 0025).

### D7 — Dead-time and shoot-through

One output channel still has a crowbar path through its own pull-up and
pull-down, so DT.1 (dead-time ≥ 2 ns) and ST.1 (≤ 0.25 nC per edge) exist,
both provisional. gf180 deferred dead-time because it had no second channel.

- A `Q_ST` row alone would be sufficient in principle; the dead-time floor is
  kept because it is what holds `Q_ST` under mismatch, and because the issue
  names it.

### D8 — Verification conditions

P45, 200 mismatch runs per point, zero observed violations for functional
rows, the UVLO ceiling at 3·`sigma_upper`, the determinism and known-bad
controls, and a provenance line per record.

- A 3-sigma criterion on every row was rejected: 200 runs cannot support it
  for nine limits at once, and "no sample violates" is checkable by hand.
- The 2× step from N0 to any-point bounds is an estimate; #2's first full
  grid replaces it by record (open item 3).

### D9 — Quiescent current, area, area efficiency

`I_VDDH` ≤ 80 µA and `I_VDDL` ≤ 10 µA as in the draft, now required at every
grid point and in both `IN` states, because leakage and reference bias move
with temperature. gf180's UVLO with a `Vbe`/`dVbe` reference drew 34.8 µA in
total, 7.9 µA of it in the reference and its amplifier (record 0024), so
80 µA is feasible but leaves little room for a static-current level shifter.
`Area` keeps the draft's bounds. `Area-Eff` follows the program convention
[S1]: hard bounds on unambiguous waste, and no utilization floor until a
`klt economy` run exists.

### D10 — Negative controls

NC-1…NC-6 in §6 of the spec, each with a known-bad variant that must fail.
NC-6 replays the gf180 cold-corner lock-out as a regression.

## Consequences

- Issue #2 can write testbenches against a fixed interface and fixed rows.
  It must add `sim/pdk.json` and `sim/toolchain.json` at the pin in §2 of the
  spec, and build six controls and two MC controls before any record counts.
- Handed to design, unsettled: the UVLO reference topology with its offset-gain
  table and start-up path; output-stage sizing (about 0.9 mm of pull-up and
  0.4 mm of pull-down width at N0 for the target rows, roughly twice that for
  corner margin); the dead-time generator; the `VDDL`-absent pull-down.
- Cost: 9,000 MC runs per testbench, and two model libraries for the UVLO
  rows.
- The README's draft table stays as it is until the later pull request
  replaces it; where the two differ, this record's D5 table says why.
- Every provisional bound (spec §7, item 4) is expected to be superseded by a
  record carrying evidence. That is the intended path, not a defect.
- Not settled here: the seven open items in the spec.

## Appendix A — Device audit data

### A.1 Model validity, as published [W1]

| Device | `VDS` (V) | `VGS` (V) | `VBS` (V) |
|---|---|---|---|
| `nfet_01v8` | 0…1.95 | 0…1.95 | +0.3…−1.95 |
| `pfet_01v8` | 0…−1.95 | 0…−1.95 | −0.1…+1.95 |
| `nfet_03v3_nvt` | 0…3.3 | 0…3.3 | 0…−3.3 |
| `nfet_05v0_nvt` | 0…5.5 | 0…5.5 | +0.3…−5.5 |
| `nfet_g5v0d10v5` | 0…11.0 | 0…5.5 | 0…−5.5 |
| `pfet_g5v0d10v5` | 0…−11.0 | 0…−5.5 | 0…+5.5 |
| `nfet_g5v0d16v0` | 0…16 at `VGS` = 0; 0…11 conducting | 0…5.5 | 0…−2.0 |
| `pfet_g5v0d16v0` | 0…−16 at `VGS` = 0; 0…−10 conducting | 0…−5.5 | 0…+2.0 |
| `nfet_20v0` | 0…22 | 0…5.5 | 0…−2.0 |
| ESD `*_g5v0d10v5` NMOS | 0…11.0 | 0…5.0 | 0…−5.5 |
| `pnp_05v5` | `VCE`, `VBE` magnitudes 0…5.0; `ICE` 0.01…10 µA/µm² | | |
| junction diodes, MIM | 0…5.0 | | |

Diode reverse breakdown is an e-test figure only (N+ 11.7 V, 10.7…14.0 V).

### A.2 Threshold and mismatch, by model set

NMOS threshold of `nfet_g5v0d10v5` near 7/0.5, highest and lowest section:

| Source | Highest | Lowest | Note |
|---|---|---|---|
| published e-test `VTXNS50H` [W1] | `fs` 0.933 V | `sf` 0.711 V | `tt` 0.822 V |
| continuous set, `sw_vth0` skew | `fs` +0.045 V | `sf` −0.045 V | same order as the table |
| legacy set, `vth0` at L = 0.5…0.6 µm | `sf` 0.992 V | `fs` 0.685 V | reversed |

The PMOS ordering (`sf` highest, `fs` lowest) agrees in all three. No spec
row or design choice may infer the binding corner from the section letters.

Mismatch coefficients in the continuous set (`continuous/models_global.spice`),
drawn as `coef/sqrt(L·W·mult)` per instance with `MC_MM_SWITCH=1`:

| Family | Coefficient | SkyWater's label |
|---|---|---|
| `nfet_g5v0d10v5` threshold | 8.2 mV·µm | "data 11.6/sqrt(2)" |
| `pfet_g5v0d10v5` threshold | 12 mV·µm | "estimated, was zero" |
| `nfet_01v8`, `pfet_01v8` threshold | 3.36, 5.86 mV·µm | none |
| `res_high_po`, `res_xhigh_po`, `res_generic_po` | 2.06 %, 4.64 %, 12 %·µm | "data", "based on data", none |
| `res_iso_pw` | 1 %·µm | "estimated" |
| MIM | 0.47 %·µm | "CBCM data" |
| `pnp_05v5` `bf`, `is` | 5.5 %, 1.7 % | none |

The legacy set's `*__mismatch.corner.spice` gives the 5 V devices `vth0_slope`
= 0 (NMOS `voff` 0.13 V·µm, `nfactor` 0.12 µm, `toxe` 0.67…2.05 %·µm; PMOS
`voff` 0.009 V·µm, `nfactor` 0.02 µm, `toxe` 1.2…2.3 %·µm).

### A.3 Saturation current at 7/0.5, `tt`, 27 °C, `VGS` = `VDS` = 5 V

| | NMOS | PMOS |
|---|---|---|
| published `IDSNS50H` / `IDSPS50H` [W1] | 12.1 mA (1.73 mA/µm) | 7.02 mA (1.00 mA/µm) |
| continuous model | 4.33 mA | 2.38 mA |
| legacy model | 4.39 mA | 2.49 mA |

The published page states no bias for its current rows; the gap is open
item 6.

### A.4 Foundry supply ranges [W2]

LV digital supply 1.60…1.95 V (simulation range); I/O analog supply 1.65…5.5 V
(simulation range), 1.71…5.5 V continuous operating; `gpiov2` CMOS input
hysteresis 10 % over the supply range — the basis of IN.2.

## Appendix B — Screening probe (not evidence)

`ngspice -b`, one corner (`tt`, 27 °C, `VDDH` = 5.0 V), combined library at
`f6eeac7…`. A complementary pair of `nfet_g5v0d10v5` / `pfet_g5v0d10v5`, each
instance W = 100 µm in 10 fingers at L = 0.5 µm, `m` instances in parallel,
gates driven by ideal 0.5 ns edges with 2 ns break-before-make, into an ideal
1 nF. Measured: `I_PK` at the start of each edge, and 10 %…90 % time.
Deck sha256 `1bba1d92…`.

| `W_P` (µm) | `I_PK,SRC` (mA) | `t_r` (ns) | `W_N` (µm) | `I_PK,SNK` (mA) | `t_f` (ns) |
|---|---|---|---|---|---|
| 400 | 140 | 42.2 | 200 | 124 | 38.0 |
| 600 | 210 | 28.1 | 300 | 185 | 25.3 |
| 800 | 279 | 21.1 | 400 | 247 | 19.0 |
| 1000 | 349 | 16.9 | 500 | 309 | 15.2 |
| | | | 600 | 371 | 12.7 |

`I·t` is constant to 1 %: 5.9 A·ns on the rise, 4.7 A·ns on the fall, against
a 4 nC load charge. A DC companion run (circuit template sha256 `31937434…`,
once per library) gives the 0.62 and 0.34 mA/µm, 1.79 and 5.05 kΩ·µm, and
A.3's figures; the legacy library lands within 9 % on all of them. It also
confirms that an instance's `W` is its whole width and `nf` its finger
count.

Known optimism: ideal gates with no Miller coupling from `OUT`, no pre-driver,
no package or bond inductance, one corner, one temperature.

## Appendix C — Commercial benchmark [C1–C3]

| Part | Drive (source / sink) | `t_pd` typ | rise / fall typ | Supply | UVLO typ |
|---|---|---|---|---|---|
| TI UCC27517, single low-side | 4 A / 4 A at 12 V | 13 ns | 9 / 7 ns | 4.5…18 V | 4 V |
| TI UCC27524, dual low-side | 5 A / 5 A | 17 ns | 7 / 6 ns | 4.5…18 V | 4 V |
| TI UCC27611, single low-side | 4 A / 6 A | 14 ns | 9 / 5 ns | 4…18 V | 4 V |

All three hold the output low under UVLO and when the input floats; the load
for the edge times is not stated on the product pages. No spec number is
copied from them.
