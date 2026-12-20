# design

Schematics (xschem) and their `klt netlist` exports. `xschemrc` is the project
symbol search path the netlister is given (`--rcfile design/xschemrc`).

| File | What it is |
|---|---|
| [`output_stage.sch`](output_stage.sch), [`output_stage.spice`](output_stage.spice) | break-before-make pre-driver and 5 V push-pull output stage (issue #6): the schematic and the netlist `klt netlist --block` exports from it, kept in step with `klt netlist --check` |
| [`output_stage.md`](output_stage.md) | ports, topology, sizing, SOA notes and the N0 evidence records of the output stage |
