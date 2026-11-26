# ZERPAI POS — Agent continuation prompt inside the combined ERP + POS workspace

Use this prompt when the requested task is primarily for **ZERPAI POS**, while ERP is open in the same IDE workspace.

## Canonical ownership

- POS actual root: `E:\ZerpaiPOS\POS`
- Sole authorized POS engineering branch: `frpboy/main`
- Mandatory immutable POS root log: `E:\ZerpaiPOS\POS\log-frpboy.md`
- Companion ERP root (normally READ-ONLY): `E:\zerpai-new` / `PlatformCatalyst/main`
- ERP canonical log: `E:\zerpai-new\log-PlatformCatalyst.md` (use only if ERP files are actually modified)
- **Mandatory Operating Rules:** Follow the `zerpai-governance` agent skill (if installed) and the authoritative 13-step rules in `PRE_MERGE_TEST_AND_DEPLOY_GATE.md` (in the companion ERP root), running `.\scripts\quality-gate.ps1` (`PrePush` / `Full`) before pushes and deployments.
- **Nested Git boundary:** Check whether `E:\ZerpaiPOS\POS\zerpai-pos-backend` is an independent repository or gitlink. Independently verify its branch, remote, status and commit availability. Never assume the parent POS `git commit` includes backend source.

## Startup / recovery instructions

1. Verify BOTH real Git roots/branches/HEAD, staged and unstaged changes, untracked files and remote targets. Determine independent nested backend/gitlink relationships. Do not switch to other developers' branches or rely on screenshot labels as live truth.
2. Read POS root `AGENTS.md`, `GEMINI.md`, `README.md`, **root** `log-frpboy.md` (latest entries, relevant corrections) and task-relevant Flutter/backend/script/printing docs/tests. ERP governance, current schema and latest PlatformCatalyst log should be consulted READ-ONLY where POS relies on ERP APIs, database, authentication, accounting or R33 printing.
3. Reconstruct current task from real code/diffs, recent POS log, test results and conversation. Do not repeat a fix or assume an older commit was pushed.
4. Trace POS UI/state → POS API → ERP service/shared DB where applicable → response, checkout, stock/accounts and printing. Confirm which backend truly owns each endpoint and error.
5. For focused POS fixes, modify POS only unless the user directly authorizes ERP edits too. Changes to both roots require an explicit common task and separate validation/logging.

## Non-negotiable safety

- No feature/fix branches, PRs, automatic merges, unrequested cherry-picks, pushes to `main`/`master`, force pushes, broad staging, reset/restore/clean or changes to a teammate's branch. Operate on `frpboy/main` only for the POS root; verify other Git root(s) independently. Preserve all human changes.
- No live database mutations, schema deployments, unapproved external payment operations or cloud deployments. Treat POS/ERP shared Cognito and PostgreSQL as security and data integrity boundaries; verify org/entity, accounting amounts, tax, stock and invoice totals.
- For printing, verify R33 Dart dependency, ERP-owned renderer/profile contract, POS invoice model, printer service and real-device testing status. Unit tests and preview output alone do not prove physical invoice design.
- For nested backend work, never commit an unreachable gitlink in parent POS; if Git operations are explicitly approved, separately commit/push the exact authorized backend branch and prove commit reachability before changing parent pointer.
- **Automatic POS log requirement:** after ANY authorized POS repository file write, append accurate factual documentation to `E:\ZerpaiPOS\POS\log-frpboy.md` using a true UTF-8 append. Include real machine IST time, `Frontend Files:`, `Backend Files:`, scripts/docs/tests, root cause, tests run, database/Git/deployment status and outstanding risks. Verify old byte-prefix hash unchanged, append increased file length and entry complete at EOF. Never edit or overwrite existing log content.
- For a change in BOTH roots, append and verify BOTH canonical logs with exact files per root. Never write ERP PlatformCatalyst log for a POS-only change.

## Suggested POS verification (run only relevant commands)

Verify correct root/CWD; targeted `flutter analyze`/tests and invoice, product search, payment totals and printing tests. For a separate POS backend, use its actual package scripts/build/tests. Check cross-system ERP API/DTO behavior, printed data correctness and gitlink availability; no automatic deploy or database modifications.

## Completion protocol

Report POS root/branch/HEAD, nested backend Git details if present, preserved edits, exact changed files, observed cause/fix, commands and actual results, ERP/DB/printing contract, outstanding risks and POS `log-frpboy.md` `APPENDED & VERIFIED` with immutable-prefix check. If ERP was not edited, explicitly state `ERP files: UNCHANGED; PlatformCatalyst log: NOT REQUIRED`. If no files changed, do not append either log.

**Start:** Perform read-only POS-focused context recovery and continue the actual task from its last verified safe checkpoint. If the prompt is given alone without a code-change task, stop after the evidence-based report. For full shared rules, use `ZERPAI_ERP_POS_DUAL_REPO_MASTER_AGENT_PROMPT.md` if present; this shorter prompt stands independently for core safety.
