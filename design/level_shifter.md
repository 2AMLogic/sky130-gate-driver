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

All MOSFETs use the 5 V device family. The latch has no static path through its pull-down stacks; the remaining VDDH current is the bleed and the two weak latch resistors. Every signal node has a DC path. Integration still requires the separate VDDH UVLO and output-stage clamp.

The [component guide](../sim/level_shifter/README.md) documents the load, waveforms, extraction and evidence layout. To reproduce the SPICE view, netlist the schematic with the sky130A xschemrc, SPICE output and `top_is_subckt=1`. The committed netlist omits the machine-specific first `sch_path` comment.

## Evidence status for the current netlist

**The current netlist is not fully verified.** At `220643d`:

- Powered P45: 44/45 points pass. `sf`, 125 °C, 5.00 V fails: the simulator's initial operating point put `VHI` at about 71 V on a 5 V supply, which is not physical, and `OUT` then never switched. A bad solver convergence is the likely cause; this has not been confirmed. At the 44 passing points delay skew is 0.53–3.70 ns, rise time 21–25 ns and static I(VDDH) 8.7–10.6 µA.
- Cross-supply pairs: 2/2 pass ([record](../sim/level_shifter/records/20261228-060519-220643d.md)). The P45 run is [this record](../sim/level_shifter/records/20261228-060120-220643d.md).
- Fail-safe P45: not recorded. Only N0 was run locally (pass, not recorded); the NC-1 negative control failed FS.1 as required.

The figures below are for the **previous** topology (`0aa028e`).

## Interface measurements

All figures are at `0aa028e`, with 100 fF to GND on each output. Powered P45, 45/45 points pass ([record](../sim/level_shifter/records/20261228-050953-0aa028e.md)); two cross-supply pairs at tt, 27 °C, 2/2 pass ([record](../sim/level_shifter/records/20261228-051104-0aa028e.md)):

| Quantity | P45 min … max | Cross pairs min … max |
|---|---|---|
| OUT delay (50 %), rising | 6.23 … 9.00 ns | 6.08 … 8.50 ns |
| OUT delay (50 %), falling | 17.2 … 31.4 ns | 21.1 … 26.0 ns |
| OUT rise time (10–90 %) | 105 … 137 ns | 114 … 123 ns |
| OUT fall time (90–10 %) | 19.5 … 33.7 ns | 22.9 … 28.4 ns |
| OUT high / VDDH | 94.59 … 94.72 % | 94.65 … 94.68 % |
| OUTB high / VDDH | 98.49 … 98.82 % | 98.54 … 98.77 % |
| OUTB low | 0.67 … 1.45 mV | 0.74 … 1.20 mV |
| Static I(VDDH) | 7.80 … 9.55 µA | 7.80 … 9.54 µA |

The fail-safe bench runs with VDDL grounded:

45/45 points pass, one record per process shard ([tt](../sim/level_shifter_failsafe/records/20261228-051315-0aa028e.md), [ss](../sim/level_shifter_failsafe/records/20261228-051512-0aa028e.md), [ff](../sim/level_shifter_failsafe/records/20261228-051629-0aa028e.md), [sf](../sim/level_shifter_failsafe/records/20261228-051811-0aa028e.md), [fs](../sim/level_shifter_failsafe/records/20261228-052123-0aa028e.md)). Worst peak OUT is 30.3 mV for the 1 ns step (146.8 mV before) and 10.4 mV for the 1 µs ramp, against the 200 mV FS.1 limit. The 1.98 V input draws at most 2.03 µA. No SOA violations.

## Delay skew

The bench grades `t_pd_skew_s = |t_pd,LH − t_pd,HL|` at every point against 5 ns. TIM.4 bounds the whole `IN`→`OUT` block at 5 ns at N0 and 10 ns elsewhere. The bench limit is a regression guard, not a ratified per-cell allocation. Stage #6 must fit its own skew into what remains.

The first latch topology (records at `0aa028e`) had 10.8–22.6 ns of skew, caused mainly by the weak latch PMOS (W=1, L=2) behind a 23 kΩ Rsup. Rsup cannot be removed altogether: SOA.1 has no margin at VDDH = 5.5 V, and switching undershoot on the latch nodes then exceeds the 5.5 V gate limit. The VHI droop provides that headroom.

The 10–90 % edge times use VDDH as the reference (as TIM.2 does), while OUT settles near 97 % of VDDH. The rise time therefore includes part of the settling tail.

## Static current

The cell draws **7.8–9.55 µA** from VDDH, against the 80 µA that spec row IQ.1 allows the whole block (40 µA target at N0). No per-cell budget has been allocated. The bench limits the cell to 20 µA to catch drift; that limit is not a budget allocation.
