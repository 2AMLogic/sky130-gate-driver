# spec

The target specification and its decision records. Both files carry
`Status: proposed`: they are drafts for the EE and market reviews that
`CLAUDE.md` requires, not limits anyone may cite yet. A later, separate pull
request changes the status lines; until then the README's own table and this
directory can differ, and the README says so.

| File | What it is |
|---|---|
| [`target-spec.md`](target-spec.md) | the target table with every row's test condition, the device SOA mapping, the UVLO cold-corner margin proof, the verification conditions (45-point grid, 200-run mismatch Monte Carlo), the negative controls and the open review items |
| [`decision-records/DR-0001-target-spec.md`](decision-records/DR-0001-target-spec.md) | why each row has its value: the decisions, the alternatives weighed, the device audit data and the single-corner screening probe behind the drive-strength rows |

Decision records are named `DR-NNNN-<slug>.md`, one decision set per record,
append-only: a record that turns out wrong is superseded by a new one, never
edited to match a later outcome. A record does not make itself binding.
