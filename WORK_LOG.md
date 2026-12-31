# Work Log

Chronological record of merged pull requests and closed issues.

## Entries

### 2026-12-31

- **PR #48**: Share PVT override parsing in corners and remove UVLO's forwarding wrapper
- **Issue #45** (closed): Share PVT override parsing in corners and remove UVLO’s forwarding wrapper

### 2026-12-29

- **PR #46**: Record the powered and fail-safe level-shifter P45 matrices
- **PR #44**: test: high-line SOA.1 peak voltage and node at all 15 P45 points (#34)
- **PR #12**: feat: add fail-safe level shifter netlist and component bench
- **PR #41**: test: record the 5.50 V output-stage capacitor trial
- **PR #16**: feat: add cold-safe VDDH UVLO supervisor with P45 benches
- **Issue #42** (closed): Record the powered level-shifter P45 matrix
- **Issue #34** (closed): Output stage: SOA.1 misses at every 5.50 V point of grid P45
- **Issue #4** (closed): Implement the SKY130 fail-safe 1.8 V to 5 V level shifter

### 2026-12-26

- **PR #38**: sim(output_stage): derive the NC-3 control summary from the graded misses
- **PR #36**: sim(output_stage_sweep): parse each sweep waveform once for bench metrics and peak stress
- **PR #35**: Record the output stage over grid P45 (#27)
- **PR #32**: Output stage: reduce GNB overshoot with a measured MPP2 resize
- **Issue #37** (closed): Reuse P45 failures for the NC-3 control summary
- **Issue #33** (closed): Parse each GNB sweep waveform once for bench metrics and peak stress
- **Issue #27** (closed): Record the output stage alone over the 45-point PVT grid
- **Issue #26** (closed): Output stage: measure and reduce the GNB overshoot that breaks SOA.1 at 5.50 V

### 2026-12-25

- **PR #29**: WIP(sim): sizing-sweep renderer for the output-stage GNB overshoot (#26)

### 2026-12-22

- **PR #23**: fix(sim): reuse the generic run preflight in the output-stage bench
- **Issue #22** (closed): Reuse generic run preflight in the output-stage bench

### 2026-12-21

- **PR #20**: docs: write the roadmap

### 2026-12-20

- **PR #19**: docs: define the SOA.3 test condition during VDDH power-down
- **Issue #17** (closed): Define the SOA.3 test condition during VDDH power-down
- **PR #14**: feat: add break-before-make output stage with recorded benches
- **PR #11**: feat: add hermetic gate-driver measurement extractors and CI
- **Issue #15** (closed): Spec decision needed: does SOA.3's rail bound govern the HH gate-drive overshoot that SOA.1 flags?
- **Issue #6** (closed): Implement the SKY130 non-overlapping pre-driver and 5 V push-pull output stage
- **Issue #2** (closed): Bootstrap 45-corner SKY130 gate-driver SPICE testbench suite (delay, source/sink current, UVLO ramp, shoot-through, SOA) and CI

### 2026-12-19

- **PR #9**: docs: draft the proposed target spec and its decision record
- **Issue #1** (closed): Draft SKY130 5 V gate-driver target specification and 5 V / drain-extended device SOA mapping (spec/target-spec.md + DR-0001)
