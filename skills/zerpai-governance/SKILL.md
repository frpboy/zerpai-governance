---
name: zerpai-governance
description: >-
  Opt-in ZERPAI governance and development-quality enforcement for authorized ERP,
  POS, and shared-contract work. Runs its checks, evidence store, and optional Git
  hooks from this installed skill; never requires governance files in an application.
metadata:
  author: ZABNIX
  version: "0.4.0"
  governance-baseline: "1.0.3"
---

# ZERPAI Governance 0.4.0

This is an opt-in, standalone governance package. It applies only after the developer invokes it or installs its hooks for an authorized ZERPAI repository. It does not alter ordinary ERP/POS development, CI, deployment, or Git behavior when absent.

## Start

1. Discover the Git root, remote, branch, HEAD, worktree state, and requested ERP/POS roots. Preserve existing work.
2. Read applicable policy from `references/` as historical guidance; application-local policy remains authoritative when it exists, but its absence is not an error for this skill.
3. Run `scripts/preflight.ps1` then `scripts/quality-gate.ps1` from this installed directory. Use `-ErpRoot`, `-PosRoot`, or `ZERPAI_ERP_DIR` / `ZERPAI_POS_DIR`.
4. Install hooks only with explicit developer authorization: `scripts/install-hooks.ps1 -RepoRoot <root>`. The installer preserves a pre-existing custom hook path and uses repository-local configuration only.

## Gate semantics

`quality-gate.ps1` supports `Baseline`, `PrePush`, `MergeCandidate`, and `Full`, plus `Auto`, `GovernanceOnly`, `ErpOnly`, `PosOnly`, and `CrossApp` scopes. ERP-only and POS-only gates do not require a companion. CrossApp and Full require both roots. Missing tools, roots, manifests, or release evidence are recorded as `BLOCKED`; a discovery listing is never an executed test. Evidence is stored in user-local governance data, keyed by repository identity and commit/worktree state.

The gate records real command exit codes and exact SHAs. It never creates `DEPLOY_VERIFIED`; Full only reports a candidate requiring an independently authorized release workflow and valid release evidence. No deployment, database mutation, merge, or push is authorized by this skill.

## Hooks and rollback

Use `scripts/hook-status.ps1 -RepoRoot <root>` to inspect installation. `scripts/uninstall-hooks.ps1 -RepoRoot <root>` removes only this skill's currently active hook path and restores the saved local setting when safe. Hooks are stored in user-local data, never under an application worktree.

## Historical references

`references/erp` and `references/pos` are preserved historical copies of the 1.0.3 policy and old application-side scripts. They are documentation/reference inputs, not active executables and must not be copied into applications automatically.
