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

Hook installation requires explicit developer approval and uses repository-local Git configuration:

```powershell
.\scripts\hook-status.ps1 -RepoRoot C:\work\zerpai-new
.\scripts\install-hooks.ps1 -RepoRoot C:\work\zerpai-new
.\scripts\uninstall-hooks.ps1 -RepoRoot C:\work\zerpai-new
```

An existing custom `core.hooksPath` is reported and preserved unless the developer explicitly selects `-ReplaceExisting`. Uninstall restores the saved setting only when the active path belongs to this skill.

## Update and rollback

```powershell
npx skills update zerpai-governance
npx skills list -g
```

Before updating, run `hook-status.ps1` for each opted-in repository. Update the skill, then reinstall its hooks to refresh their copied executable. To roll back, reinstall the previous reviewed skill version and run `install-hooks.ps1 -ReplaceExisting`; or run `uninstall-hooks.ps1` to return to the saved repository-local hook configuration.

## Package layout

- `scripts/` active standalone engine, preflight, evidence, validation, and hook lifecycle.
- `hooks/` hook templates copied outside application checkouts.
- `references/` historical 1.0.3 policy and application-side scripts retained separately; they are never executed or imported automatically.

## Cortex unified gateway

See [Cortex integration](skills/zerpai-governance/CORTEX_INTEGRATION.md) for the same-HTTPS-origin, single-authority ATCP and engineering-memory workflow. Installation does not activate the gateway or change existing workspaces.
