# Reliability guard — release candidate 0.6.0-rc1

Prerequisites: Python 3.10+, Git 2.38+, full history, isolated clean exact merge commit, centrally reviewed policy. No dependencies beyond standard library. Existing PowerShell scripts remain unchanged. On Windows use `py -3` or a verified Python executable; the example application suite commands target Linux CI and need platform-specific executable resolution if used on Windows. Test the original PowerShell acceptance suite on a Windows host before shipping.

## ZMIRS shadow integration

Follow [MSP-001](policies/MANDATORY_MERGE_SAFETY_POLICY.md), [IVP-001](policies/IVP-001_INDEPENDENT_VERIFICATION_POLICY.md), [BPP-001](policies/BPP-001_BUSINESS_BEHAVIOUR_PRESERVATION_POLICY.md) and [ATCP-001](policies/ATCP-001_TASK_COORDINATION_AND_PREFLIGHT.md). The existing exact automatic-tree candidate guard is unchanged. Optional candidate arguments --zmirs-bundle and --zmirs-registry must be supplied together as external JSON files. These run additional structural checks only. Even an advisory result cannot certify real tests, authentic approvals, current remote base, atomic reservation, semantic preservation or merge eligibility. Review actual failures with the task owner. No rollout or stable release is authorized.

## Structural candidate gate

Run from the installed skill or a separately checked out trusted governance commit. The caller must obtain BASE/HEAD/CANDIDATE from the authoritative GitHub event/API and verify they are current before merging. Do not derive the target from stale local state. Shell variables below are examples, not fixed revisions.

```sh
python3 scripts/reliability_gate.py candidate --repo "$APP" --base "$BASE" --head "$HEAD" --candidate "$CANDIDATE" --policy "$TRUSTED_POLICY"
```

An independently authorized `--approval /outside/checkout/review.json` is required for protected paths, tests, deletes or overlap. It must match the exact candidate. Do not manufacture it. This version supports only a two-parent single-PR candidate; squash/rebase, merge queues with multiple PRs and fast-forward require a separately reviewed adapter. No automatic conflict resolution is included. Git's merge-tree may respect repository attributes and merge drivers; use clean CI Git configuration and no untrusted external drivers. An automatic merge can still have a semantic defect.

## Executed mode

Install pinned dependencies and browsers using the existing trusted CI setup, provision a disposable candidate-specific PostgreSQL/backend/frontend environment and verify actual app/backend SHA, then run:

```sh
python3 scripts/reliability_gate.py candidate --repo "$APP" --base "$BASE" --head "$HEAD" --candidate "$CANDIDATE" --policy "$TRUSTED_POLICY" --approval "$REVIEW" --run-suites --evidence "$RUNNER_TEMP/candidate-evidence.json"
```

Omit `--approval` when no protected review is needed. The example ERP policy is conservative and executes all five configured suites for any change, including real Playwright execution. The minimum browser test count is intentionally only one for initial fixture testing; before enforcement, replace it with a reviewed count and required named business tests. It fails if browser results are absent, skipped, flaky or unexpected. `PLAYWRIGHT_BASE_URL` must target the isolated candidate; the guard checks presence but does not independently authenticate the endpoint. Existing ERP Playwright config uses a Windows-only local webserver command; provision a separate non-local isolated URL or obtain approval for a portable app-side fix. Do not point it at shared staging or production. Browser tests in the provided ERP backup are limited and may skip; failures are expected until fixed. POS commands and browser coverage must be independently audited; do not copy ERP defaults blindly. Integration, contract, performance and migration suites can be added as reviewed argv/cwd/timeout entries and impact rules. A command's success alone is not proof of test integrity.

The evidence JSON must be outside application source and is created exclusively; it is not cryptographically signed. Local files are not a security boundary. Trusted CI must protect the policy, approval and evidence from candidate code and check actual execution. Evidence generation on failure is limited to structured stderr and CI logs; no pass record is written. Existing local quality-gate evidence remains independent.

## Release identity check

From a trusted deployment job (not PR runner), obtain verified staging certification, requested production manifest, exact downloaded frontend archive, actual image digest from trusted registry lookup, complete migration SQL archive and current production ledger export. The ledger is a JSON object mapping each applied migration ID to `sha256:<hex>`. Archive filenames must be `<id>.sql`; include all historical migrations in sorted ID order. Empty history means empty directory and `{}` ledger. Never reconstruct historical checksums by editing previously applied SQL.

```sh
python3 scripts/reliability_gate.py release --staging "$CERTIFIED" --requested "$REQUESTED" --frontend "$BUNDLE" --backend-digest "$REGISTRY_DIGEST" --applied-ledger "$LEDGER" --migration-dir "$ARCHIVE"
```

Production manifest must be identical in release identity fields to staging manifest, with environment `production`. A trusted upstream job must authenticate the certification, review and release provenance; this command compares supplied inputs, does not validate their authority or contact AWS/DB. Re-check ledger under the migration runner lock. `IDENTITY_MATCH_ONLY` returns pending migrations but does not apply them. For environment-specific Flutter builds, do not fake an identical checksum: defer rollout pending a separately reviewed variant promotion scheme.

## Rollout

1. Integrate only in governance repository, run new Python tests and existing PowerShell tests. Keep 0.5.0 stable until maintainer acceptance.
2. Run shadow checks against sample ERP/POS PRs in disposable checkouts, including failure cases. Keep evidence outside apps. No hooks or app changes required.
3. Establish trusted CI provenance, a review broker, isolated candidate deployments, and complete app-specific tests; audit POS separately. Obtain explicit permission for minimal application workflow integration or configure organization-level trusted workflows.
4. Require the combined candidate check and the existing quality gate through branch rules. Serialize merges and recheck the target immediately before merge. For a final merge generated differently, revalidate the resulting exact source/tree and release identity.
5. Deploy only after staging certification and release approval. Verify actual production identities and business smoke tests; exercise rollback in a disposable environment.

Rollback of this additive skill change: revert its integration commit in the governance repository (after review), reinstall the last approved version and refresh previously opted-in hooks only if needed. No application reset or file copying is required.

## Trusted evidence verification adapter (not activated)

The existing candidate command additionally accepts --trusted-config, --trusted-attestation and --trusted-binding together with --zmirs-bundle and --zmirs-registry. A trusted CI principal must query the independently configured live registry with the external binding, and the approved scope is checked before and after evidence verification. The privileged process must use an independently controlled installed skill, policy, registry, task evidence, trust configuration, ZMIRS_ATTESTATION_KEY_HEX and ZMIRS_TRUSTED_GITHUB_TOKEN. Never expose these credentials or run candidate suites in that process. No signature writer or privileged workflow is installed by this change; configure an approved trusted CI attestation writer separately. The adapter verifies a signed candidate-bound payload, current GitHub PR/base/head/test-merge SHA, current canonical target, approved workflow/run, pinned named test definitions, signed suite counts and independently configured human reviewer identities. A match does not authorize merge or release. Existing shadow mode remains unchanged. See tests/test_trusted_candidate.py for the exact reference envelope. Local user-supplied trust config or key cannot serve as central authority. Actual service configuration, reviewer competence and deployment of trusted controls still require independent review. Do not activate until independent security review and effective required checks are established.

Trusted mode additionally requires the configured and signed workflowDigest to match the workflow file at the exact candidate SHA. The run must be associated with this PR and report the candidate SHA, not only the head. GitHub may report only the head SHA for some workflows; these are deliberately blocked until independently verified exact-candidate provenance is supported. Each eligible authenticated APPROVED review must contain a standalone exact line `ZMIRS-APPROVAL base=<base SHA> head=<head SHA> candidate=<candidate SHA> tree=<tree SHA>`. A stale marker does not approve a new candidate. This conservative adapter is not yet a deployed trusted CI writer.

## Disposable migration rehearsal

migration_rehearsal.py reuses release_check, verifies exact migration bytes, locks the dedicated fixture ledger, and commits schema and ledger together. The fixture rejects drift, concurrent duplicate application and transaction-control escape. See ALPHA_GUIDE.md. Only explicitly authorized loopback fixture database/user zmirs_fixture is accepted. Do not use on real staging/production or treat the supplied local manifest as authenticated certification.
