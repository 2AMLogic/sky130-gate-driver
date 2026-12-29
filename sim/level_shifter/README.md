# Level-shifter component benches

Run from the repository root with ngspice 47 or later and the sky130A installation pinned in `sim/pdk.json` and `sim/toolchain.json`.

```sh
sim/level_shifter/run.sh level_shifter --nominal
sim/level_shifter/run.sh level_shifter_failsafe --nominal
sim/level_shifter/run.sh level_shifter_failsafe --negative-control
sim/level_shifter/run.sh level_shifter_powerdown
```

The third command removes both output pull-down paths in a copy of the DUT. Its record should fail FS.1. Add `--no-write` to grade a disposable run. Both modes return a nonzero exit code for a simulation, extraction, or limit failure.

The wrapper calls `python3 -m sim.harness.level_shifter run`. It composes the deck with the xschem netlist, exports terminal voltages and voltage-source branch currents, and grades the waveforms. The generic harness CLI can discover both manifests. Use the component entry point to run them.

The powered bench checks the driven DUT and a separately supplied DUT with an open input. Each output drives 100 fF. The 100 kHz input has 1 ns edges. The high window spans 4.9–5.9 µs and the low window spans 8.9–9.9 µs. Both outputs must meet their levels throughout both windows. High is at least 90% of the point's VDDH. Low is strictly below 0.20 V. Static supply current is the larger magnitude of the two time-weighted window means for the driven DUT.

The fail-safe bench uses three copies with VDDL grounded. One input toggles at 100 kHz, one floats, and one remains at 1.98 V. Each copy sees the 1 ns step and the 1 µs, 1 ms and 10 ms ramps. A 50 ps maximum step resolves the fast supply edge. A separate 12 µs transient covers a full input cycle on the same stepped supply. FS.1 takes the largest peak among the three copies. FS.2 takes the largest absolute branch current at the 1.98 V input. After each transient the deck solves a DC operating point with the supply at its final value and prints the terminal nodes in the raw log. The SOA checks include these operating points.

A written run stores an append-only Markdown record in the experiment's `records/` directory. Under `corners/<record-id>/`, each point has a composed deck, simulator log and JSON measurements. The deck inlines the simulated DUT. The record names the library and its hash, section, SOURCES revision, seed applicability and DUT hash.

The power-down bench runs at one point, `tt` and 27 °C. VDDH rises and falls between 0 and 5.5 V at 1 V/µs with VDDL at 1.8 V. One copy holds IN high and one holds it low. SOA.3 is graded on each VDDH-domain node at every sample from the peak through the zero endpoint. The bench currently fails on `LATB` (see the [interface notes](../../design/level_shifter.md#power-down-soa3-miss-on-the-fast-vddh-fall)).

The rail check in all three benches covers the VDDH-domain nodes. The VDDL inverter output `INB` is excluded from it and keeps its terminal checks.

## Batch matrix

The component driver takes no selection flag for P45, and refuses more than two points unless the batch runner's `RS_COMMIT` is set. Use `--cross-pairs` on the powered bench for the two independent supply pairs. Submit these jobs from a batch-capable host. For example, with `submit` pointing to the fleet's `infra/aws/repo-script-submit.py`, the powered matrix runs with

```sh
python3 "$submit" --source-dir . --commit "$(git rev-parse HEAD)" \
  --script sim/level_shifter/run.sh --shard "level_shifter" \
  --output sim/level_shifter/records --output sim/level_shifter/corners \
  --output sim/level_shifter/netlist-snapshots \
  --image-profile sim --needs tool:ngspice --needs pdk:sky130A \
  --issue 4 --wait-for-capacity 600
```

Use the same outputs for a separate `level_shifter --cross-pairs` shard. For the fail-safe matrix, use the `level_shifter_failsafe` shard and replace the experiment name in all three output paths. A process slice can use `--corners ss --subset-reason 'P45 process shard'`. Collect the new record, its snapshots and its evidence directory together.
