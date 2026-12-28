# Supply-qualified level shifter

Instantiate `Xls IN VDDH VDDL GND OUT OUTB level_shifter`. The substrate and all returns share GND. VDDL is both the 1.62–1.98 V logic-domain supply and the enable input. At VDDH of 4.50–5.50 V, a high IN requests high OUT and low OUTB. A low or open IN requests low OUT and high OUTB. With VDDL at zero, the circuit disables the pull-down on OUTB even if IN is driven high. OUT is the active-high control for stage #6. OUTB is a resistor-loaded complement. Both pins are characterized with 100 fF to GND per pin.

| Instance | SKY130 primitive | W / L (µm) | Function |
|---|---|---:|---|
| Nen | nfet_g5v0d10v5 | 18 / 0.5 | Upper series switch. Its gate is wired to VDDL and its drain can see VDDH. |
| Nin | nfet_g5v0d10v5 | 18 / 0.5 | Lower series switch controlled by IN. With both switches on the stack discharges OUTB against Rup. Thick oxide accepts the independent 1.98 V input when VDDL is absent. |
| Po | pfet_g5v0d10v5 | 2 / 0.5 | Charges OUT from VDDH when OUTB is low. The small drain limits capacitive feedthrough on startup. |
| No | nfet_g5v0d10v5 | 3 / 0.5 | Discharges OUT when OUTB rises. |
| Rup / Rdiv | res_xhigh_po | 0.35 / 13 and 0.35 / 450 | Set the default high on OUTB and leave headroom below VDDH. Rup sources static current when the stack is on and sets the slower recovery edge. |
| Rin / Rout | res_xhigh_po | 0.35 / 147 each | Provide DC returns for an open IN and for OUT before No conducts. |
| Rmid | res_xhigh_po | 0.35 / 300 | Discharges MID between the two series switches when both are off. |
| Cstart | cap_mim_m3_1 | 12 / 12 | Couples a fast rising VDDH onto OUTB to keep Po off and turn No on during power-up. |
| Cmid | cap_mim_m3_1 | 8 / 8 | Shunts gate feedthrough at MID during input transitions with VDDL absent. |

The four MOSFETs have substrate or well contacts tied to their respective source rails, except Nen, whose body is grounded and source is MID. All use the 5 V device family. Every signal node has a DC path. The design trades static current in Rup for a deterministic disabled state. Integration still requires the separate VDDH UVLO and output-stage clamp.

The [component guide](../sim/level_shifter/README.md) documents the load, waveforms, extraction and evidence layout. To reproduce the SPICE view, netlist the schematic with the sky130A xschemrc, SPICE output and `top_is_subckt=1`. The committed netlist omits the machine-specific first `sch_path` comment.

## Interface measurements

At tt, 27 °C, VDDL = 1.80 V and VDDH = 5.00 V, the IN-to-OUT 50% delay measured **2.26 ns rising and 22.61 ns falling** into 100 fF per output. Across the settled windows, OUT reached at least 99.73% of VDDH high and OUTB reached 96.34%. OUTB stayed below 23.3 mV low. The maximum static current drawn from VDDH across the two states was 57.0 µA. The slower falling edge includes the time Rup takes to recharge OUTB. [Powered N0 record](../sim/level_shifter/records/20261220-034942-3616bec.md)

With VDDL grounded at tt and 27 °C, the 1 ns step to 5.00 V produced a 57.83 mV peak on OUT. The 1 µs, 1 ms and 10 ms ramps to 5.50 V produced peaks of 9.67 mV, 17.9 µV and 2.83 µV. The 1.98 V input drew at most 1.846 µA. The powered and fail-safe records reported zero terminal or rail violations. Removing No and Rout made all four FS.1 checks fail. [Fail-safe N0 record](../sim/level_shifter_failsafe/records/20261220-034943-3616bec.md) · [NC-1 negative control](../sim/level_shifter_failsafe/records/20261220-034942-3616bec.md)

### P45 and cross-supply results

Powered P45, 45/45 points pass ([record](../sim/level_shifter/records/20261228-042911-4976ead.md)); two cross-supply pairs at tt, 27 °C, 2/2 pass ([record](../sim/level_shifter/records/20261228-043039-4976ead.md)):

| Quantity (100 fF per output) | P45 min … max | Cross pairs min … max |
|---|---|---|
| OUT delay, rising | 1.60 … 3.44 ns | 1.83 … 2.92 ns |
| OUT delay, falling | 21.0 … 25.2 ns | 21.1 … 24.5 ns |
| OUT rise time | 0.98 … 2.22 ns | 1.33 … 1.67 ns |
| OUT fall time | 8.40 … 15.3 ns | 9.92 … 12.2 ns |
| OUT high / VDDH | 99.64 … 99.79% | 99.71 … 99.74% |
| OUTB high / VDDH | 96.12 … 96.57% | 96.12 … 96.51% |
| OUTB low | 16.7 … 36.7 mV | 18.5 … 30.1 mV |
| Static I(VDDH) | 51.1 … 62.9 µA | 51.3 … 62.7 µA |

Fail-safe P45 with VDDL grounded, 45/45 points pass ([record](../sim/level_shifter_failsafe/records/20261228-040149-9c66db5.md)). Peak OUT for the 1 ns step is 30.8 … 146.8 mV (worst at fs, 125 °C, 5.50 V) against the 200 mV FS.1 limit. The 1 µs ramp peaks at no more than 11.1 mV and the slower ramps at no more than 39 µV. The 1.98 V input draws 1.83 … 2.23 µA.

## Open: static current

This cell draws up to **62.9 µA** from VDDH. Spec row IQ.1 allows the **whole block** 80 µA at every point, with a 40 µA target at N0, so this cell alone exceeds the N0 target and leaves about 17 µA for everything else. No budget allocation has been made, and stage #6 should not treat this interface as final. The bench bounds the cell's I(VDDH) at 80 µA only to catch drift; passing that check does not show that the block meets IQ.1. The current comes from Rup while the pull-down stack is on, so a topology without that static path (for example a cross-coupled latch) is the expected fix.
