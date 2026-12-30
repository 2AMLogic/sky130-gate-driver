# Schematics

Schematics (xschem) and their `klt netlist` exports. `xschemrc` is the project
symbol search path the netlister is given (`--rcfile design/xschemrc`).

| File | What it is |
|---|---|
| [`output_stage.sch`](output_stage.sch), [`output_stage.spice`](output_stage.spice) | break-before-make pre-driver and 5 V push-pull output stage (issue #6): the schematic and the netlist `klt netlist --block` exports from it, kept in step with `klt netlist --check` |
| [`output_stage.md`](output_stage.md) | ports, topology, sizing, SOA notes and the N0 evidence records of the output stage |
| [`level_shifter.sch`](level_shifter.sch), [`level_shifter.spice`](level_shifter.spice) | fail-safe level shifter supplying complementary high-domain control signals to the pre-driver (issue #4): the schematic and the netlist `klt netlist --block` exports from it, kept in step with `klt netlist --check` |
| [`level_shifter.md`](level_shifter.md) | interface, topology and N0 measurements of the level shifter |
| [`uvlo.sch`](uvlo.sch), [`uvlo.spice`](uvlo.spice) | VDDH under-voltage lockout supervisor (issue #5): the schematic and the netlist `klt netlist --block` exports from it, kept in step with `klt netlist --check` |
| [`uvlo.md`](uvlo.md) | the UVLO supervisor's ports, reference choice, topology, sizing, offset-gain table, start-up behaviour and its grid P45 and dead-start records |
