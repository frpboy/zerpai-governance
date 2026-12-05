---
name: zerpai-governance
description: >-
  Opt-in ZERPAI governance and development-quality enforcement for authorized ERP,
  POS, and shared-contract work. Runs its checks, evidence store, and optional Git
  hooks from this installed skill; never requires governance files in an application.
metadata:
  author: ZABNIX
  version: "0.6.0-alpha.3"
  governance-baseline: "1.0.3"
---

# ZERPAI Governance 0.6.0-alpha.3

This is an opt-in, standalone governance package. It applies only after the developer invokes it or installs its hooks for an authorized ZERPAI repository. It does not alter ordinary ERP/POS development, CI, deployment, or Git behavior when absent.

## Start

For every new governed session, complete PCMP-001 initialization before any application write: discover the actual workspace and Git root, remote, branch, HEAD and worktree; ask the developer to select the developer log (or confirm the previously configured log); and read the configured shared project context, applicable instructions, relevant log history, architecture, schema references and task-related source. Compare its recorded revision to HEAD and inspect relevant intervening history. Clarify material uncertainty. Missing context or log authorization blocks application modifications; analysis-only requests remain read-only.

1. **Before any application modification, load and follow [SMCP-001](policies/STRICT_MINIMAL_CHANGE_POLICY.md).** Discover the Git root, remote, branch, HEAD, worktree state, and requested ERP/POS roots. Preserve existing work and clarify material ambiguity.
2. For a governed change, initialize the narrowest task scope before the first write with `scripts/initialize-change-scope.ps1`. Scope data is user-local and never enters an application repository. Validate it before completion, commit, push, merge, or deployment with `scripts/validate-change-scope.ps1`.
3. Read applicable policy from `references/` as historical guidance; application-local policy remains authoritative when it exists, but its absence is not an error for this skill.
4. Run `scripts/preflight.ps1` then `scripts/quality-gate.ps1` from this installed directory. Use `-ErpRoot`, `-PosRoot`, or `ZERPAI_ERP_DIR` / `ZERPAI_POS_DIR`.
5. Hooks are not an agent setup action. Never install, replace, refresh, remove, or configure developer Git hooks yourself. The developer can inspect hook status and separately choose the documented human-operated optional lifecycle; continue normal explicit validation without altering Git configuration.

## ZMIRS / AIDP-001 (maintainer-only alpha)

This source build is for the maintainer's isolated pilot. The prior reviewed stable release remains 0.5.0; do not distribute the main-branch alpha to other developers before approval. Existing baseline SMCP/PCMP and applicable reliability and merge safety restrictions remain mandatory. No alpha feature enables deployment, central authority, hooks, or real application writes automatically. For disposable acceptance use [ALPHA_GUIDE.md](ALPHA_GUIDE.md). For opted-in real governed registry checks configure the approved private service and `ZERPAI_ZMIRS_REQUIRE_REGISTRY=1`; missing required central admission remains BLOCKED, never simulated with fixture identities.

For governed implementation sessions, read [AIDP-001](policies/AI_FIRST_DEVELOPMENT_POLICY.md) in full. Before any write, apply [ATCP-001](policies/ATCP-001_TASK_COORDINATION_AND_PREFLIGHT.md), [PCMP-001 shared context extension](policies/PCMP-001_SHARED_CONTEXT_AND_POLICY_LOADING.md), [BPP-001](policies/BPP-001_BUSINESS_BEHAVIOUR_PRESERVATION_POLICY.md) and [TECP-001](policies/TASK_EXECUTION_COMPLETION_POLICY.md), in addition to all existing restrictions. Read-only discovery remains permitted. Use isolated task branches/worktrees, approved task scope and current reservation. Missing central admission, trusted context, necessary owner clarification or applicable required evidence blocks affected governed operations; never treat local metadata as authenticated authority.

For all integration, synchronization and conflict resolution load [MSP-001](policies/MANDATORY_MERGE_SAFETY_POLICY.md), [IVP-001](policies/IVP-001_INDEPENDENT_VERIFICATION_POLICY.md), BPP and applicable ERP-REL before proceeding. Preserve both sides' business behavior and actual developer work. Independent review and authenticated human approval plus executed candidate tests are mandatory; do not use AI consensus or blanket conflict selection.

These are alpha instructions pending final independent maintainer acceptance. Existing guard semantics and stable version remain unchanged. The optional ZMIRS shadow checks are structural only. See [ATCP reference service and scope binding](REGISTRY_GUIDE.md). Registry-bound local scope checks require a live private service and fail closed when unavailable. They do not replace independent candidate verification or a trusted host mediator. See [one implementation ledger](https://github.com/frpboy/zerpai-governance/blob/main/docs/zmirs/IMPLEMENTATION_LEDGER.md) for evidence and unresolved requirements.

## Cortex integration (maintainer alpha)

The exact Cortex repository is supported for generic identity, PCMP, scope and ATCP validation. ERP/POS application gates retain their separate identities. Cortex observations are untrusted engineering memory, not a second reservation authority. See [CORTEX_INTEGRATION.md](CORTEX_INTEGRATION.md) for optional read-only context retrieval. Keep the existing developer-selected log, local evidence, independent ATCP reservations and candidate reviews. The unified Cortex gateway supports individual identity and repository membership for ATCP, when explicitly configured. Use the private registry operator and linked memory session workflow in the integration guide. Native IDE host mediation and deployment remain separate prerequisites.

## Gate semantics

`quality-gate.ps1` supports `Baseline`, `PrePush`, `MergeCandidate`, and `Full`, plus `Auto`, `GovernanceOnly`, `ErpOnly`, `PosOnly`, and `CrossApp` scopes. ERP-only and POS-only gates do not require a companion. CrossApp and Full require both roots. Missing tools, roots, manifests, or release evidence are recorded as `BLOCKED`; a discovery listing is never an executed test. Evidence is stored in user-local governance data, keyed by repository identity and commit/worktree state.

The gate records real command exit codes and exact SHAs. It never creates `DEPLOY_VERIFIED`; Full only reports a candidate requiring an independently authorized release workflow and valid release evidence. No deployment, database mutation, merge, or push is authorized by this skill.

## ERP-REL-001: candidate and release reliability (release candidate)

For governed merge or release work, load [ERP-REL-001](policies/ENGINEERING_RELIABILITY_POLICY.md) and follow [RELIABILITY_GUIDE.md](RELIABILITY_GUIDE.md). Use the standalone candidate/release guard in addition to, not instead of, existing checks. Structural verification is not executed regression evidence; locally generated evidence does not authorize deployment. Missing trusted inputs or coverage block certification. Keep the new guard in shadow mode until independently accepted and centrally enforced.

## LCCP-001: optional LeanCTX compatibility

When LeanCTX blocks a command or the developer requests setup assistance, follow [LCCP-001](policies/LEANCTX_COMPATIBILITY_POLICY.md). Report the denial and outstanding checks. Offer developer-controlled options; never modify security settings, bypass a denial, or weaken governance. LeanCTX is not required.

## SMCP-001 enforcement

Scope enforcement is deliberately opt-in: pass both `-EnforceChangeScope` and `-ChangeScopePath` to `quality-gate.ps1`, or run the validator directly. It never changes ordinary developer workflows. Missing or invalid metadata fails closed for an actively governed task; review the full attributable diff even when validation passes.

## SMCP-002: Git history first and minimum corrective change

For a broken feature or workflow, inspect its current implementation and relevant `git log`, `git diff`, `git blame`, and `git show` history. Identify when and why behavior changed, compare any previously working implementation, and adapt only the necessary fragments. For a new feature, search current code and relevant history for existing implementations and reusable components, compare approaches, and choose the smallest complete, secure, maintainable and backward-compatible extension.

Preserve unrelated names, imports, formatting, comments, structure, contracts, queries, calculations, architecture, dependencies and developer work. Never recover by hard reset, blanket restoration, force checkout, destructive clean or wholesale revert. Before substantial changes, assess a smaller correct solution; explain and obtain approval for material scope expansion. Review every changed hunk, run applicable tests, and report the revision examined, confirmed root cause, changed files, line counts and actual results.

## Mandatory engineering discipline

Establish evidence before assumptions: verify repository, branch, SHA, application version, endpoints, configuration and deployed and database environments as relevant. Trace the complete affected data flow, inspect source, history, logs, network and schema as applicable, distinguish facts from hypotheses, and fix the originating cause. Do not hide defects with retries, delays, suppressed errors or fabricated success. If material uncertainty remains, ask before implementing speculation.

Preserve API and database contracts, business calculations, authentication, tenant and entity isolation, stock and accounting integrity, documents, printing and shared ERP/POS consumers. Avoid unnecessary requests, queries, rebuilds, listeners, timers, polling, calculations, processes and dependencies; examine existing lifecycle, caching and pagination. Preserve backward compatibility and do not modify unrelated functionality or databases without authorization.

Investigate failed tests rather than weakening assertions or suppressing failures. When a fix fails, reassess evidence and root cause rather than accumulating speculative patches; remove only your own unsuccessful changes when safe. Verify actual affected behavior beyond compilation or unit tests where applicable, report limitations honestly, and never claim an unverified resolution.

## PCMP-001: persistent context and activity log

Use `scripts/project-context.ps1 -Action Discover -RepoRoot <root>` to find the shared context and configured log; ask the developer to confirm the log every session. Use `Configure` only with explicit selection and `-DeveloperConfirmed`, and `AppendLog` only after confirmation. `AppendContext` records verified updates and the current revision. The helper reports stale or missing context; investigate intervening history before updating it.

Use one shared, workspace-specific context in user-local governance data for participating agents; use private shared storage only when explicitly approved. Do not put governance metadata in ERP/POS repositories or publish confidential context. Keep ERP, POS and separate workspaces distinct. Build initial context from verified documentation, source and history; record purpose, stack, structure, contracts, business and security rules, reusable components, decisions, environments, tests, known defects, current status, authorization boundaries, references and revision. Mark uncertainty and prefer current verified source over stale context.

Preserve the first context and append dated, meaningful updates that explicitly supersede obsolete information. Record meaningful activities throughout the session in the developer-selected log: request, session and agent identity, starting Git state, context and evidence read, findings, approvals, scope, file changes and reasons, commands and actual outcomes, tests, commits and separately authorized deployments, outstanding issues and final state. Exclude secrets and sensitive records. Use actual Asia/Kolkata time formatted `yyyy-MM-dd HH:mm:ss IST (+05:30)`.

Developer logs are read and append only. Preserve original bytes, encoding and line endings; verify the original byte prefix after appending, detect concurrent changes and stop rather than overwrite. Correct old entries with a new entry. Before ending, verify logging and context updates, record final Git state, verification, unresolved work and next action. Context or logging never grants application-change authorization.

## Hooks and rollback

For explicitly installed hooks, set `ZERPAI_CHANGE_SCOPE_ENFORCE=1` and `ZERPAI_CHANGE_SCOPE_PATH` to the task record to enforce scope at pre-commit and pre-push. Missing scope metadata blocks those opted-in hooks.

Use `scripts/hook-status.ps1 -RepoRoot <root>` to inspect installation. `scripts/uninstall-hooks.ps1 -RepoRoot <root>` removes only this skill's currently active hook path and restores the saved local setting when safe. Hooks are stored in user-local data, never under an application worktree.

## Historical references

`references/erp` and `references/pos` are preserved historical copies of the 1.0.3 policy and old application-side scripts. They are documentation/reference inputs, not active executables and must not be copied into applications automatically.
