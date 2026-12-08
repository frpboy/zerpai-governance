# AIDP-001 — ZERPAI AI-First Development Policy

Status: proposed consolidated RC policy; not a stable release or certification. Scope: governed ERP, POS, shared contracts and governance. Implement through the existing standalone skill and ZMIRS; no new authorization.

## Mandatory requirements

1. Every implementation must have a registered task and explicit objective.
2. Every independent task must have an isolated working branch.
3. All AI agents must perform read-only analysis before modifying code.
4. All agents must verify their starting repository state and canonical baseline.
5. Active development scopes must be checked for overlapping modifications.
6. Agents must modify only the minimum necessary files and lines.
7. Existing functionality, business logic, security controls and regression fixes must be preserved.
8. Scope expansion requires renewed collision and authorization checks.
9. Unnecessary refactoring, formatting, file rewriting and dependency changes are prohibited.
10. Agents must not discard or overwrite another developer's work.
11. Uncertain business requirements or conflicting implementation intentions must be clarified before proceeding.
12. Every reproducible critical bug fix must include permanent regression protection.
13. AI-generated implementations must receive reproducible automated verification and explicit owner acceptance; AI review is advisory.
14. All pull requests must be validated against the latest applicable integrated state.
15. Agents must not weaken tests or governance rules to obtain passing results.
16. Direct unauthorized pushes, force pushes and destructive resets are prohibited.
17. No functionality may be declared preserved without appropriate evidence.
18. Integration failures must be returned to the responsible task owner.
19. Production deployment requires approved, traceable and verified release artifacts.
20. All unresolved risks, assumptions, failed checks and unverified behavior must be explicitly disclosed.

## Fundamental principle

Development speed must never be achieved by silently sacrificing existing functionality, business correctness, security, operational continuity or another developer's implementation.

Load these rules for every governed implementation. Read the detailed applicable policies, original task, actual source, history and current evidence. Do not treat a generated summary as authoritative. Read-only investigation does not require a modification reservation. Use independent worktrees when concurrent sessions share a machine. Never permit candidate code to define its own acceptance authority. Existing SMCP, PCMP, ERP-REL, LCCP and TECP restrictions remain in force.

Traceability: rules 1–5 and 8 use ATCP and PCMP; 6, 9 and 10 use SMCP, ATCP and MSP; 7, 11, 12, 17 use BPP and MSP; 13–15 and 18 use IVP and ERP-REL; 16 uses MSP and effective branch protection; 19 uses ERP-REL and BPP; 20 uses TECP and PCMP. Track each separately in the ZMIRS ledger. Distinguish instructions, local detection, trusted host mediation and central enforcement. No AI consensus replaces tests or authenticated human approvals. No missing mandatory prerequisite may be waived merely to pass. See docs/zmirs/IMPLEMENTATION_LEDGER.md for actual limitations.
