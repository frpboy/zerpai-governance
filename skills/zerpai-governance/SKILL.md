---
name: zerpai-governance
description: >-
  Apply mandatory ZERPAI ERP, POS and shared backend development governance whenever working on these repositories, including investigation, planning, UI edits, bug fixes, features, tests, database or configuration changes, Git operations, merges and releases. Discover local policies, preserve developer work, verify changes and report actual results. Do not apply ZERPAI-specific rules to unrelated projects.
metadata:
  author: ZABNIX
  version: "0.1.0"
  governance-baseline: "1.0.2"
---

# ZERPAI governance

This skill is an agent entry point, not a replacement for repository policy, Git hooks or release gates. The authoritative policy is the ERP repository's `PRE_MERGE_TEST_AND_DEPLOY_GATE.md`. Apply the approved governance revision installed in the working repositories; do not silently fetch, upgrade or mix policy versions. Respect the pilot rollout boundary and the user's authorization.

## Start automatically on relevant tasks

Before editing or executing any write operation:

1. Discover the Git root, remote identities, branch, HEAD, staged/unstaged/untracked work and applicable submodule state. Verify that this is an authorized ZERPAI workspace. For unrelated projects, stop applying this skill.
2. Read the local `ZERPAI_AGENT_BRANCH_POLICY.md`, `GOVERNANCE_VERSION`, `GOVERNANCE_ONBOARDING.md`, and `PRE_MERGE_TEST_AND_DEPLOY_GATE.md`, as applicable. For POS, resolve the approved local ERP companion via `ZERPAI_ERP_DIR`, configured path or verified sibling; read its shared policy. Read `AI_AGENT_MANDATORY_READS.md` when present and follow its applicable mandatory references, architecture, schema, reusables and canonical logs. Resolve repository-relative paths, not personal absolute paths. Do not invent missing documents or claim to have read them. If a required policy or compatible companion is missing, report the blocker before affected work; do not silently substitute an older policy.
3. Check applicable governance versions and actual hook activation. If setup is necessary, use the reviewed repository `scripts/setup-governance.ps1` with authorization; do not overwrite custom hooks or modify local configuration silently. A missing or inactive hook is not a successful enforcement check.
4. Determine the authorized task and writable branch from the local policy and explicit user scope. DEC-091 and repository security rules remain authoritative; never infer authority from Git author, branch name or skill installation. Read-only analysis does not authorize edits, pushes, deployment or live mutations.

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
- A skill is advisory and may not auto-activate on every host. Do not claim universal enforcement. Existing repository startup rules, hooks and CI remain necessary.

## Final report format

Report the task and changed files; baseline and applicable verification with real results; manual checks actually performed; coverage gaps; resolved and remaining defects; repository/branch and exact candidate SHA; commit/push/merge/deploy status; preserved developer work and genuine blockers. For analysis-only work, explicitly mark write/release actions not applicable.
