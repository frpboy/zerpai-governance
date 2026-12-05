# BPP-001 — Business Behaviour & Preservation

Consolidated RC requirements; no business rule or registry certified. One canonical versioned authority with four linked logical registries: FEAT (owner, intended workflows/edge cases, source, dependencies, tests); REG (stable defect ID, reproduction, affected versions, fix, named regression test, integrity and status); INV (approved rule, precise oracle, exceptions, owners, severity, tests); COMP (producer/consumer revisions, API/schema/migrations, supported versions, constraints, fixtures, rollout and owners). Preserve REG-001 through REG-022 and their history from the existing historical registry; do not copy into a competing authoritative file or treat IMPLEMENTED labels as executed evidence.

Record provenance, version, owner, environment, approval, linked IDs and unknowns. Rule lifecycle PROPOSED, DISCOVERED, VERIFIED, COVERAGE_MISSING, CONFLICTING, SUPERSEDED, RETIRED; separate execution NOT_RUN/PASS/FAIL/BLOCKED. Current source may contain a bug; never silently replace approved intent. Alteration or retirement needs explicit authorization, independent review and preserved history/equivalent coverage.

## Proposed invariants (all remain PROPOSED, not accepted business rules)

| ID | Rule to validate with owners |
|---|---|
| INV-001 | Balanced journal entries: debit equals credit, including precision and posting state. |
| INV-002 | No unauthorized entity data access; verify positive/negative role and tenant cases. |
| INV-003 | Invoice cancellation correctly reverses applicable stock/batch movements and handles retries. |
| INV-004 | Duplicate/concurrent requests do not duplicate financial effects. |
| INV-005 | Purchase bills preserve valid PO relationships, including partial/multiple and cross-entity cases. |
| INV-006 | Tax totals reconcile with invoice totals under approved GST, discount and rounding rules. |
| INV-007 | Migrations execute once per environment; concurrent/retry, checksums and drift verified. |
| INV-008 | Valid permissions do not disappear during unrelated changes. |
| INV-009 | Transaction edits preserve unaffected fields, associations and audit records. |
| INV-010 | Failed financial transactions do not leave partial ledger/inventory effects. |

Preflight maps declared and actual paths, symbols, call graphs, API and DB resources, permission and workflow impacts to registry IDs, including indirect and ERP/POS consumers. Unknown impact triggers review, not NONE. Expansion rechecks resource and registry impacts. Register permanent reproduction protection for critical defects and acceptance cases for new features. Compare base, latest main, incoming intent and combined candidate; identify removed guards, validation, transactions, audit, cache, rounding and errors. Run required named tests with meaningful assertions, no wildcard substitutes. Missing, skipped, flaky or failed mandatory cases block. Pin trusted registry and test definitions external to candidate; candidate cannot remove its own required coverage. Retain failure evidence and return to owner.

Verify API method/route/version/auth, DTOs/nullability/errors/pagination/precision and producer-consumer combinations. Verify DB migrations/checksums, constraints, supported old/new apps and expand/contract rollout with isolated fixtures. For performance use reproducible request/query/workload budgets. No production test or fabricated coverage. Required high-risk gaps block; noncritical debt requires explicit time-limited policy-compliant approval, never a waiver of mandatory checks.

Acceptance: preserve historical REG IDs, reject removed permissions even in clean merges, register a permanent fix, detect unknown applicability, run cross-repo compatibility, reject skipped/removed/weakened tests and candidate-controlled requirements, retain approved retirement history, catch sequential semantic conflicts and test migration retries/concurrency/failure only in disposable databases.
