# ZERPAI Governance Agent Skill — pilot candidate

Owner: ZABNIX. Skill version 0.3.0; governance baseline 1.0.3. The skill is a portable entry point into the existing governance policy, not a replacement gate. Do not distribute beyond the pilot until approved.

## Package contents (v0.3.0)

- `skills/zerpai-governance/SKILL.md` — the agent entry point, including missing-file import provisions (Options A–E), explicit `DEC-091` Rule 10 staging-only exception, and developer-branch compatibility note.
- `skills/zerpai-governance/references/erp/` — bundled reference copies of the ERP governance 1.0.3 files: the gate, branch policy, onboarding, mandatory reads, changelog, `GOVERNANCE_VERSION`, quality gate, setup script, regression registry, staged-scope validator and Husky hooks (see its `INDEX.md` for workspace target paths).
- `skills/zerpai-governance/references/pos/` — bundled reference copies of the POS governance 1.0.3 files: POS agent prompt, branch policy, Git workflow, daily merge plan, changelog, `GOVERNANCE_VERSION`, secret-free staging deploy/rollback runbook (`DEPLOY_STAGING.md`), quality gate, setup script and Husky hooks (see its `INDEX.md`).
- `skills/zerpai-governance/scripts/preflight.ps1` — read-only preflight check for ERP/POS repo roots, Git state, evidence, tools, and AWS identity (`PASS` / `FAIL` / `BLOCKED`).
- `skills/zerpai-governance/scripts/bootstrap-dev.ps1` — one-command developer setup: creates a clean `zerpai-new-gate` ERP worktree if the developer's ERP branch lacks gate scripts or is dirty, sets `ZERPAI_ERP_DIR`, writes `zerpai.local.json`, and runs `preflight.ps1`.
- `skills/zerpai-governance/scripts/import-governance.ps1` — one-step helper to fetch missing governance files from `origin/governance/main` into `.governance-ref/` and print the source SHA.
- `skills/zerpai-governance/templates/zerpai.local.json.example` — local-only (gitignored) repo-path template.

Workspace copies always win over bundled references. Deployment scripts, CI workflows and application code are deliberately not bundled: the skill is never a deployment path.

## Published pilot location (26 Nov 2026)

Published privately under the frpboy account for the pilot, so the team can install and update it with the Skills CLI:

- Repository: https://github.com/frpboy/zerpai-governance (private)
- Skill path: `skills/zerpai-governance/SKILL.md`

Install (requires your existing GitHub access to the private repository):

```sh
npx skills add https://github.com/frpboy/zerpai-governance --skill zerpai-governance -g
```

Update later versions:

```sh
npx skills update zerpai-governance
npx skills list -g
```

The Skills CLI installs one canonical copy under `~/.agents/skills/zerpai-governance` and symlinks it into each coding agent's skills folder, so a single update refreshes every agent. The intended long-term home remains `ZABNIX/zerpai-new` branch `governance/main` (see "Proposed private publication" below); this frpboy repository is the pilot mirror used until that publication clears the governance gate.

## Local installation (pilot)

Extract this package and inspect the skill. From the extracted directory:

```sh
npx skills add ./skills/zerpai-governance --skill zerpai-governance -g
```

Select the coding agents you use. Restart/reload the agent if needed. Global installation makes the skill available across projects; its description limits application to ZERPAI. Project installation is also possible by omitting `-g`. The installer is a third-party npm CLI; review it and use your team's approved version.

## Proposed private publication

Publish `skills/zerpai-governance/SKILL.md` to the existing private `ZABNIX/zerpai-new` `governance/main` branch using the existing governance workflow, after reviewing the exact diff and passing the applicable gate. Do not copy ERP source into a public skill repository. No new branch or application merge is needed. Preserve the current governance version; the skill has its own version metadata. If the gate does not classify the new skill path correctly, review the scope rather than overriding it. Inspect deployment triggers before pushing. After publication, the proposed installation command is:

```sh
npx skills add https://github.com/ZABNIX/zerpai-new/tree/governance/main/skills/zerpai-governance --skill zerpai-governance -g
```

Requires existing GitHub access to the private repository. Validate discovery using `--list` first. Installation from the remote is not available until the file has been published. Do not merge governance into application branches automatically. This skill does not install Git hooks; use the repository's existing reviewed setup script once per clone when authorized.

## Acceptance checks (perform on each agent used by the team)

- Install and confirm that `zerpai-governance` is listed in the agent's skill discovery UI or command.
- Start a new ERP coding session and request a harmless read-only analysis without naming the skill. Verify it activates and discovers the approved local policy before edits.
- Repeat for POS with a compatible local ERP companion. Repeat without a companion and verify it reports the actual missing prerequisite.
- Try an unrelated project; verify ZERPAI-specific rules are not applied.
- In an isolated fixture, verify failing applicable checks are reported as blocked; no unauthorized Git writes or deployments.
- Test explicit invocation if automatic discovery fails. Host-specific always-on project instructions may still be required. A skill is not a guarantee of automatic activation.
- Verify the existing hooks are active and run the applicable repository gate independently.

Update the skill only when its entry-point behavior needs changing. The actual development rules remain in the approved repository governance revision. Review updates before installation; do not auto-upgrade during a task.
