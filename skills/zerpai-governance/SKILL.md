---
name: zerpai-governance
description: >-
  Apply mandatory ZERPAI ERP, POS and shared backend development governance whenever working on these repositories, including investigation, planning, UI edits, bug fixes, features, tests, database or configuration changes, Git operations, merges and releases. Discover local policies, preserve developer work, verify changes and report actual results. Do not apply ZERPAI-specific rules to unrelated projects.
metadata:
  author: ZABNIX
  version: "0.3.0"
  governance-baseline: "1.0.3"
---

# ZERPAI governance

This skill is an advisory agent entry point, not a replacement for repository policy, Git hooks or release gates. The authoritative policy is the ERP repository's `PRE_MERGE_TEST_AND_DEPLOY_GATE.md`. Apply the approved governance revision installed in the working repositories (`GOVERNANCE_VERSION` `1.0.x`); do not silently fetch, upgrade or mix policy versions. Respect the pilot rollout boundary and the user's authorization.

## Start automatically on relevant tasks

Before editing or executing any write operation:

1. Discover the Git root, remote identities, branch, HEAD, staged/unstaged/untracked work and applicable submodule state. Verify that this is an authorized ZERPAI workspace. For unrelated projects, stop applying this skill.
2. Read the local `ZERPAI_AGENT_BRANCH_POLICY.md`, `GOVERNANCE_VERSION`, `GOVERNANCE_ONBOARDING.md`, and `PRE_MERGE_TEST_AND_DEPLOY_GATE.md`, as applicable. For POS, resolve the approved local ERP companion via `ZERPAI_ERP_DIR`, configured path or verified sibling; read its shared policy. Read `AI_AGENT_MANDATORY_READS.md` when present and follow its applicable mandatory references, architecture, schema, reusables and the applicable canonical developer log (discover dynamically as `log-<developer>.md` / repo-relative canonical log, never hardcoded personal paths). Resolve repository-relative paths, not personal absolute paths. Do not invent missing documents or claim to have read them. If a required file is absent from the workspace root, follow the missing-file import provisions below before declaring a blocker; do not silently substitute an older policy.
3. Check applicable governance versions and actual hook activation. If setup is necessary, use the reviewed repository `scripts/setup-governance.ps1` with authorization; do not overwrite custom hooks or modify local configuration silently. A missing or inactive hook is not a successful enforcement check.
4. Determine the authorized task and writable branch from the local policy and explicit user scope. DEC-091 and repository security rules remain authoritative; never infer authority from Git author, branch name or skill installation. Read-only analysis does not authorize edits, pushes, deployment or live mutations.

## When governance files are missing (import provisions)

A required governance file may be absent from the workspace root (fresh clone, POS-only checkout, partial workspace, or a branch that does not carry the governance files). Do not stop at the first missing file and do not invent its contents. Resolve it using the first applicable option below, in this order:

- **Option A — Companion repository (POS first):** if an approved local companion checkout (for POS, the ERP companion resolved via `ZERPAI_ERP_DIR`, configured path or verified sibling) contains the file, read it from there. Reading from the companion does not authorize writing to the companion.
- **Option B — Bundled skill references:** this skill ships reference copies of the governance 1.0.3 files under `references/erp/` and `references/pos/` (see "Bundled governance references" below and the `INDEX.md` in each folder for the workspace target path of every file). Use the bundled copy when the workspace and companion lack the file. Verify the bundled `GOVERNANCE_VERSION` matches the workspace baseline before relying on it; bundled copies are reference inputs, not a policy upgrade.
- **Option C — This repository's governance branch:** fetch the file from the repository's own governance branch (`governance/main`, or the governance branch named by local configuration) on the repository's existing configured remote, using ordinary Git read operations (for example `git fetch` of that branch followed by `git show governance/main:<path>`). First verify the remote identity matches the authorized ZERPAI repository. Import the file as a reference copy only (see safeguards).
- **Option D — Configured governance source:** use a governance directory configured for this developer or machine (`ZERPAI_GOVERNANCE_DIR` or the path named in local repository configuration), if one is set and the files are present there.
- **Option E — Ask the developer:** if none of the above resolves the file, present the options explicitly: import from the governance branch, point to a local checkout that has the files, continue with read-only analysis only, or stop. Never guess a source, a remote, or a version.

Import safeguards (all options):

- Import only from approved sources: the repository's own configured remote, the approved companion, or a configured local governance directory. Never fetch governance files from an unrelated repository, a personal fork, or the public internet.
- Verify the imported `GOVERNANCE_VERSION` is compatible with the workspace baseline (`1.0.x`); on a version mismatch or a mixed-version set, stop and report instead of mixing policy versions.
- Never overwrite an existing local file. A file present in the workspace always wins over an imported copy.
- Imported files are read-only reference copies: keep them outside the tracked working tree where practical (for example a clearly named local reference folder), and never stage, commit or push them into an application branch unless local policy explicitly requires the file at the root and the user authorizes adding it.
- Record every import in the completion report: which files, which option and source were used, and the source branch and commit SHA the files came from.
- If no approved source can provide a required file, that file remains a genuine blocker: report it before affected work, exactly as before.

## Bundled governance references

This skill package bundles reference copies of the approved governance 1.0.3 files so a workspace that lacks them is never a dead end:

- `references/erp/` — ERP gate (`PRE_MERGE_TEST_AND_DEPLOY_GATE.md`), branch policy, onboarding, mandatory reads, changelog, `GOVERNANCE_VERSION`, plus the ERP quality gate, setup script, regression registry, staged-scope validator and Husky hooks (flattened as `scripts-*` / `hooks-*`; each folder's `INDEX.md` maps every bundled file to its workspace target path).
- `references/pos/` — POS agent prompt, branch policy, Git workflow, daily merge plan, changelog, `GOVERNANCE_VERSION`, secret-free staging runbook (`DEPLOY_STAGING.md`), plus the POS quality gate, setup script and Husky hooks (same mapping convention). Note: `AGENTS.md`, `DECISIONS.md`, and `ZERPAI_ERP_MASTER_AUTHORITATIVE_GUIDE.md` reside in the ERP repository (`zerpai-new`), not in `zerpaiposnew`.
- `scripts/preflight.ps1` — Read-only environment, Git, tool, evidence, and AWS identity preflight check (`PASS` / `FAIL` / `BLOCKED`).
- `scripts/bootstrap-dev.ps1` — One-command developer bootstrap: resolves/clones ERP & POS repos, creates a clean `zerpai-new-gate` worktree on `origin/PlatformCatalyst/main` when the developer's ERP checkout is on another branch or dirty, sets `ZERPAI_ERP_DIR`, writes gitignored `zerpai.local.json`, and runs `preflight.ps1`.
- `scripts/import-governance.ps1` — One-step helper to fetch missing governance files from `origin/governance/main` into `.governance-ref/` and print the source SHA.
- `templates/zerpai.local.json.example` — Local-only (gitignored) repo-path template for ERP, POS frontend, and POS backend roots.

Rules for bundled files:

- A file present in the workspace (or the approved companion) always wins over the bundled copy. Bundled copies never override local policy and never authorize anything by themselves.
- Bundled scripts and hooks are reference copies for the import provisions: when a workspace lacks `scripts/quality-gate.ps1`, `scripts/setup-governance.ps1` or the hooks, they may be imported under the import safeguards above (target paths per `INDEX.md`), and setup still requires authorization (step 3). Never execute a bundled script directly from the skill folder as a substitute for the workspace's own gate when the workspace has one.
- Executable deployment scripts (`deploy-staging.ps1`, `deploy-production.ps1`, `rollback-production.ps1`) and CI workflows are deliberately NOT bundled: `references/pos/DEPLOY_STAGING.md` is a secret-free runbook only, and deployments remain governed by the repository's `assert-release-gate.ps1` and explicit authorization.
- If a bundled `GOVERNANCE_VERSION` differs from the workspace baseline, treat the bundle as stale: prefer Options A, C or D, and report the mismatch.

## Execute the mandatory sequence

Follow the repository policy's 13 steps in order, recording actual evidence. For read-only tasks, perform relevant discovery and analysis only, and mark implementation/release steps not applicable.

1. **Read and understand:** load applicable instructions, preserve existing work.
2. **Analyze:** trace affected frontend, routing, provider/API client, backend guard/tenant middleware/service, database, accounting/stock/audit and ERP/POS contracts. Identify regression risks.
3. **Baseline:** run relevant existing tests before edits where applicable. Record pre-existing failures using evidence; unchanged test files alone are not proof.
4. **Implement:** smallest authorized change; preserve architecture, reusables, tenant isolation, security and business integrity.
5. **Test:** run applicable frontend/backend builds, analysis, tests and business/contract checks. Use the existing gate and its actual supported parameters; inspect script help/source if uncertain. Do not force a narrower scope than the outgoing changes warrant.
6. **Functional verification:** exercise affected flows where required, including navigation, permissions, loading/empty/error states, data and calculations. Record manual verification only if performed. Missing automated coverage is technical debt, not a substitute for mandatory verification.
7. **Fix and retest:** stop the affected operation on failures, diagnose the real cause, fix within authorized scope and repeat applicable checks. Never weaken security or assertions merely to obtain green tests.
8. **Review and log:** inspect the complete diff and update applicable canonical logs using the required append-only integrity procedure. Preserve unrelated work and secrets; never stage AGENTS.md where prohibited.
9. **Commit/push:** only if authorized; stage exact intended files and use normal Git workflows and active hooks. Do not bypass hooks, force-push, silently stash, reset or overwrite local work.
10. **Merge verification:** inspect source/target revisions and test the integrated candidate. Do not treat source-only verification as merge verification.
11. **Deployment verification:** require explicit authorization, target/environment verification, rollback readiness, all required automated/manual checks and valid Full-mode evidence. Never deploy merely on a successful push. Keep staging and production rollback separate.
12. **Post-deployment verification:** when deployment was authorized and performed, verify the deployed revision, health, authentication, affected workflows, console and backend logs. Report defects and follow authorized correction/rollback procedures.
13. **Completion report:** summarize changes, real test results, actual manual checks, gaps, issues fixed, Git branch and SHAs, publication/deployment status and blockers.

## Enforcement boundaries

- Use repository-relative scripts and configured companion paths. ERP-only work can run without POS when supported by the installed gate; POS v1.0.2 delegates to ERP and needs a compatible local ERP checkout. CrossApp and Full require both.
- Use the existing gate's Baseline, PrePush, MergeCandidate and Full modes as applicable. Preserve `BASELINE_ONLY`, `PUSH_VERIFIED`, `MERGE_VERIFIED`, `DEPLOY_VERIFIED` and `BLOCKED` distinctions; do not manufacture evidence or claim unexecuted checks passed.
- Treat `PASS`, `FAIL`, `BLOCKED`, `NOT RUN` and `NOT APPLICABLE` accurately. Skipped checks are not passes. Required unavailable verification blocks the corresponding operation. Consult `scripts/regression-registry.json` for applicable historical regressions.
- The v1.0.2 generated POS metadata exception is implemented by the gate, not an agent permission to ignore arbitrary dirty files. Do not broaden it or relax merge/release verification.
- No automatic governance upgrades, application branch merges, permission changes, production access, live database writes or deployments. Inspect workflow triggers before authorized pushes that may deploy; stop if deployment would exceed authorization.
- **DEC-091 Rule 10 Staging Exception:** Staging-only deployment is permitted *only* when all three conditions hold: (1) explicit user/maintainer authorization for staging, (2) `quality-gate.ps1 -Mode Full` passed with `DEPLOY_VERIFIED` (`< 24h`, matching ERP/POS HEAD SHAs), and (3) the repository's `assert-release-gate.ps1` passes. Production deployments and `rollback-production.ps1` remain strictly prohibited without separate explicit production approval.
- **Developer-Branch Compatibility:** Non-`DEC-091` developer branches (e.g. `muzammil/main`) may run read-only discovery, local tests, and a separate clean ERP worktree on `origin/PlatformCatalyst/main` for `ZERPAI_ERP_DIR` gate checks; do not push to protected `DEC-091` branches or `main` without maintainer approval.
- A skill is advisory and may not auto-activate on every host. Do not claim universal enforcement. Existing repository startup rules, hooks and CI remain necessary.

## Live terminal progress and execution observability (mandatory)

Whenever a long-running operation (>30 seconds) is initiated across ERP, POS, backend, database, infrastructure, or deployment workflows (including `pg_dump`, `pg_restore`, migrations, replication/sanitization, Flutter builds/analysis, NestJS builds/tests, Docker builds, AWS CodeBuild, ECS/CloudFront deployments, Terraform, Git clone/push/dependency install, large transfers, and automated tests):

- **Separate visible terminal**: Automatically open a separate, visible PowerShell window (`E:\zerpai-consultant-work\scripts\Invoke-MonitoredCommand.ps1` / `Watch-MonitoredTask.ps1` or equivalent) displaying live progress every 5–10 seconds, keeping it open during and after completion for inspection. Avoid duplicate windows for the same process.
- **Required live telemetry**: Task name/ID, current phase, PID, start/elapsed time, last activity timestamp, current operation, files/data/speed/percentage/ETA where measurable (never fabricate), CPU & memory utilization, warnings/errors, and final exit code.
- **Persistent logs & secret hygiene**: Stream stdout/stderr into timestamped log files outside Git repositories (under `E:\zerpai-consultant-work\logs\` for consultant work, or an appropriate local non-tracked logs directory for regular ZERPAI work). Never include passwords, API keys, auth tokens, or connection secrets in monitoring output, and never expose internal monitoring logs to consultants.
- **Stall detection**: Distinguish `RUNNING`, `WAITING`, `SLOW`, `POSSIBLY STALLED`, `FAILED`, and `COMPLETED`. If no measurable progress occurs for >60s, warn and investigate CPU, file growth, network, DB wait events, or external service status before declaring stalled—never auto-kill merely for silence.

## Final report format

Report the task and changed files; baseline and applicable verification with real results; manual checks actually performed; coverage gaps; resolved and remaining defects; repository/branch and exact candidate SHA; commit/push/merge/deploy status; preserved developer work and genuine blockers. For analysis-only work, explicitly mark write/release actions not applicable.
