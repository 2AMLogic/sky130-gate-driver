# spec

The target specification and its decision records. The spec is ratified **in
part**: only the rows its §4 table marks **RATIFIED** are limits anyone may
cite. A row marked `proposed` is still a draft. DR-0001 is ratified for the
same rows, DR-0002 for SOA.3's test condition only (not its bounds), and
DR-0003 sets the scope. DR-0004 remains proposed. A status takes effect when it is merged after the EE
review, the market review and the operator's ratification (`CLAUDE.md`).

| File | What it is |
|---|---|
| [`target-spec.md`](target-spec.md) | the target table with every row's test condition, the device SOA mapping, the UVLO cold-corner margin proof, the verification conditions (45-point grid, 200-run mismatch Monte Carlo), the negative controls and the open review items |
| [`decision-records/DR-0001-target-spec.md`](decision-records/DR-0001-target-spec.md) | why each row has its value: the decisions, the alternatives weighed, the device audit data and the single-corner screening probe behind the drive-strength rows |
| [`decision-records/DR-0002-soa3-power-down.md`](decision-records/DR-0002-soa3-power-down.md) | the SOA.3 test condition while `VDDH` falls: the whole fall is graded against each sample's own rail, the two recorded UVLO tail excursions are misses, #7 owns the integrated measurement, and a separately bounded power-down condition stays open as a later, evidence-backed change |
| [`decision-records/DR-0003-ratification-scope.md`](decision-records/DR-0003-ratification-scope.md) | which rows are put forward for ratification, which stay `proposed` and what settles them, and the disposition of each open review item |
| [DR-0004](decision-records/DR-0004-soa1-high-line.md) | application of SOA.1 at 5.50 V, the measured capacitor trial, and the disposition of integrated high-line misses |

Decision records are named `DR-NNNN-<slug>.md`, one decision set per record,
append-only: a record that turns out wrong is superseded by a new one, never
edited to match a later outcome. A record does not make itself binding.
