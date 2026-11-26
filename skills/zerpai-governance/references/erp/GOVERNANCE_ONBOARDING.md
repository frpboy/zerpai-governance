# ZERPAI Developer Governance Onboarding

Shared release-gate and Git-hook workflow for **ZERPAI ERP** and **ZERPAI POS** (preserving `DEC-091` direct working-branch development).

## 1. Receiving Governance Changes
- **Existing developers (selective update without unrelated application history)**:
  `governance/main` is branched from canonical `main` and contains **only** approved governance files. Merging `governance/main` into your working branch brings in the governance rules, hooks, and scripts without importing unrelated developer or pilot application commits:
  ```powershell
  # In ERP (ZABNIX/zerpai-new):
  git fetch origin governance/main
  git merge origin/governance/main --no-edit
  .\scripts\setup-governance.ps1

  # In POS (ZABNIX/zerpaiposnew, using your configured remote e.g. upstream or origin):
  git fetch upstream governance/main
  git merge upstream/governance/main --no-edit
  .\scripts\setup-governance.ps1
  ```
- **New developers**: Clone the repository and run `.\scripts\setup-governance.ps1` once.

## 2. One-Time Setup
```powershell
# In ERP or POS repository root:
.\scripts\setup-governance.ps1
```
- Activates `.husky` hooks (`core.hooksPath`) without overwriting custom hooks, and explicitly reports `Hooks Active : YES/NO`.
- Checks required tools (`git`, `git-bash`, `node`, `npm`, `flutter`, `dart`).
- Discovers the companion repository automatically if present.

### Standalone vs. Paired Repository Requirements
- **Standalone ERP (`zerpai-new`)**: Runs `GovernanceOnly` and `ErpOnly` checks independently without a POS clone. `CrossApp` and `Full` release verification require the companion POS repository.
- **POS (`zerpaiposnew`)**: POS `scripts/quality-gate.ps1` delegates to the centralized ERP `scripts/quality-gate.ps1` so there is one authoritative gate implementation. Running POS `PrePush` / `quality-gate.ps1` therefore requires a local ERP checkout (`ZERPAI_ERP_DIR` or sibling `zerpai-new` directory); if ERP is not found, POS `quality-gate.ps1` fails closed.

### Optional Companion Path Configuration
For paired repositories in non-standard folders (or `CrossApp` / `Full` checks):
```powershell
$env:ZERPAI_ERP_DIR = "C:\path\to\zerpai-new"
$env:ZERPAI_POS_DIR = "C:\path\to\zerpaiposnew"
```

## 3. How the Quality Gate & Agent Skill Work
- **`zerpai-governance` Agent Skill (advisory)**: Automatically activates on ZERPAI ERP/POS tasks to enforce dynamic repo/branch/log discovery and the 13-step sequence in [PRE_MERGE_TEST_AND_DEPLOY_GATE.md](PRE_MERGE_TEST_AND_DEPLOY_GATE.md). The skill is advisory; repository hooks and `quality-gate.ps1` remain mandatory for all manual and agent workflows.
- **Pre-commit (`.husky/pre-commit`)**: Blocks accidental `AGENTS.md` commits and runs quick syntax/build checks on staged files.
- **Pre-push (`.husky/pre-push`)**: Automatically detects outgoing scope from your commits:
  - `GovernanceOnly`: Validates governance `.ps1` AST, hook shell syntax, and policy/registry references.
  - `ErpOnly` / `PosOnly`: Runs build, static analysis, and unit tests for the changed app only.
  - `CrossApp`: Runs both ERP and POS suites when shared contracts/DTOs or both apps are modified.
- **When a test fails**: The hook blocks the push with a non-zero exit code. Fix the failing test or code and re-run; never bypass hooks with `--no-verify`.

## 4. Manual & Full Release Verification
- `PUSH_VERIFIED` (from `PrePush`) **never** authorizes deployment.
- Staging and production deployments require `.\scripts\quality-gate.ps1 -Mode Full` (`DEPLOY_VERIFIED`) plus controlled manual verification of affected flows (CRUD, auth/tenant isolation, console/logs, calculations) per [PRE_MERGE_TEST_AND_DEPLOY_GATE.md](PRE_MERGE_TEST_AND_DEPLOY_GATE.md).

## 5. Working Branches Preserved (`DEC-091`)
- Your existing working branches remain unchanged; no mandatory PRs, single-person approvals, or unrelated workspace-cleanliness locks are imposed.

## 6. Future Governance Update Procedure
1. Identify the required policy or enforcement improvement.
2. Update the dedicated `governance/main` branch.
3. Review the exact governance changes.
4. Execute applicable verification (`GovernanceOnly` + hook/guard checks).
5. Correct any failures.
6. Update `GOVERNANCE_VERSION` and `GOVERNANCE_CHANGELOG.md`.
7. Commit and publish the verified governance revision (with corresponding `governance-vX.Y.Z` tag).
8. Selectively distribute the reviewed governance changes to the canonical application branches.
9. Notify developers of the new governance version.
10. Developers integrate the approved update into their existing working branches and run `.\scripts\setup-governance.ps1`.

