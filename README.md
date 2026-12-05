# ZERPAI Governance Skill

The main branch contains the **0.6.0-alpha.3 maintainer testing build** of the standalone, opt-in quality and governance package for ZERPAI ERP/POS work. The last approved stable version remains 0.5.0. Do not update other developers to the alpha before maintainer acceptance. See [the alpha testing guide](skills/zerpai-governance/ALPHA_GUIDE.md). Installing it does not add tracked files, generated artifacts, hooks, or configuration to an application repository. Governance evidence and optional hook executables live in the user-local data directory.

## Reliability upgrade candidate

The additive 0.6.0-rc1 reliability guard is available for shadow testing: see [the integration guide](skills/zerpai-governance/RELIABILITY_GUIDE.md). It does not replace the existing gate or authorize any deployment. Stable version remains unchanged pending acceptance.

## Optional LeanCTX compatibility

See [LCCP-001](skills/zerpai-governance/policies/LEANCTX_COMPATIBILITY_POLICY.md) for read-only status inspection and developer-controlled compatibility options. LeanCTX enforcement is never changed automatically.

## Governed minimal-change task

SMCP-001 is mandatory for an AI agent that activates this skill, but has no effect on developers without optional enforcement. Initialize a user-local scope before an application write, then pass `-EnforceChangeScope -ChangeScopePath <scope.json>` to `quality-gate.ps1`. The validator fails closed for missing/invalid metadata, protected or out-of-scope changes, and formatting-only modifications.

## Install

```powershell
npx skills add https://github.com/frpboy/zerpai-governance --skill zerpai-governance -g
```

From the installed skill directory, verify a checkout without changing it:

```powershell
.\scripts\preflight.ps1 -ErpRoot C:\work\zerpai-new
.\scripts\quality-gate.ps1 -Mode Baseline -ErpRoot C:\work\zerpai-new -Scope ErpOnly
```

Pass `-PosRoot` or set `ZERPAI_POS_DIR` when needed. `CrossApp` and `Full` require both verified roots. The gate records missing prerequisites as `BLOCKED`, with results under `%LOCALAPPDATA%\ZERPAI\governance` (or `$XDG_STATE_HOME/zerpai-governance` where set).

## Optional hooks

Known limitation: changing a repository's origin URL after installing hooks changes its governance data identity. Restore the original URL before uninstalling, or inspect the saved hook configuration and restore it manually.

Optional hook configuration is a separate human-operated action, never part of skill/agent setup. Inspect existing effective, inherited and default hooks first; the installer refuses any pre-existing configuration or custom default hooks and requires explicit developer confirmation.

```powershell
.\scripts\hook-status.ps1 -RepoRoot C:\work\zerpai-new
.\scripts\install-hooks.ps1 -RepoRoot C:\work\zerpai-new -DeveloperConfirmed
.\scripts\uninstall-hooks.ps1 -RepoRoot C:\work\zerpai-new -DeveloperConfirmed
```

Existing custom, inherited or default hooks are never overridden. The legacy replace switch now fails closed. Uninstall is human-confirmed, checks exact local/effective ownership, and preserves saved files. Restoring a nonempty legacy setting requires separate explicit confirmation.

## Update and rollback

```powershell
npx skills update zerpai-governance
npx skills list -g
```

Before updating, inspect hook status for each opted-in repository. Skill updates do not change hooks. Existing managed copies and prior hook data require developer reconciliation before any refresh/reinstall; do not override them. For rollback, use a separately preserved reviewed skill installation. The optional uninstaller restores the saved local setting only with explicit confirmation. No agent may change Git configuration.

## Package layout

- `scripts/` active standalone engine, preflight, evidence, validation, and hook lifecycle.
- `hooks/` hook templates copied outside application checkouts.
- `references/` historical 1.0.3 policy and application-side scripts retained separately; they are never executed or imported automatically.

## Cortex unified gateway

See [Cortex integration](skills/zerpai-governance/CORTEX_INTEGRATION.md) for the same-HTTPS-origin, single-authority ATCP and engineering-memory workflow. Installation does not activate the gateway or change existing workspaces.
