# MSP-001 — ZERPAI Mandatory Merge Safety Policy

## Applicability and authority

Mandatory for all governed integration, synchronization, merge, conflict resolution and equivalent operations, including pull requests, pull/merge, rebase, cherry-pick, fast-forward, squash, and integration of multiple developers' changes. Applies to authorized ERP, POS and governance repositories. Apply alongside SMCP-001, SMCP-002, PCMP-001 and applicable reliability, security and application policies. This policy grants no new authorization and does not bypass any existing gate. The standalone skill remains opt-in; once invoked, this policy is mandatory for covered operations.

## Mandatory rules

When integrating, synchronizing, merging or resolving conflicts:

1. Preserve all existing committed and uncommitted developer work.
2. Identify the repository, active branch, canonical remote, current commit and merge base before making changes.
3. Inspect both implementations and determine their original functional intent.
4. Never prefer an implementation merely because it is newer.
5. Never discard existing business logic, validations, permissions, calculations, tests or previously implemented functionality without explicit authorization.
6. Never resolve conflicts using blanket current/incoming selection.
7. Modify the minimum necessary files and lines.
8. Do not perform unrelated refactoring, formatting, restructuring or dependency upgrades.
9. Identify direct and indirect cross-module impacts.
10. Validate the proposed merged candidate against the latest canonical code.
11. Execute applicable feature-preservation, regression, security and compatibility tests.
12. Never weaken or remove tests merely to make a merge pass.
13. Never bypass governance checks, branch protection or quality gates.
14. If implementation intent is uncertain, stop and obtain clarification from the responsible developer.
15. Do not claim functionality is preserved without supporting evidence.
16. Report all unresolved conflicts, test failures, assumptions and unverified behavior.
17. Do not force-push, reset, delete branches, discard work, merge into protected branches or deploy without appropriate authorization.

**A conflict-free merge is not evidence of a functionally correct integration.**

The merge is acceptable only when the authorized scope, existing functionality, affected business invariants and required verification gates are satisfied.

## Required integration procedure

### 1. Establish identity and preserve work

Record the canonical remote and target branch, source branch, full source and target commit SHAs, merge base(s), current HEAD, worktree status, staged and unstaged changes, untracked files and applicable local scope. Obtain the current canonical target from an authorized authoritative remote lookup. Do not assume local main is current. Do not alter the original worktree to make it clean. Use an authorized isolated checkout for candidate construction and tests; if isolation or preservation cannot be established, block the affected operation. Uncommitted changes must not enter the candidate unless explicitly authorized, reviewed and committed through the normal workflow. Never expose secrets in evidence.

### 2. Establish functional intent and impact

Compare merge-base-to-source, merge-base-to-target and relevant Git history; inspect actual implementations and callers on both sides, including cleanly auto-merged changes. Identify intended behavior and previously fixed defects. Review overlapping files, functions, routes, DTOs, database schemas/migrations, permissions, calculations, shared contracts, tests and direct/indirect consumers. Record each affected feature or invariant, its source of truth, expected combined behavior and required verification. If intent is incompatible or uncertain, stop the affected integration and obtain clarification from the responsible developer; do not infer intent from timestamps, commit order or line count.

### 3. Construct and inspect the candidate

Resolve only authorized changes with the smallest complete, correct, secure and compatible edit. Inspect the candidate against both parents and the merge base; account for removed or replaced functionality, test changes, deletes, renames and unrelated formatting. Never accept a whole side blindly; a targeted choice requires an evidence-backed reason and appropriate authorization for any intentional behavior removal. Preserve the original source and target work. For ERP/POS, follow the current reliability guide: the existing exact two-parent automatic-tree guard rejects conflicted or manually altered candidates; do not bypass it. Resolve conflicts through a separately reviewed source-branch correction and regenerate the supported candidate, or use a separately approved and implemented adapter. Unsupported candidate types remain blocked where their required verification cannot be satisfied.

### 4. Verify the exact candidate

Apply the existing scope, quality and reliability checks as applicable. Execute the feature-preservation matrix and applicable regression, security, compatibility and cross-application tests on the exact candidate, using isolated safe test targets. Include relevant business invariants such as tenant/entity isolation, authorization, stock, tax, accounting, reports, document/printing values, API contracts and migration compatibility. Record actual commands, results, test identities and candidate SHA/tree; compilation, test discovery, screenshots and a conflict-free status alone do not establish preservation. Do not weaken assertions, skip required tests or manufacture evidence. Recheck source and canonical target revisions before integration; if either changes, invalidate candidate-specific approval and evidence and repeat affected verification. If the resulting integrated revision differs from the verified identity, revalidate it before acceptance or release.

### 5. Report and authorize integration

Record the following in the existing authorized evidence/log location (outside application source unless explicitly approved): repository and refs; merge base and exact source/target/candidate identities; original worktree preservation evidence; feature/invariant preservation matrix; affected modules; every conflict and resolution rationale; file/hunk changes and scope approvals; intentional removals and explicit approvals; actual test commands/outcomes; known failures, uncertainties and unverified behavior; current target freshness; required gate results; outstanding approvals and final status. Do not perform a merge, push, deployment or destructive operation merely because this report is complete.

Use BLOCKED when mandatory evidence, clarification, approvals or required gates are missing; use VERIFICATION_FAILED when required checks fail. READY_FOR_AUTHORIZED_MERGE is a reporting label only, available when all required evidence and gates are satisfied for the exact current candidate. It is not merge authorization, an existing executable gate status, or deployment certification.

## Maintainer acceptance scenarios

- Both developers change the same file or function: preserve compatible behavior from both sides or block for clarification.
- A conflict-free merge drops a prior fix or changes an invariant: reject until preservation is demonstrated.
- The original checkout contains staged, unstaged or untracked work: preserve it unchanged; use an isolated candidate or block.
- An unrelated rewrite, formatting change or removed validation/test appears: reject unless separately authorized and verified.
- The target advances after testing: invalidate stale evidence and revalidate the new candidate.
- A required feature, regression, security or compatibility test fails or cannot run: report and block acceptance.
- A merge strategy is unsupported by the current guard: do not bypass; use an approved supported workflow or block.
- All required evidence is present: report readiness only; retain independent authorization and central enforcement.

These scenarios guide agent and maintainer review. The policy document does not itself implement a mechanical semantic-preservation validator, trusted CI, branch rules or new test suites.
