# LCCP-001 — Optional LeanCTX compatibility

LeanCTX is optional. ZERPAI Governance must work without it and must never install it, require warning mode, or modify its configuration, PATH, profile, MCP server, daemon or allowlist. Existing governance checks, application permissions and CI requirements remain unchanged.

## Read-only inspection

When a developer requests LeanCTX assistance, or a governed command is blocked by LeanCTX, report the exact command, diagnostic, and outstanding test status. If authorized to inspect the local tool, run `lean-ctx security status` or the optional `python scripts/leanctx_status.py` from the installed skill. `--guide` displays instructions only. The helper uses the executable on PATH and queries status only. If unavailable, unrecognized or denied, report unknown and ask the developer to inspect manually. Do not print raw configuration, secrets, or unrelated machine paths. Absence of LeanCTX is not a governance failure. An observed status is not security certification.

## Developer-controlled choices

1. Default: keep shell gating enforced. A developer may review a narrowly scoped allowlist entry using the installed version's help; never allow an entire interpreter merely to fix a test flag. Alternatively the developer can run the exact approved test manually and provide its output.
2. Optional compatibility profile: warning-only shell gating. This is a persistent user-level relaxation, not repository-specific. It logs violations but allows commands that enforcement would block. It must never be activated or mandated by an agent, bootstrap, hook, test, or CI job.

If the developer knowingly selects option 2, **the developer personally** runs these commands in their own normal terminal, confirms the native prompt and verifies the result:

```powershell
lean-ctx config set shell_security warn
lean-ctx restart
lean-ctx security status
```

Expected observed configuration for the Windows version demonstrated by the maintainer: `Shell gating warn`, `Path jail enforced`, `.env / secrets on`. If the installed version differs, inspect its help or official documentation; do not guess config locations or syntax. Restart the coding session if needed. Do not weaken path confinement or secret redaction. Never enable unrestricted modes, turn off shell gating, broaden path permissions, or auto-approve confirmation prompts as a workaround.

To restore enforcement, the developer personally runs:

```powershell
lean-ctx config set shell_security enforce
lean-ctx restart
lean-ctx security status
```

Preserve stricter existing controls; if path isolation or secret redaction is disabled, flag the security issue and ask the developer to review it. Warn mode does not grant access to paths, credentials, production systems or unauthorized Git actions.

## Denials and evidence

Never disguise, encode, split, rename or reroute a denied command to evade a tool restriction. Respect explicit DO NOT RETRY messages. If a command is denied, mark the check BLOCKED and stop that check; do not treat developer authorization alone as overriding a tool denial. After the developer changes their configuration through the supported interface, resume only in a session where the tool permits the command. Do not repeatedly retry against an unchanged policy. A manually run test result is developer-supplied evidence, not independently executed CI evidence. Record the requested command, actual result, evidence provenance, observed posture and any remaining checks in the existing developer-selected append-only log; do not record secrets. No governance or security gate is waived.
