# Acceptance test matrix

Run these only in disposable Git fixtures. No test may create files in an ERP/POS checkout.

| Case | Command/result |
| --- | --- |
| ERP/POS without skill | Build/commit/push unchanged; no skill files or data under repository root. |
| ERP-only/POS-only | `quality-gate.ps1 -Scope ErpOnly` / `PosOnly`; companion omitted; missing local prerequisites become `BLOCKED`. |
| CrossApp | Supply both roots; verify both SHAs in user-local JSON evidence. |
| Failing check | `-SimulateFailureCheck ERP-BE-BUILD`; nonzero exit and `FAIL` record. |
| Missing prerequisite | Omit required selected root; nonzero exit and `BLOCKED` record. |
| Stale/invalid evidence | `validate-release-evidence.ps1`; nonzero exit. |
| Branch restriction | `validate-branch-name.ps1 -Branch invalid`; nonzero exit. |
| Custom hooks | Set repository-local custom `core.hooksPath`; install reports `BLOCKED` without `-ReplaceExisting`. |
| Install/uninstall | Install; status shows skill path outside root; uninstall restores the saved local configuration. |
| Update/reinstall | Update skill, reinstall hooks, then confirm refreshed state JSON. |
| Unrelated repository | Gate rejects unrecognized remote; no installation attempted. |
