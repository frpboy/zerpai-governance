# POS governance references (bundled, governance 1.0.3)

Reference copies bundled with the zerpai-governance skill. Workspace copies always win. Scripts and hooks are flattened with a prefix; restore to the target path when importing.

Targets:
- `POS_AGENT_PROMPT.md`, `ZERPAI_AGENT_BRANCH_POLICY.md`, `GIT_WORKFLOW.md`, `DAILY_MERGE_PLAN.md`, `GOVERNANCE_CHANGELOG.md`, and `GOVERNANCE_VERSION` go to the POS repo root.
- `DEPLOY_STAGING.md` is a secret-free staging deployment and rollback runbook (reference only; `deploy-staging.ps1` stays in the repo).
- `scripts-quality-gate.ps1` -> `scripts/quality-gate.ps1`
- `scripts-setup-governance.ps1` -> `scripts/setup-governance.ps1`
- `hooks-pre-commit` -> `.husky/pre-commit`
- `hooks-pre-push` -> `.husky/pre-push`
