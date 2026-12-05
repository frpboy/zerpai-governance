# Governance changelog

## 0.6.0-alpha.3 (maintainer testing)

- Unified Cortex HTTPS gateway, individual identity, per-repository membership and ATCP reservation validation.
- Linked memory sessions and explicit sanitized observation outbox with stable retry IDs.
- Confirmed local append-only developer log preservation, limited to the configured path; strict registry mode still requires an isolated clean worktree and external log.
- Exact Cortex repository identity and candidate credential isolation. Production approval and native host mediation remain pending.

## 0.5.0

- Added SMCP-002 history-first investigation and minimum corrective change requirements.
- Added mandatory evidence, root-cause, contract, performance and test-integrity discipline.
- Added PCMP-001 session initialization, shared context and append-only activity logging requirements.

- Added mandatory SMCP-001 minimal-change policy for governed AI work.
- Added user-local task-scope initialization and fail-closed scope validation.
- Added opt-in quality-gate scope enforcement; ordinary developer workflows remain unchanged.

## 0.4.0

- Moved active governance execution into this skill; references remain historical only.
- Added standalone scope-aware gate, user-local evidence, branch/commit/staged validators, and reversible external hooks.
- Removed application-file imports, gate-worktree creation, hard-coded paths, and application-side evidence writes.
- Full validation reports `RELEASE_CANDIDATE`, never `DEPLOY_VERIFIED`.
