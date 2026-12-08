# Cortex integration preview

ATCP is the only proposed write-reservation authority for governed tasks; Cortex is engineering memory only in this adapter. Do not run the independent Cortex lease lifecycle as an alternative authorization or claim its active scopes are ATCP reservations. Legacy Cortex tools remain unchanged; live organization-wide coordination is not established until both clients and the server are configured against one authority.

The exact GitHub identity ZABNIX/ZABNIX-Cortex is accepted for generic PCMP, scope, ATCP and candidate checks. No wildcard repositories are admitted. ERP/POS-specific gates are not changed. This does not establish server membership or approve a task.

## Read-only shared context

Confirm the correct workspace and developer log first. Use a separately approved Cortex HTTPS origin, individual CORTEX_TOKEN and optional CORTEX_CA_FILE. Keep credentials out of command text, logs, and application repos. The adapter validates certificates, disables proxy routing and redirects, resolves the local exact remote to one registered Cortex repository, and makes only repository-list and context-search calls. It sends the current commit and explicitly confirmed sanitized search terms; never uploads raw scope or log snapshots. It returns only observation IDs, declared commits and applicability, always unverified. Review the actual observation and source separately. No local log/context is overwritten and no Cortex task or lease is created.

```powershell
& "$HOME\.agents\skills\zerpai-governance\scripts\project-context.ps1" -Action Discover -RepoRoot 'E:\K4NN4N\ZERPAI-Cortex\Zabnix-Cortex' -CortexQuery 'task coordination' -CortexQueryApproved
```

Without a configured approved endpoint or valid membership the requested retrieval blocks; existing local discovery without a Cortex query remains available. Keep ATCP binding checks independent. Do not use fixture accounts for production.

## Remaining blockers

No live reservation, shared identity federation, native IDE mediation, automated publication/outbox, or production enforcement is implemented here. Keep existing dirty developer work unchanged; prefer a clean isolated task worktree and an explicitly confirmed developer log outside it. For legacy local (non-registry) scopes, the explicitly confirmed configured developer log may use -AllowConfirmedLogAppend -DeveloperConfirmed on scope initialization. Exact original bytes and index must remain unchanged; rewrite, removal, staging, config change or exclusions block. Strict registry mode still requires clean isolated worktree and external log. Hook changes are excluded from agent setup; optional human-operated installer now refuses existing effective/inherited/default hooks and any override. Do not install hooks during this preview. A fresh external Snyk audit is not established. LeanCTX root/gating settings require operator review, never auto-disable them. No changes are made to Cortex itself by this adapter.

## Unified gateway integration

Cortex's explicit ATCP gateway mode replaces its independent lease endpoints with the governance registry at the same HTTPS origin, /v1/action. Existing standalone mode remains a legacy UAT feature only. The server authenticates Cortex identity and exact per-repository membership on each registry call; a private operator-verified actor-to-person map binds the owner identity. Registry membership restrictions are enforced inside its transaction. No user chooses their own person ID. Configure CORTEX_URL and ZMIRS_REGISTRY_URL to the same approved origin (the latter ending /v1/action); CORTEX_TOKEN and ZMIRS_REGISTRY_TOKEN must be the same individual credential. Configure CORTEX_CA_FILE and ZMIRS_REGISTRY_CA_FILE to the approved CA as needed. Never paste credentials into logs or CLI arguments.

Use registry_operator.py with a private request JSON and new private output JSON, --confirm for mutations. Claim output is exactly the existing binding schema, retained outside the repo. Owner proposal, exact-digest owner approval, claim and scope initialization still apply. Then run cortex_session.py --repo <root> --scope <scope.json> --binding <binding.json> --output <new private receipt.json> --confirm-link. It validates the actual local scope twice, links an idempotent Cortex memory session on the same authority and returns no fence or write approval. Memory sessions are not reservation holders. Closing a memory session never closes ATCP. No production deployment or independent approval is implied. See the Cortex repository's operator runbook for server activation and qualification.

## Durable observation outbox

For an explicitly approved sanitized observation, create a private JSON object with exactly kind, title, body and source (path, optional symbol). Use cortex_observation.py queue --repo <root> --receipt <linked.json> --observation <sanitized.json> --outbox <new private queue.json> --confirm-sanitized. The queue contains no credentials or raw source, but is private engineering data. Then use cortex_observation.py flush --repo <root> --scope <scope.json> --binding <binding.json> --outbox <queue.json> --sent <new private delivery.json> --confirm-sanitized. The current reservation and linked session are rechecked, and the stable request ID makes retry after network failure safe. The queue is never deleted. Changed revision/session requires explicit reconciliation. No background upload or automatic publishing, and source verification remains separate.
