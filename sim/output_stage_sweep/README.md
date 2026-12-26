# Output-stage `GNB` sizing sweep (issue #26)

The sizing sweep compares ways to reduce the `GNB` overshoot that breaks
SOA.1 at `VDDH` = 5.50 V. The tables use a compressed stimulus and the
output-stage bench's extractors. The full-duration bench records and the
selected sizing are linked from [the design note](../../design/output_stage.md).

## Result

- **The design adopts `p1_8_p2_240`.** Reducing `MPP2` from 320 to 240 um
  lowers the HH peak from 5.6507 to 5.6304 V, with 111 SOA.1 readings in
  both cases. The full-duration N0 timing and forced-output benches pass,
  with 2.719 ns minimum dead time at N0. At ff, -40 C, 5.50 V, the
  full-duration bench measured 2.233 ns with zero overlaps, 0.233 ns above
  the proposed DT.1 floor. SOA.1 failed with 111 readings. The minimum dead
  time across the full grid and under mismatch remains open.
  [Cold-corner record](../output_stage/records/20261226-074108-56ba64a.md)
- **SOA.1 at 5.50 V misses at all 37 design points.** There are 28 rows with
  111 violations, three with 115, and six with 117. The lowest worst reading
  is 5.5558 V (`MPX` 20 um, `MPP1` 16 um, `MPP2` 160 um), at 0.919 ns
  dead time.
- **DT.1 limits increases in `MPX` width.** Widening `MPX` from 3 to 4.5 um
  cuts 50 mV from the HH peak and costs 0.92 ns of dead time. Of the 20
  designs below 5.60 V at HH, 17 fall below 2 ns there. The `MPX`-only
  4.5 um design misses DT.1 at cold ff (1.989 ns). The `MPX`-only 6 um
  design misses DT.1 at all five cold HH conditions tested. The 6 um
  combinations with a capacitor or wider `MNX` passed the HH DT.1 screen
  by 0.111 ns and 0.006 ns, respectively. Their cold margins are unknown.
- **TIM.4 limits weakening `MPP1`.** At 4 um, the HH peak falls to 5.5821 V
  and the HH falling delay rises from 11.542 to 17.174 ns. The N0 delay
  mismatch is 9.262 ns against 5 ns. At HH the measured mismatch is
  9.143 ns against the 10 ns every-point target.

## What sets the excursion

The base trace shows a plateau, not a spike. On an `IN` fall `GP` rises at a
steady 0.84 V/ns for 7 ns through `MPP1` (8 um). That ramp drives the
off-state drain-gate capacitance of `MPP2` (320 um, about 107 fF) as a current
of about 90 uA into `GNB`, where it drops about 0.15 V across `MPX`'s
on-resistance (about 1.7 kΩ at 3 um). The plateau holds while the ramp does
and collapses with it. Three consequences, each measured:

1. The excursion scales approximately as 1/W(`MPX`), with 276 mV at
   1.5 um, 151 mV at 3 um, 101 mV at 4.5 um, 46 mV at 10 um and 16 mV at 40 um.
2. It scales with the `GP` ramp. A stronger `MPP1` makes it worse: 275 mV at
   16 um, 189 mV at 12 um. A weaker `MPP1` makes it better and the falling
   edge slower: 82 mV at 4 um, with `t_pd,HL` 17.2 ns.
3. A capacitor on `GNB` does not remove it, because the excursion follows the
   ramp's current rather than its voltage step. 160 um of MOS capacitance
   lower the peak by 5 mV (5.6507 to 5.6454 V) and lengthen the rising-edge
   dead time by 1.1 ns. A capacitor to `VDDH` also adds two SOA.1 readings
   per instance: its own `V_GS` is the whole rail whenever `GNB` is low, and
   `GNB` dips 4 mV below ground (117 readings against 111).

The same `MPX` resistance charges `GNB` into the 320 um gate of `MPP2`, which
is the rising-edge dead time. The rising edge is the shorter dead time
wherever the committed `MPP1` (8 um) is kept and `GNB` carries no capacitor of
40 um or more; the falling edge does not move with `MPX` (3.52 ns), it moves
with `MPP1`.

## Tables

Each row is one design point: the worst SOA.1 reading over the three bench
instances, the node it is attributed to, the count of readings above 5.5 V,
SOA.3 violations, the `GNB` peak, timing, TIM.4, dead time per edge, and the
larger `Q_ST`. The CSV `fails` column applies the N0 manifest checks at
every condition. For example, the TIM.4 flag uses 5 ns even at HH, where
the every-point target is 10 ns. The CSVs also list the other nodes beyond
the rails.

### Committed table: 37 points at tt, 27 C, 5.50 V and 5.00 V

`results/20261226-8a84415eda0a/`: `table.csv`, `report.json`, `request.json`.
Its `base` rows match the original 320 um `MPP2` HH and N0 records to the
table's precision. At HH the base has 111 readings, 5.6507 V, and 3.274 ns
of dead time. At N0 `t_pd`, `t_r`, and `t_f` are 11.906, 9.025, and
8.025 ns, with 3.370 ns of dead time.

**`MPX` width, 5.50 V (HH)**

| Point (`um`) | Worst V | Node | > 5.5 V | SOA.3 | `GNB` peak V | `t_pd` LH / HL ns | TIM.4 ns | `t_DT` LH / HL ns | `Q_ST` max pC | N0 screening flags |
|---|---|---|---|---|---|---|---|---|---|---|
| `MPX` 1.5 | 5.7764 | GNB | 111 | 111 | 5.7764 | 10.644 / 11.537 | 0.893 | 5.846 / 3.522 | 0.00856 | SOA.1, SOA.3 |
| `MPX` 2 | 5.7168 | GNB | 111 | 56 | 5.7168 | 9.274 / 11.537 | 2.264 | 4.505 / 3.521 | 0.00856 | SOA.1, SOA.3 |
| `MPX` 3 (original) | 5.6507 | GNB | 111 | 0 | 5.6507 | 8.031 / 11.542 | 3.511 | 3.274 / 3.520 | 0.00604 | SOA.1 |
| `MPX` 4.5 | 5.6012 | GNB | 111 | 0 | 5.6012 | 7.108 / 11.542 | 4.433 | 2.358 / 3.519 | 0.00798 | SOA.1 |
| `MPX` 6 | 5.5762 | GNB | 111 | 0 | 5.5762 | 6.723 / 11.545 | 4.822 | 1.975 / 3.520 | 0.00823 | DT.1, SOA.1 |
| `MPX` 10 | 5.5675 | GPM | 111 | 0 | 5.5459 | 6.236 / 11.547 | 5.310 | 1.491 / 3.522 | 0.00622 | TIM.4, DT.1, SOA.1 |
| `MPX` 20 | 5.5681 | GPM | 111 | 0 | 5.5228 | 5.867 / 11.554 | 5.687 | 1.120 / 3.526 | 0.00573 | TIM.4, DT.1, SOA.1 |
| `MPX` 40 | 5.5658 | GPM | 111 | 0 | 5.5159 | 5.690 / 11.562 | 5.872 | 0.942 / 3.534 | 0.00793 | TIM.4, DT.1, SOA.1 |

From 10 um up the worst reading is no longer `GNB`: it is `|V_GS|` of `MNP1`
at 5.5666 V, `GNB` at 5.497 V against `GPM` kicked 69 mV below ground. The
faster `GNB` also shortens `t_pd,LH` until TIM.4 (5 ns at N0) fails.

**`MPX` width, 5.00 V (N0)**

| Point (`um`) | Worst V | Node | > 5.5 V | SOA.3 | `GNB` peak V | `t_pd` LH / HL ns | TIM.4 ns | `t_DT` LH / HL ns | `Q_ST` max pC | N0 screening flags |
|---|---|---|---|---|---|---|---|---|---|---|
| `MPX` 1.5 | 5.2490 | GNB | 0 | 106 | 5.2489 | 11.090 / 11.900 | 0.810 | 5.995 / 3.501 | 0.00395 | SOA.3 |
| `MPX` 4.5 | 5.0909 | GNB | 0 | 0 | 5.0909 | 7.482 / 11.909 | 4.428 | 2.438 / 3.500 | 0.00327 | none |
| `MPX` 6 | 5.0684 | GNB | 0 | 0 | 5.0684 | 7.079 / 11.909 | 4.830 | 2.039 / 3.501 | 0.00377 | none |
| `MPX` 10 | 5.0642 | GPM | 0 | 0 | 5.0413 | 6.576 / 11.912 | 5.337 | 1.540 / 3.502 | 0.00422 | TIM.4, DT.1 |
| `MPX` 20 | 5.0650 | GPM | 0 | 0 | 5.0218 | 6.194 / 11.919 | 5.725 | 1.157 / 3.508 | 0.00383 | TIM.4, DT.1 |
| `MPX` 40 | 5.0664 | GPM | 0 | 0 | 5.0178 | 6.011 / 11.932 | 5.922 | 0.972 / 3.517 | 0.00386 | TIM.4, DT.1 |

**`MPP1` / `MPP2` split, 5.50 V (`MPX` 3 um)**

| Point (`um`) | Worst V | Node | > 5.5 V | SOA.3 | `GNB` peak V | `t_pd` LH / HL ns | TIM.4 ns | `t_DT` LH / HL ns | `Q_ST` max pC | N0 screening flags |
|---|---|---|---|---|---|---|---|---|---|---|
| `MPP1` 16 / `MPP2` 320 | 5.7749 | GNB | 111 | 56 | 5.7748 | 8.032 / 8.550 | 0.518 | 3.275 / 2.251 | 0.00006 | SOA.1, SOA.3 |
| `MPP1` 12 / `MPP2` 240 | 5.6894 | GNB | 111 | 0 | 5.6894 | 7.386 / 9.498 | 2.112 | 2.638 / 2.650 | 0.00061 | SOA.1 |
| `MPP1` 8 / `MPP2` 240 | 5.6304 | GNB | 111 | 0 | 5.6304 | 7.385 / 11.475 | 4.089 | 2.637 / 3.489 | 0.00592 | SOA.1 |
| `MPP1` 8 / `MPP2` 160 | 5.6088 | GNB | 111 | 0 | 5.6088 | 6.752 / 11.411 | 4.659 | 2.011 / 3.458 | 0.00427 | SOA.1 |
| `MPP1` 8 / `MPP2` 80 | 5.5858 | GNB | 111 | 0 | 5.5858 | 6.138 / 11.346 | 5.208 | 1.406 / 3.427 | 0.00552 | TIM.4, DT.1, SOA.1 |
| `MPP1` 8 / `MPP2` 40 | 5.5954 | GNB | 111 | 0 | 5.5735 | 5.861 / 11.313 | 5.452 | 1.130 / 3.412 | 0.00315 | TIM.4, DT.1, SOA.1 |
| `MPP1` 4 / `MPP2` 320 | 5.5821 | GNB | 111 | 0 | 5.5821 | 8.031 / 17.174 | 9.143 | 3.274 / 6.028 | 0.13328 | TIM.4, SOA.1 |
| `MPP1` 16 / `MPP2` 160 | 5.7079 | GNB | 111 | 20 | 5.7078 | 6.752 / 8.486 | 1.734 | 2.012 / 2.220 | 0.00004 | SOA.1, SOA.3 |
| `MPP1` 24 / `MPP2` 80 | 5.7430 | GNB | 111 | 28 | 5.7429 | 6.140 / 7.500 | 1.360 | 1.409 / 1.799 | 0.00002 | DT.1, SOA.3, SOA.1 |

Shrinking `MPP2` lowers the excursion less than 1/W(`MPX`) does and costs the
falling-edge dead time as well, because a smaller `MPP2` loads `GP` less.

**MOS capacitor on `GNB`, 5.50 V (`MPX` 3 um)**

| Point (`um`) | Worst V | Node | > 5.5 V | SOA.3 | `GNB` peak V | `t_pd` LH / HL ns | TIM.4 ns | `t_DT` LH / HL ns | `Q_ST` max pC | N0 screening flags |
|---|---|---|---|---|---|---|---|---|---|---|
| 10 um to `VDDH` | 5.6504 | GNB | 117 | 0 | 5.6503 | 8.101 / 11.542 | 3.441 | 3.343 / 3.520 | 0.00847 | SOA.1 |
| 40 um to `VDDH` | 5.6494 | GNB | 117 | 0 | 5.6493 | 8.309 / 11.540 | 3.231 | 3.551 / 3.520 | 0.00598 | SOA.1 |
| 160 um to `VDDH` | 5.6454 | GNB | 117 | 0 | 5.6454 | 9.141 / 11.539 | 2.398 | 4.380 / 3.520 | 0.00843 | SOA.1 |
| 10 um to `GND` | 5.6501 | GNB | 115 | 0 | 5.6501 | 8.104 / 11.540 | 3.436 | 3.346 / 3.520 | 0.00843 | SOA.1 |
| 40 um to `GND` | 5.6484 | GNB | 115 | 0 | 5.6484 | 8.321 / 11.540 | 3.219 | 3.562 / 3.520 | 0.00598 | SOA.1 |
| 160 um to `GND` | 5.6416 | GNB | 115 | 0 | 5.6416 | 9.183 / 11.540 | 2.357 | 4.420 / 3.520 | 0.00852 | SOA.1 |

**Combinations, 5.50 V**

| Point (`um`) | Worst V | Node | > 5.5 V | SOA.3 | `GNB` peak V | `t_pd` LH / HL ns | TIM.4 ns | `t_DT` LH / HL ns | `Q_ST` max pC | N0 screening flags |
|---|---|---|---|---|---|---|---|---|---|---|
| `MPX` 6, `MPP1` 8 / `MPP2` 160 | 5.5650 | GPM | 111 | 0 | 5.5538 | 6.086 / 11.413 | 5.327 | 1.350 / 3.458 | 0.00384 | TIM.4, DT.1, SOA.1 |
| `MPX` 6, `MPP1` 8 / `MPP2` 80 | 5.5736 | GNB | 111 | 0 | 5.5417 | 5.790 / 11.345 | 5.555 | 1.056 / 3.427 | 0.00567 | TIM.4, DT.1, SOA.1 |
| `MPX` 6, `MPP1` 16 / `MPP2` 160 | 5.6057 | GNB | 111 | 0 | 5.6057 | 6.087 / 8.488 | 2.401 | 1.351 / 2.221 | 0.00004 | DT.1, SOA.1 |
| `MPX` 6, 40 um to `VDDH` | 5.5758 | GNB | 117 | 0 | 5.5758 | 6.860 / 11.545 | 4.685 | 2.111 / 3.520 | 0.00592 | SOA.1 |
| `MPX` 6, `MNX` 20 | 5.5761 | GNB | 111 | 0 | 5.5761 | 6.755 / 11.548 | 4.793 | 2.006 / 3.524 | 0.00520 | SOA.1 |
| `MPX` 10, `MPP1` 8 / `MPP2` 160 | 5.5653 | GPM | 111 | 0 | 5.5320 | 5.844 / 11.413 | 5.569 | 1.106 / 3.460 | 0.00388 | TIM.4, DT.1, SOA.1 |
| `MPX` 10, `MPP1` 8 / `MPP2` 80 | 5.5738 | GNB | 111 | 0 | 5.5247 | 5.659 / 11.349 | 5.690 | 0.924 / 3.429 | 0.00467 | TIM.4, DT.1, SOA.1 |
| `MPX` 10, `MPP1` 16 / `MPP2` 160 | 5.5635 | GNB | 111 | 0 | 5.5635 | 5.846 / 8.490 | 2.644 | 1.108 / 2.222 | 0.00005 | DT.1, SOA.1 |
| `MPX` 10, 40 um to `VDDH` | 5.5669 | GPM | 117 | 0 | 5.5458 | 6.321 / 11.547 | 5.227 | 1.575 / 3.522 | 0.00786 | TIM.4, DT.1, SOA.1 |
| `MPX` 10, `MNX` 30 | 5.5665 | GPM | 111 | 0 | 5.5459 | 6.283 / 11.558 | 5.276 | 1.533 / 3.529 | 0.00687 | TIM.4, DT.1, SOA.1 |
| `MPX` 20, `MPP1` 8 / `MPP2` 160 | 5.5658 | GPM | 111 | 0 | 5.5197 | 5.656 / 11.419 | 5.763 | 0.917 / 3.464 | 0.00451 | TIM.4, DT.1, SOA.1 |
| `MPX` 20, `MPP1` 8 / `MPP2` 80 | 5.5728 | GNB | 111 | 0 | 5.5188 | 5.548 / 11.352 | 5.804 | 0.813 / 3.433 | 0.00569 | TIM.4, DT.1, SOA.1 |
| `MPX` 20, `MPP1` 16 / `MPP2` 160 | 5.5558 | GNB | 111 | 0 | 5.5316 | 5.658 / 8.495 | 2.837 | 0.919 / 2.228 | 0.00004 | DT.1, SOA.1 |
| `MPX` 20, 40 um to `VDDH` | 5.5651 | GPM | 117 | 0 | 5.5228 | 5.906 / 11.549 | 5.643 | 1.159 / 3.525 | 0.00805 | TIM.4, DT.1, SOA.1 |

### Committed table: corner probe of the dead time

`results/20261226-b236c67bec54/` contains 18 runs across six distinct PVT
conditions. Each condition compares the original design with two `MPX`-only
variants, 4.5 and 6 um. The probe covers five process corners at -40 C,
5.50 V, and one condition at ss, 125 C, 4.50 V. Each row uses the compressed
stimulus and N0 screening limits. DT.1, ST.1 and the SOA rows use the same
bounds at every point.

**Minimum `t_DT`, ns (LH / HL), 5.50 V, -40 C**

| Point | tt | ff | fs | sf | ss | ss, 125 C, 4.50 V |
|---|---|---|---|---|---|---|
| `MPX` 3 (original) | 2.817 / 2.923 | 2.766 / 2.913 | 2.838 / 3.019 | 2.800 / 2.828 | 2.662 / 2.937 | 4.303 / 4.641 |
| `MPX` 4.5 | 2.036 / 2.922 | 1.989 / 2.911 | 2.061 / 3.019 | 2.016 / 2.829 | 2.086 / 2.937 | 3.219 / 4.641 |
| `MPX` 6 | 1.715 / 2.922 | 1.681 / 2.911 | 1.739 / 3.018 | 1.695 / 2.829 | 1.752 / 2.937 | 2.688 / 4.642 |

**Worst reading, `GNB` peak, SOA.3 and timing of the probe**

| Point | Corner | Worst V | `GNB` peak V | SOA.3 | `t_pd` LH / HL ns | TIM.4 ns | `t_DT` ns | N0 screening flags |
|---|---|---|---|---|---|---|---|---|
| `MPX` 3 (original) | ff, -40 C, 5.50 V | 5.6473 | 5.6472 | 0 | 6.898 / 9.911 | 3.013 | 2.766 | SOA.1 |
| `MPX` 3 (original) | fs, -40 C, 5.50 V | 5.6439 | 5.6439 | 0 | 7.064 / 10.280 | 3.217 | 2.838 | SOA.1 |
| `MPX` 3 (original) | tt, -40 C, 5.50 V | 5.6418 | 5.6418 | 0 | 7.135 / 10.181 | 3.046 | 2.817 | SOA.1 |
| `MPX` 3 (original) | sf, -40 C, 5.50 V | 5.6393 | 5.6393 | 0 | 7.216 / 10.090 | 2.874 | 2.800 | SOA.1 |
| `MPX` 3 (original) | ss, -40 C, 5.50 V | 5.6367 | 5.6367 | 0 | 7.174 / 10.461 | 3.287 | 2.662 | SOA.1 |
| `MPX` 3 (original) | ss, 125 C, 4.50 V | 4.6232 | 4.6232 | 0 | 10.863 / 15.406 | 4.543 | 4.303 | none |
| `MPX` 4.5 | ff, -40 C, 5.50 V | 5.5976 | 5.5976 | 0 | 6.114 / 9.912 | 3.798 | 1.989 | DT.1, SOA.1 |
| `MPX` 4.5 | fs, -40 C, 5.50 V | 5.5951 | 5.5951 | 0 | 6.281 / 10.283 | 4.002 | 2.061 | SOA.1 |
| `MPX` 4.5 | tt, -40 C, 5.50 V | 5.5939 | 5.5938 | 0 | 6.347 / 10.180 | 3.833 | 2.036 | SOA.1 |
| `MPX` 4.5 | sf, -40 C, 5.50 V | 5.5925 | 5.5925 | 0 | 6.423 / 10.092 | 3.669 | 2.016 | SOA.1 |
| `MPX` 4.5 | ss, -40 C, 5.50 V | 5.5905 | 5.5904 | 0 | 6.588 / 10.460 | 3.872 | 2.086 | SOA.1 |
| `MPX` 4.5 | ss, 125 C, 4.50 V | 4.5837 | 4.5837 | 0 | 9.763 / 15.409 | 5.646 | 3.219 | TIM.4 |
| `MPX` 6 | ff, -40 C, 5.50 V | 5.5730 | 5.5730 | 0 | 5.804 / 9.914 | 4.110 | 1.681 | DT.1, SOA.1 |
| `MPX` 6 | fs, -40 C, 5.50 V | 5.5710 | 5.5710 | 0 | 5.957 / 10.284 | 4.327 | 1.739 | DT.1, SOA.1 |
| `MPX` 6 | tt, -40 C, 5.50 V | 5.5701 | 5.5701 | 0 | 6.022 / 10.181 | 4.159 | 1.715 | DT.1, SOA.1 |
| `MPX` 6 | sf, -40 C, 5.50 V | 5.5692 | 5.5691 | 0 | 6.097 / 10.093 | 3.996 | 1.695 | DT.1, SOA.1 |
| `MPX` 6 | ss, -40 C, 5.50 V | 5.5675 | 5.5675 | 0 | 6.250 / 10.461 | 4.212 | 1.752 | DT.1, SOA.1 |
| `MPX` 6 | ss, 125 C, 4.50 V | 4.5634 | 4.5634 | 0 | 9.222 / 15.410 | 6.189 | 2.688 | TIM.4 |

At tt, 5.50 V, all three designs have 0.26 to 0.46 ns less dead time at
-40 C than at 27 C. At -40 C, 5.50 V, the shortest dead time occurs at ff
for the two wider `MPX` variants and at ss for the original design.

## The other nodes above 5.5 V

At HH the original design has 111 readings across the three bench instances.
The table gives the largest excursion and attributed readings for each node.

| Node | Beyond the rail, mV | Readings | What it is |
|---|---|---|---|
| `GNB` | 151 | 13 | gate of `MPP2`, held by the 3 um `MPX`; above the rail (this sweep) |
| `GPM` | 69 | 2 | midpoint of the `GP` NAND's series NMOS, floating once `ACT` falls and kicked below ground by the `GP` rise |
| `N1` | 37 | 31 | output of the input NAND, kicked both ways by the 1 ns `IN` and `EN` edges |
| `ACT` | 26 | 10 | `ACT` inverter output |
| `N1M` | 22 | 4 | midpoint of the input NAND's series NMOS; below ground |
| `G1` | 22 | 17 | `G1` NAND output |
| `GN` | 15 | 19 | pull-down gate drive |
| `G1M` | 13 | 3 | midpoint of the `G1` NAND's series NMOS; below ground |
| `GP` | 11 | 12 | pull-up gate drive |
| `OUT` | 5 | 0 | the output; its excursion shows on the output devices' `|V_GD|`, attributed to `GN` and `GP` |

In the `MPX`-only sweep, `GPM` accounts for the worst reading at widths of
10, 20 and 40 um, with peaks of 5.5675, 5.5681 and 5.5658 V, respectively.
At the original HH point, `|V_GS|` of `MNP1` reaches 5.5666 V at `GPM` and
`N1` contributes readings up to 5.5367 V. With the supply at the gate limit,
a few millivolts of coupling elsewhere can still exceed SOA.1.

## Lowest worst-case reading, and the rows that limit it

| Reading | Point | What fails |
|---|---|---|
| 5.5558 V | `MPX` 20, `MPP1` 16 / `MPP2` 160 | DT.1 (0.919 ns) |
| 5.5758 V | `MPX` 6, 40 um to `VDDH` | SOA.1 at HH (117 readings); cold DT.1 margin unknown |
| 5.5761 V | `MPX` 6, `MNX` 20 | SOA.1 at HH; cold DT.1 margin unknown |
| 5.5821 V | `MPP1` 4 / `MPP2` 320 | TIM.4 at N0 (9.262 ns against 5 ns) |
| 5.6012 V | `MPX` 4.5 | DT.1 (1.989 ns at ff, -40 C, 5.50 V) |
| 5.6304 V | `MPP1` 8 / `MPP2` 240 (selected) | SOA.1 at HH. At ff, -40 C, 5.50 V the [full-duration bench measured 2.233 ns of dead time](../output_stage/records/20261226-074108-56ba64a.md). |
| 5.6507 V | Original control (`MPX` 3, `MPP2` 320) | SOA.1 at HH; DT.1 is ≥ 2.66 ns in the six-condition probe |

DT.1 limits wider `MPX` designs, TIM.4 limits weaker `MPP1` designs, and
`GPM` and `N1` still contribute violations as the `GNB` peak falls.

## What the tables do not show

- DRV.2 to DRV.5 come from the forced-output bench, which the sweep does not
  run. They are set by the output devices, which no point resizes.
- Hold-low is evaluated (it is in `fails`) but not tabulated on its own.
- The 45-point grid and mismatch are #27 and #8. The sweep probe covers six
  distinct grid conditions.
- The traces (about 3.6 MB per unit) are not committed. The reports carry each
  deck's SHA-256, the fleet job id and the worker's PDK stamp.

## Reproduce

Run the selected design's full-duration cold check from `sim/`.

```
python3 -m harness.output_stage run output_stage --corners ff --temps -40 --supplies 5.50 --no-write
```

The bench prints the dead time as `t_dt_min_s` in seconds and exits 1 for
the recorded SOA.1 failure.

From `sim/`, with `<dir>` under `output_stage_sweep/_build/`, which is
git-ignored:

```
python3 output_stage_sweep/sweep.py render <dir>
klt sim <dir>/request.json --wait-for-capacity 600 --require-pdk-match \
    -o <dir>/out --report-out <dir>/report.json
python3 output_stage_sweep/sweep.py tabulate <dir> <table.csv>
```

`render` uses pinned starting widths so the `base` control reproduces the
original design. Keep the rendered decks with the request, report and
traces. `tabulate` emits a failed row when a unit is missing, its reported
status is other than `pass`, or its deck hash fails to match the requested
file. A measured row parses the unit's one `traces/0.dat` once: the bench
measurements and the peak-stress listing read the same samples. It accepts
the original supply-only unit ids at tt, 27 C and preserves the supply
precision in each id. For the probe, render twice and submit the two deck
lists as one request.

```
python3 output_stage_sweep/sweep.py render <a> --points base,mpx4.5,mpx6 \
    --corners tt,ff,ss,fs,sf --temps -40 --supplies 5.5
python3 output_stage_sweep/sweep.py render <b> --points base,mpx4.5,mpx6 \
    --corners ss --temps 125 --supplies 4.5
```

`sim/tests/test_output_stage_sweep.py` checks that each committed table
covers its request with measured rows, that the `base` rows read as the HH
and N0 records, that the probe shows the dead time this file cites, and that
a row parses its export once, capacitor points included, and a malformed
sample still fails the row.

## Runs

| Table | Fleet job | Capacity | Worker PDK |
|---|---|---|---|
| `20261226-8a84415eda0a` | `klt-sim-8a84415eda0a`, 74 units, all pass | spot, no wait | `open_pdks f6eeac7d…`, match |
| `20261226-b236c67bec54` | `klt-sim-b236c67bec54`, 18 units, all pass | spot, no wait | `open_pdks f6eeac7d…`, match |

Both used the original DUT (`output_stage.spice` SHA-256 `f9ce446d…e1af`)
as the base on ngspice 47. A first submission of the probe
(`klt-sim-a42132198d24`) was refused for `batch_no_capacity` through its
whole 600 s wait and ran nothing; the committed one was resubmitted later.
The 74 decks were also run once under the renderer's first unit naming
(`klt-sim-875dd318c72d`): same decks by hash, same 74 rows.
