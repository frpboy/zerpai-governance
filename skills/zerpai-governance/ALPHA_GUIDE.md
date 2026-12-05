# ZMIRS v6 — maintainer alpha 3

Owner-authorized source integration for initial single-maintainer testing. Not production certification, independent approval or permission to bypass existing controls. All application and live infrastructure operations retain existing authorization requirements. No paid resources, live secrets, production database connections, deployment or hooks are created by installation.

## Install/update locally

For the maintainer's separate test installation, update the named skill from the main branch using the existing documented command:

```powershell
npx skills update zerpai-governance
npx skills list -g
```

If not installed, use the existing README install command. Inspect installed SKILL.md and confirm metadata version 0.6.0-alpha.3; do not globally distribute to others yet. Keep the previous reviewed skill available for rollback. Do not reinstall existing hooks unless explicitly authorized. A separate Git clone/worktree is preferable for fixture testing; no application repo needs to be changed.

Run from a governance checkout:
```powershell
pwsh -NoProfile -File skills/zerpai-governance/scripts/alpha-check.ps1
```

For PostgreSQL fixtures only, use an already approved disposable loopback PostgreSQL 16 instance on 127.0.0.1:5432 with database and user both zmirs_fixture. Install scripts/registry-requirements.txt in an isolated Python environment. Set ZMIRS_DISPOSABLE_FIXTURE=1 and ZMIRS_REGISTRY_DSN to that disposable instance only; no PG* connection overrides. Then pass -IncludeDisposablePostgres. The tests create, truncate or drop their own fixture tables. Never point these commands at an application database. The migration rehearsal exercises the existing release identity guard and a locked atomic migration ledger, duplicate/retry behavior, concurrent requests, checksum drift and rollback. It is intentionally not a production migration executor or staging certification. SQL must be a trusted approved fixture; the database is disposable, not a SQL sandbox. Nontransactional commands are unsupported.

## Original source fidelity

The attached `ZERPAI_ZMIRS_v6_Implementation_Handoff.zip` is the normative source. The repository policy texts are condensed integrations, not full copies; verify the original pack with:

```powershell
python -B skills/zerpai-governance/scripts/handoff_source.py --zip 'C:\path\ZERPAI_ZMIRS_v6_Implementation_Handoff.zip'
```

Add --document with a named member to read its exact bytes without applying the old patch. All nine members are pinned by their actual SHA-256 digests. Full source reconciliation remains required; never assume a short policy summary satisfies every original clause.

## Local task preparation

Use the new task workspace helper's inventory action to create private evidence outside the application repository before changes. It records existing refs, staged/unstaged state, untracked changes, ignored path inventory and explicitly selected protected-file fingerprints. It does not back up or restore files; keep separately authorized backups. Example:

```powershell
python -B skills/zerpai-governance/scripts/task_workspace.py inventory --repo C:\work\zerpai-new --evidence C:\private\inventory.json
```

With a fresh fetched canonical main SHA verified from the authorized remote, an existing parent directory, an explicitly authorized unique task ID and no need to switch the original checkout:

```powershell
python -B skills/zerpai-governance/scripts/task_workspace.py prepare --repo C:\work\zerpai-new --destination C:\work\zerpai-task-001 --branch task/001 --base FULL_SHA --evidence C:\private\task-001.json --confirm-create
```

This prepares an isolated task checkout only. Existing refs and the source worktree fingerprint must remain unchanged. It never resets or cleans either checkout; if a later check fails, preserve both and investigate. Use `--protected-path` for authorized relevant ignored paths; private evidence contains path metadata and fingerprints, not raw patches. Keep evidence outside shared or public storage.

Continue normal developer log selection/confirmation and read-only context/preflight. A real governed task needs a current approved reservation, scope, independently verified review and applicable tests. See REGISTRY_GUIDE.md. A solo maintainer may use simulated separate actors only in disposable fixture tests, never as real independent production approvals.

## Acceptance boundary

All passing alpha tests are fixture evidence. Do not enable a live registry, signer or required checks without independently reviewed identities, private service, least privilege and verified exact-candidate workflow. No host-mediated prevention, full historical recovery, domain-owner verified FEAT/REG/INV/COMP catalogue, full semantic analysis, live compatibility or deployment certification is claimed. See the consolidated implementation ledger.

For unified Cortex–ATCP testing, follow [CORTEX_INTEGRATION.md](CORTEX_INTEGRATION.md). Run the dedicated cross-repository disposable UAT from a separate Cortex checkout. No live service or production authorization is enabled by installing this skill.
