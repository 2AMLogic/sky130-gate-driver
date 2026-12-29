# Supply-qualified level shifter

Instantiate `Xls IN VDDH VDDL GND OUT OUTB level_shifter`. The substrate and all returns share GND. VDDL is both the 1.62–1.98 V logic-domain supply and the enable input. At VDDH of 4.50–5.50 V, a high IN requests high OUT and low OUTB. A low or open IN requests low OUT and high OUTB. With VDDL at zero, the circuit disables the pull-down on OUTB even if IN is driven high. OUT is the active-high control for stage #6. OUTB is its complement. Both pins are characterized with 100 fF to GND per pin.

| Instance | SKY130 primitive | W / L (µm) | Function |
|---|---|---:|---|
| Pin, Pinb | pfet_g5v0d10v5 | 2 / 1 each | Cross-coupled latch on OUTB and LATB, supplied from VHI. |
| Nen | nfet_g5v0d10v5 | 12 / 0.5 | Upper series switch. Its gate is wired to VDDL, so it disables the OUTB pull-down when VDDL is absent. |
| Nin | nfet_g5v0d10v5 | 12 / 0.5 | Lower series switch controlled by IN. |
| Ninb | nfet_g5v0d10v5 | 8 / 0.5 | Pulls down LATB when IN is low. |
| Pinv / Ninv | pfet / nfet_g5v0d10v5 | 4 / 0.5 and 2 / 0.5 | VDDL-domain inverter producing INB. Thick oxide accepts an IN of 1.98 V with VDDL absent. |
| Po / No | pfet / nfet_g5v0d10v5 | 2 / 0.5 and 3 / 0.5 | Output inverter driven by OUTB. Po is supplied from VHI. |
| Rsup / Rbl | res_xhigh_po | 0.35 / 2 and 0.35 / 300 | Rsup isolates VHI from VDDH. Rbl draws a bleed current through it, holding VHI slightly below VDDH so that gate feedthrough on rail-to-rail edges stays inside SOA.1. |
| Rup | res_xhigh_po | 0.35 / 450 | Weak pull-up that sets the latch state (OUTB high) when neither side is driven. |
| Rlat | res_xhigh_po | 0.35 / 450 | Matching weak pull-down on LATB. |
| Rin / Rinb / Rout | res_xhigh_po | 0.35 / 147, 450, 147 | DC returns for an open IN, for INB with VDDL absent, and for OUT. |
| Rmid | res_xhigh_po | 0.35 / 300 | Discharges MID between the two series switches. |
| Cstart | cap_mim_m3_1 | 12 / 12 | Couples a fast rising VDDH onto OUTB to keep Po off during power-up. |
| Cmid / Clat | cap_mim_m3_1 | 8 / 8 and 12 / 12 | Shunt gate feedthrough at MID and LATB. |

All MOSFETs use the 5 V device family. The VDDL-domain inverter departs from the 1.8 V device selection in spec §3.2 because the independently driven IN can reach 1.98 V with VDDL at zero. That exceeds the SOA.2 bound of 1.95 V for an independent input, so the inverter uses thick-oxide devices and is graded under SOA.1. The latch has no static path through its pull-down stacks. The remaining VDDH current is the bleed and the two weak latch resistors. Every signal node has a DC path. Integration still requires the separate VDDH UVLO and output-stage clamp, and must address the [power-down miss](#power-down-soa3-miss-on-the-fast-vddh-fall) below.

The [component guide](../sim/level_shifter/README.md) documents the load, waveforms, extraction and evidence layout. `level_shifter.sch` is the xschem source and `level_shifter.spice` is its unmodified `klt netlist` export. The two are checked against each other, never edited apart:

```
klt netlist design/level_shifter.sch -o design/level_shifter.spice --block \
    --pdk sky130A --rcfile design/xschemrc --relative-paths --canonical-wrap
klt netlist design/level_shifter.sch -o design/level_shifter.spice --check --block \
    --pdk sky130A --rcfile design/xschemrc --relative-paths --canonical-wrap   # match
```

## Evidence status for the current netlist

The committed netlist has `dut_sha256` `aac30786…`. Records dated before 2026-12-29 09:00 UTC name `5445df06…`: the same file without its `** sch_path:` comment line. No circuit line differs, and this reproduces the earlier hash:

```
grep -v '^\*\* sch_path:' design/level_shifter.spice | sha256sum
```

The N0, cross-supply, negative-control and power-down records below are on `aac30786…`. **The fail-safe P45 and the `sf` single-point replay have not been re-run on those bytes**; both are on `5445df06…`, on which the fail-safe P45 passes. The re-run is carried with [#42](https://github.com/2AMLogic/sky130-gate-driver/issues/42). The full powered rerun with the revised bench is tracked in [#42](https://github.com/2AMLogic/sky130-gate-driver/issues/42) as part of issue #4.

- The earlier [powered P45 run](../sim/level_shifter/records/20261228-060120-220643d.md) completed 44 of 45 points and recorded an error. At `sf`, 125 °C, 5.00 V, the solver put `VHI` at 71.33 V and `OUT` never switched. The [single-point replay](../sim/level_shifter/records/20261228-071703-417ee6e.md) uses bench `.nodeset` initial guesses and passes with `VHI` at 4.959 V and zero SOA or rail violations.
- [Powered N0](../sim/level_shifter/records/20261229-092414-d61ed7d.md) and both [cross-supply pairs](../sim/level_shifter/records/20261229-092428-d61ed7d.md) pass with the revised bench.
- [Fail-safe N0](../sim/level_shifter_failsafe/records/20261229-092446-d61ed7d.md) passes. On `5445df06…`, FS.1 and FS.2 pass at all 45 PVT points, run as five process shards: [`tt`](../sim/level_shifter_failsafe/records/20261228-064218-9a50c1a.md), [`ss`](../sim/level_shifter_failsafe/records/20261228-065039-9a50c1a.md), [`ff`](../sim/level_shifter_failsafe/records/20261228-065245-9a50c1a.md), [`sf`](../sim/level_shifter_failsafe/records/20261228-070349-9a50c1a.md), [`fs`](../sim/level_shifter_failsafe/records/20261228-070433-9a50c1a.md). With `VDDL` at zero, `OUT` peaks at 32.0 mV (1 ns step, `fs`, 125 °C, 5.50 V) against the 0.20 V limit. Peak input current is 2.02 µA (`sf`, 125 °C, 5.50 V) against 10 µA. All points report zero SOA or rail violations and zero floating-node warnings.
- The [NC-1 negative control](../sim/level_shifter_failsafe/records/20261229-092725-d61ed7d.md) (both pull-down paths opened, at N0) trips all four FS.1 checks on the revised bench. Its record reads `fail` by design and names the mutated netlist (`dut_sha256` `3a742b18…`).

## Power-down: SOA.3 miss on the fast VDDH fall

**This cell does not meet SOA.3 on a 1 V/µs VDDH fall.** With IN high and VDDL at 1.8 V, `LATB` is still 0.372 V above ground when VDDH reaches zero. SOA.3 allows VDDH(t) + 0.20 V, so the miss is 0.172 V. The [power-down record](../sim/level_shifter_powerdown/records/20261229-092823-d61ed7d.md) reads `fail` for this reason. It covers one point (`tt`, 27 °C, 0 → 5.5 → 0 V, 100 fF per output) on the DUT with `dut_sha256` `aac30786…`, and grades every sample of the fall through its endpoint.

| Node | Largest V − VDDH(t) on the fall, over both input states | Margin to +0.20 V |
|---|---:|---:|
| `LATB` | 0.372 V | −0.172 V (miss) |
| `MID` | 0.099 V | 0.101 V |
| `OUTB` | 0.099 V | 0.101 V |
| `VHI` | 0.001 V | 0.199 V |
| `OUT` | −0.001 V | 0.201 V |

The likely cause, not yet isolated by a separate experiment, is that Pinb turns off as VHI falls, leaving the charge on Clat to drain only through the weak Rlat. The fix is not part of this cell revision. It is carried into the mitigation assessment of the integrated block (#7). The spec bound is unchanged. PVT coverage of the fall is not measured.

## Interface measurements

For simulations, set a top-level ngspice `.nodeset` on `v(<instance>.vhi)` for every level shifter, with the full hierarchical instance path and its VDDH value for the DC solve. For example, use `.nodeset v(xls.vhi)=5` for `Xls` at 5.00 V. Use the final VDDH value for the settled operating point after a supply ramp. The `res_xhigh_po` feed on the high-impedance VHI rail can lead ngspice to a spurious DC root, as the earlier powered run showed. The nodeset supplies an initial guess for the solver and leaves VHI free to settle and move during the transient.

The integrated input path owns the IN.2 hysteresis target. Verify the rising and falling IN trip points in the integrated bench (#7).

The load is 100 fF to GND on each output. The ranges under **Partial powered P45** cover the 44 completed points from the earlier bench. With the revised bench, the single-point replay at `sf`, 125 °C, 5.00 V measured 6.76 ns rising delay, 9.21 ns falling delay and 2.45 ns skew.

| Quantity | N0 | Partial powered P45, 44/45 | Cross pairs min … max |
|---|---|---|---|
| OUT delay (50 %), rising | 6.84 ns | 5.72 … 9.27 ns | 5.73 … 8.70 ns |
| OUT delay (50 %), falling | 9.14 ns | 6.60 … 12.52 ns | 9.09 … 10.00 ns |
| Delay skew | 2.30 ns | 0.53 … 3.70 ns | 0.39 … 4.27 ns |
| OUT rise time (10–90 %) | 22.6 ns | 21.0 … 25.0 ns | 22.1 … 23.3 ns |
| OUT fall time (90–10 %) | 10.0 ns | 8.09 … 13.13 ns | 9.88 … 10.89 ns |
| OUT high / VDDH | 96.94 % | 96.86 … 97.00 % | 96.93 … 96.96 % |
| OUTB high / VDDH | 99.17 % | 99.11 … 99.22 % | 99.12 … 99.20 % |
| OUTB low | 0.95 mV | 0.69 … 1.49 mV | 0.76 … 1.23 mV |
| Static I(VDDH) | 9.62 µA | 8.65 … 10.60 µA | 8.65 … 10.59 µA |

Records from earlier topologies are kept under `sim/`; they do not describe this netlist.

## Delay skew

The bench grades `t_pd_skew_s = |t_pd,LH − t_pd,HL|` at every point against 5 ns. TIM.4 bounds the whole `IN`→`OUT` block at 5 ns at N0 and 10 ns elsewhere. The bench limit is a regression guard, not a ratified per-cell allocation. Stage #6 must fit its own skew into what remains.

The first latch topology (records at `0aa028e`) had 10.8–22.6 ns of skew, caused mainly by the weak latch PMOS (W=1, L=2) behind a 23 kΩ Rsup. Rsup cannot be removed altogether: SOA.1 has no margin at VDDH = 5.5 V, and switching undershoot on the latch nodes then exceeds the 5.5 V gate limit. The VHI droop provides that headroom.

The 10–90 % edge times use VDDH as the reference (as TIM.2 does), while OUT settles near 97 % of VDDH. The rise time therefore includes part of the settling tail.

## Static current

The 44 completed points of the earlier powered P45 draw **8.65–10.60 µA** from VDDH. Spec row IQ.1 targets 80 µA for the whole block (40 µA at N0). The bench applies a 20 µA per-cell regression guard.
