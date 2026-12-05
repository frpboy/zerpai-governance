# ZMIRS v6 — consolidated implementation candidate

Task ZMIRS-V6-CONSOLIDATED; objective: integrate the supplied v6 programme and companion requirements in one change set, not phased PRs. Baseline e68da4eb21e2ac4a619474f9ef02e01b2095146c on governance/reliability-v060-rc1; main observed ac993b721fa6670fdb2b89c193e264c38480c636. Stable 0.5.0 remains unchanged. This is a draft, not an accepted release.

The attached v6 ZIP is the normative source specification; its companion phase references supersede earlier standalone versions. Duplicate uploads do not represent additional policies. This repository change includes consolidated companion text rather than verbatim copies of all source documents. The 20 AIDP and 17 MSP numbered rules are retained verbatim. Where a requirement needs detail beyond these consolidated texts, retrieve the original supplied specification and block the affected operation if unavailable. No secret or developer-local evidence is published here.

## One ledger, all programme requirements

| Area (v6 sequence identifier, not a separate delivery) | Result | Remaining evidence |
|---|---|---|
| 0 Preserve all work | PARTIAL | Isolated remote task ref preserves existing refs; individual developers' local work not accessible. Need approved inventory and restore checks. |
| 1 Actual repository audit | PARTIAL | RC tree, active skill, scope/context/quality/reliability scripts and historical registry path examined. ERP/POS access and effective branch rules not verified. |
| 2 Historical merge recovery | BLOCKED | Owner intent, actual ERP/POS history, reproduction and recovery ledger unavailable; no application writes authorized. |
| 3 Task branches/worktrees | PARTIAL | ATCP/AIDP instructions; isolated RC task ref. Team adoption, authenticated task registry and worktree fixtures not verified. |
| 4 Central coordination | PARTIAL | Shadow declared hierarchical resource collision signals, task/context revision checks. No selected authenticated service, atomic concurrency, lease or expansion implementation; all overlap signals currently block shadow check including medium until coordination mechanism exists. |
| 5 Minimal-change governance | PARTIAL | Existing candidate guard optionally checks candidate text paths, operations, base-anchored hunks, whitespace-only hunks and budgets. Existing PowerShell dirty/ignored baseline validator remains unchanged; semantic/AST, case, rename, symbols and actual host controls unverified. |
| 6 Protected PR/CI | PARTIAL | Draft PR and nonprivileged fixture workflow proposed; existing exact two-parent guard preserved. Effective required checks, trusted attestation, remote freshness and admin protections NOT verified. |
| 7 Independent verification | PARTIAL | Separate review-session structural checks and owner-directed policy. Actual independent sessions and authenticated human functional/technical approvals absent. |
| 8 Four linked registries | PARTIAL | BPP policy and named test/registry record structural validation. Historical REG file unchanged, no active registry reconciliation or actual named ERP/POS tests. INV-001–010 proposed only. |
| 9 Compatibility/release | PARTIAL | Existing release identity guard retained; compatibility and migration policy requirements documented. No migration executor, release workflow, actual DB/env evidence, certified artifacts or rollback test. |
| 10 Architectural hotspots | BLOCKED | Actual conflict measurements and owner-approved application improvements unavailable. No mass refactor or application writes. |

## Requirements and enforcement

The AIDP rule mapping remains: 01–05/08 ATCP and PCMP; 06/09/10 SMCP and MSP; 07/11/12/17 BPP and MSP; 13–15/18 IVP and ERP-REL; 16 MSP and branch protection; 19 release; 20 TECP/PCMP. All rules are PARTIAL or BLOCKED, none VERIFIED company-wide. The only new mechanical checks are optional local structural diagnostics. Never treat self-declared JSON, policy instructions, suite discovery, model consensus or exit code as authentic test/approval evidence. No candidate certification from shadow mode. No central service or host write mediator provisioned, no app changes, no branch settings, no secrets, no deployment or stable version changes.

## Evidence and test limits

New Python shadow module fixture tests: 10 passed in local Python 3.13.5, with mocked Git output. Verify exact remote blob identities and rerun on actual RC checkout before acceptance. Existing Python suite and PowerShell tests not run in local environment (network clone unavailable; PowerShell unavailable). The workflow is only candidate-controlled unprivileged fixture execution, not the required trusted CI attestation. Required named test/role records are only structurally checked; their provenance, actual execution, registry completeness, reservation freshness, semantic impact and human approvals require independent trusted authorities. Existing ERP-REL release and scope behavior unchanged. The source specifications require additional implementation; this ledger must stay open.

## Merge/release conditions

One independently reviewed PR at a time against fresh canonical base; no direct main update, blanket conflict resolution, weakening tests or loss of existing work. Original task owner repairs failures with reviewed scope expansion; re-run exact candidate and relevant preservation, compatibility and security tests. Obtain actual human and competent technical approvals. Protect trusted test/registry definitions from candidate control. Verify merged tree and staging-certified artifact/migration lineage before separately authorized production action. Implement and validate all outstanding prerequisites before stable release or company-wide adoption.

## Follow-up after PR #1 merge

Baseline 0c069090160ee9b8e2b1a26f027300fc37283b4a. PR #1 had 40 Python tests pass on Windows and Linux (Actions run 47499090370) but was merged with unresolved automated review findings. This follow-up addresses metadata vs source-text parsing, resource omissions/case collisions, explicit criteria outcomes, whitespace ambiguity review signals, insertion/empty-file cases, exact mock Git arguments and installed-skill ledger link. A PostgreSQL reference registry implements atomic admission, scope proposal/reviewer approval, leases, fencing, stale checks, expansion, rejection, closure and append-only events. Added live opt-in binding to existing scope/context helpers and shared text diff checker; strict local mode deliberately blocks unsupported dirty baseline, divergent staged/worktree or ignored file attribution. Added disposable PostgreSQL and existing PowerShell fixture jobs. These changes do not activate a live registry, enforce IDE mediation, authenticate real human competence/CI evidence, complete semantic impact adapters, actual ERP/POS inventory/recovery/registry coverage, production migration/release orchestration or branch protection. All programme areas remain PARTIAL or BLOCKED; no stable version promotion. Actual follow-up CI results must be read from job logs before review. The full attached source specifications remain normative; abridged files are not proof of complete adoption.
