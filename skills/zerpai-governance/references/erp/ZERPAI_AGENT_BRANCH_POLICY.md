# ZERPAI Agent Branch Governance — DEC-091

> **Shared Quality Gate & Onboarding:** All developers and AI agents must follow the 13-step operational sequence in [PRE_MERGE_TEST_AND_DEPLOY_GATE.md](PRE_MERGE_TEST_AND_DEPLOY_GATE.md) and [GOVERNANCE_ONBOARDING.md](GOVERNANCE_ONBOARDING.md) (and the `zerpai-governance` agent skill when installed), run `.\scripts\setup-governance.ps1` once after cloning or updating governance, and pass `.\scripts\quality-gate.ps1` before pushes and deployments.

Approved: 2026-11-04. Scope: ChatGPT, Gemini, Antigravity, Copilot, Codex and local AI agents working on the three authorized ZABNIX branches. This policy does not change the independent workflows of other developers.

| Repository | Only authorized writable branch |
| --- | --- |
| ZABNIX/zerpai-new (ERP) | PlatformCatalyst/main |
| ZABNIX/zerpaiposnew (POS frontend) | frpboy/main |
| ZABNIX/zerpai-pos-backend (POS backend) | frpboy/main |

## Mandatory rules

1. No new branches of any kind, including feature/*, fix/*, or temporary branches. No pull requests, PR merging, auto-merge, or automatic cross-developer merges. Historical branches and PRs are read-only references.
2. Never push to main, master, asaru/*, arun/*, sinan/*, muzammil/*, any other developer branch, or the asaruek remote. Git author/committer names do not establish the actor or authorize a destination.
3. Before each Git write, verify repository root, current local branch, exact HEAD, remote URLs, staged/unstaged/untracked/ignored changes, and submodule status. Only the canonical ZABNIX GitHub URL may be a push target, regardless of remote alias.
4. Only normal fast-forward pushes to the exact authorized branch, after appropriate tests and a reviewed diff. No force pushes, hard resets, destructive cleans, silent stashes, rewrites of public history or blanket git add. Stop on divergence or concurrent movement.
5. Preserve all existing developer changes, especially ERP current schema.md, ERP packages/zerpai_r33_printing/pubspec.lock, AGENTS.md, GEMINI.md, DECISIONS.md, POS log-frpboy.md, .github/instructions/, .agents/rules/, and backend tsconfig.tsbuildinfo. Never accidentally stage secrets, .env files or unrelated build artifacts.
6. Fix only confirmed defects; validate with relevant build, unit tests, type checking, integration evidence and diff review. Do not change commit identity or falsely attribute Zabnix-authored commits to a specific agent.
7. For the POS backend Git submodule: publish the verified backend SHA to ZABNIX/zerpai-pos-backend frpboy/main first, confirm it exists remotely, and then update the POS parent immutable gitlink on ZABNIX/zerpaiposnew frpboy/main only if needed.
8. Preserve the canonical shared R33 renderer in ERP packages/zerpai_r33_printing. Update POS's pinned package SHA only after validation. Do not claim 31/31 PDF parity without actual ERP/POS output artifacts and scenario evidence. Workstation key is not proof of authorization.
9. Auth refresh/logout must agree on validated refresh_token across Flutter, POS backend and ERP. Never automatically replay non-idempotent financial POST/PUT/PATCH/DELETE requests after a 401. Never weaken invoice, stock, payment, ledger or transaction-authorization rules.
10. Do not deploy, change live AWS infrastructure, run live migrations or financial mutations as part of agent/Git governance.
11. This scoped policy overrides older generic advice to create feature branches or PRs only for the three authorized AI-managed branches above; it does NOT replace other maintainers' team contribution process. Stop and explain conflicting instructions.

## Required report

Show actual repo root, remote URL, branch, HEAD before/after, files changed, test results, preserved local work, POS submodule SHA, and full commit URLs. Distinguish reported outcomes from independently executed tests.
