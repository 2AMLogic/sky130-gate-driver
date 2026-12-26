# Work Plan

Backlog snapshot from current GitHub label state, maintained by the Guide role.

The body below is a snapshot of GitHub label state as of the last merged docs-maintenance PR — it may lag live labels until the next one merges. The `_Generated:` stamp at the top of the generated region dates the snapshot; `git log -1 -- WORK_PLAN.md` finds the merge that wrote it.

<!-- Maintained automatically by the Guide triage agent. Manual edits are fine but may be overwritten. -->

<!-- guide:plan-body:start -->
_Generated: 2026-12-26T00:54:34Z (snapshot; compare against live labels)_
## Operator Attention: Merge-Risk-Hold Pileup

Judge-approved PRs under a hold (`loom:blocked` or `loom:operator`) — a human merge decision, or the prerequisite shown, is missing.

- **#30**: docs(spec): partial ratification of the target spec, DR-0001 and DR-0002 *(held: champion ratification hold)*

## Very Important

`loom:very-important` (one counts per workspace); every stage takes these first.

_None._

## Important

`loom:important`; taken before unlabelled work.

- **#4**: Implement the SKY130 fail-safe 1.8 V to 5 V level shifter
- **#26**: Output stage: measure and reduce the GNB overshoot that breaks SOA.1 at 5.50 V *(held)*

## Ready

Human-approved issues (`loom:issue`) ready for implementation — excluding held (`loom:blocked`/`loom:operator`/`loom:frozen`), `loom:building`, and issues with an open linked PR (native admission `OPEN_PR`; listed under Issues with Open PRs).

_None._

## Issues with Open PRs (Not Dispatchable)

`loom:issue` issues an open linked PR already holds — native admission would refuse them (`OPEN_PR`); listed with the PR and its stage, not counted above.

_None._

## In Progress

Issues currently being built (`loom:building`).

- **#4**: Implement the SKY130 fail-safe 1.8 V to 5 V level shifter
- **#5**: Develop the cold-safe SKY130 driver UVLO supervisor
- **#25**: Open the ratification PR for the target spec, DR-0001 and DR-0002

## PRs Awaiting Review

PRs waiting on Judge (`loom:review-requested`).

- **#16**: feat: add cold-safe VDDH UVLO supervisor with P45 benches *(held)*

## Approved (Awaiting Merge)

PRs that passed review (`loom:pr`); unmarked PRs are queued for Champion auto-merge, PRs marked `*(held …)*` are not (the hold decides).

- **#30**: docs(spec): partial ratification of the target spec, DR-0001 and DR-0002 — closes #25 *(held: champion ratification hold)*

## Proposed

Issues carrying `loom:curated`.

- **#4**: Implement the SKY130 fail-safe 1.8 V to 5 V level shifter *(curated)*
- **#5**: Develop the cold-safe SKY130 driver UVLO supervisor *(curated)*
- **#25**: Open the ratification PR for the target spec, DR-0001 and DR-0002 *(curated)*
- **#26**: Output stage: measure and reduce the GNB overshoot that breaks SOA.1 at 5.50 V *(curated)* *(held)*
- **#27**: Record the output stage alone over the 45-point PVT grid *(curated)* *(held)*

## Proposed (Architect / Hermit)

_None._

## Epics

_None._

## Backlog Balance

| Bucket | Count |
|------|-------|
| Operator merge-risk holds | 1 |
| Very important | 0 |
| Important | 2 |
| Ready (`loom:issue`, net of holds/building/open-linked-PRs) | 0 |
| In Progress (`loom:building`) | 3 |
| Held, no other bucket | 4 |
| PRs awaiting review | 1 |
| Approved PRs awaiting merge | 1 |
| Curated | 5 |
| Architect / Hermit proposals | 0 |
| Active epics | 0 |
<!-- guide:plan-body:end -->
