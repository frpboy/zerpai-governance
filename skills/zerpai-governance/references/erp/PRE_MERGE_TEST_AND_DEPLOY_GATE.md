# ZERPAI — Mandatory Development, Testing, Git & Deployment Rules

> **AUTHORITATIVE OPERATING POLICY — ZERPAI ERP + ZERPAI POS + SHARED BACKEND**
> Every developer and AI agent MUST follow this 13-step operational sequence for **every** task—including minor UI edits, bug fixes, new features, backend/DB changes, config updates, and merges. AI agents with the `zerpai-governance` skill installed apply this policy automatically; local startup files (`AI_AGENT_MANDATORY_READS.md` when present) provide project-specific architecture and schema references.

---

## 1. Core Principles & Multi-Developer Compatibility (`DEC-091`)
- **Strict on quality & verification; flexible on team collaboration.**
- Preserve `DEC-091` direct working-branch workflows for authorized branches (see `ZERPAI_AGENT_BRANCH_POLICY.md` and existing team working branches).
- **Do NOT** require a single mandatory administrator, compulsory PRs on every developer branch, blanket branch protection rules, restrictions on `git fetch`/`git pull`, developer-specific filesystem paths, or requiring another developer's active workspace to be clean.
- Apply the **exact same quality standards** to every developer and AI agent independently.

### Status Definitions
- **`PASS`**: Executed cleanly (`exit 0`), 0 unexpected errors/warnings, assertions verified.
- **`FAIL`**: Non-zero exit code, assertion/data/UI defect, or unexpected 4xx/5xx (**blocks release**).
- **`BLOCKED`**: Required functional/automated verification unavailable (**blocks release**).
- **`NOT RUN`**: Required check not executed on the exact candidate revision (**never treat as `PASS`**).
- **`NOT APPLICABLE`**: Genuinely inapplicable, with explicit justification.

---

## 2. Mandatory 13-Step Operational Sequence

### Step 1 — Read and Understand
- Read all mandatory governance, architecture, `current schema.md`, `REUSABLES.md`, and the applicable canonical developer log (e.g. `log-<developer>.md` in the active repository root).
- Verify repository root, current branch, `git status`, and existing developer changes (preserve all unrelated work; never stage/commit `AGENTS.md`).

### Step 2 — Analyze Before Implementation
- Trace complete end-to-end impact: `Flutter Route/Provider/ApiClient → NestJS Controller/Guard/TenantMiddleware → Service → PostgreSQL → Stock/Accounting/Audit → Response → POS/R33 Compatibility`.
- Identify existing functionality that could regress.

### Step 3 — Establish the Baseline
- Run relevant existing tests (`.\scripts\quality-gate.ps1 -Mode Baseline -AllowDirtyBaseline` or targeted suites) and inspect current behavior before editing.
- Record any pre-existing failures so they are not confused with new defects.

### Step 4 — Implement
- Make the smallest surgical change within authorized scope.
- Preserve existing architecture, reusables, business logic, RBAC/tenant isolation, and DB integrity. Never modify unrelated code.

### Step 5 — Test the Implementation
Execute all applicable existing tests:
- Frontend static analysis (`flutter analyze`) and unit/widget tests (`flutter test`) across ERP and affected POS modules.
- Backend compilation (`npm run build`), type checking, and unit/integration Jest suites (`npm test -- --runInBand`).
- API request/response contract compatibility and Tenant Access Matrix (`BRANCH` 1-branch, `BRANCH` multi-branch, `ORG` 0-branch, `ORG` + branches).
- Database & business integrity checks where applicable, plus production-mode build verification for releases.
- Run complete existing automated regression suites before merging into shared integration/release branches or deploying. **Do not limit verification exclusively to newly modified files.**

### Step 6 — Functional and Manual Verification
Where automated coverage does not yet exist, perform controlled manual verification of affected pages and workflows:
- Create/read/update/delete, navigation & deep links, auth & permissions, org/branch access, loading/empty/error states, API responses, browser console errors, backend runtime logs, DB effects, and business calculations.
- **Never** claim a manual test was completed if it was not actually performed.
- Record missing automated coverage as technical debt (it does not permanently block development when genuinely verified manually, but unavailable mandatory verification remains `BLOCKED`).

### Step 7 — Fix Every Discovered Issue
If **any** unexpected defect, warning, test failure, regression, wrong data, or merge conflict is found:
1. Stop the affected subsequent operation immediately.
2. Report the exact issue to the developer.
3. Identify root cause and fix within authorized scope.
4. Repeat affected tests and broader verification.
- Never suppress errors (`|| true`), weaken assertions, or bypass security controls.

### Step 8 — Final Review & Canonical Logging
- Review complete `git diff`: no unrelated changes, unintended deletions, exposed secrets, weakened auth/permissions, or accidental schema edits.
- Append a verified entry to the applicable repository canonical developer log (`log-<developer>.md`) using append-only UTF-8 write with byte-prefix SHA-256 verification.

### Step 9 — Commit and Push
- Preserve `DEC-091` and existing working branches. Stage exact intended files only (never `git add .`, never `AGENTS.md`).
- Push only to authorized branches after applicable verification passes (`.husky/pre-commit` and `.husky/pre-push` enforce fail-closed local checks).

### Step 10 — Merge Verification
- Inspect latest source and target revisions (`git merge-tree --write-tree`), resolve conflicts carefully (never blanket `ours`/`theirs`), and **test the resulting integrated code**—not merely the source branch.

### Step 11 — Deployment Verification
- Before deployment, verify target commit & environment, confirm required automated/manual tests passed with 0 unresolved defects, verify FE/BE compatibility, config, rollback readiness, and explicit deployment authorization.
- Run `.\scripts\quality-gate.ps1 -Mode Full` (writes `DEPLOY_VERIFIED` evidence enforced by `assert-release-gate.ps1`). Never deploy merely because a build or push succeeded.
- **Rollback Safety:** Never run `scripts/aws/rollback-production.ps1` on staging. Keep staging and production rollback procedures strictly separated.

### Step 12 — Post-Deployment Verification
- Verify the actual deployed application: authentication (Admin, Operational Org, Branch users), affected workflows, dependent modules, browser console, backend logs, `/version.json`, and `/api/v1/health`.
- Report any post-deploy issue immediately and execute correction or authorized rollback.

### Step 13 — Completion Report
Every completed task must report: task implemented, modified files, frontend/backend tests executed with actual pass/fail results, manual verification performed, automated coverage gaps, issues fixed, Git branch/commit details, deployment status (if applicable), and remaining blockers.

---

## 3. Mandatory Regression Reference (`REG-001` – `REG-022` & 21 Modules)
- **Module Coverage Matrix:** Authentication, Users & roles, Organization & entities, Routing, Items, Inventory, Procurement, Purchases, Sales, Customers & vendors, POS, Accounting, Reports, Taxation, Printing, Settings, UI, Database, Infrastructure, Performance, Security.
- **Historical Regression Registry ([`scripts/regression-registry.json`](scripts/regression-registry.json)):** Must be consulted for relevant functional testing on every change. Whenever future development touches a module with a `BLOCKED` entry (`REG-002`, `REG-005`–`016`, `018`–`020`), extend permanent automated regression coverage as part of that task.

---

## 4. Deferred Infrastructure Improvements (Tracked Technical Debt)
The following remain scheduled future engineering improvements (not immediate blockers for daily development when covered by existing suites + verified manual checks):
- Completing automated specs for all `REG-001`–`REG-022` entries and full 21-module automated coverage.
- Comprehensive isolated PostgreSQL integration test harness (`ZERPAI_TEST_DB_URL`) and POS `integration_test/` E2E suite.
- Full CI/CD architecture redesign, artifact signing/attestation, and optional GitHub repository admin settings.
