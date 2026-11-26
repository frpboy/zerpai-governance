# AI Agent Mandatory Reads

All AI agents (ChatGPT, Claude, Gemini, Cursor, Copilot, CodeRabbit) must read these files before suggesting or generating implementation changes.

## Mandatory Startup Reads
1. `ZERPAI_ERP_MASTER_AUTHORITATIVE_GUIDE.md` (Authoritative Master Project Specification)
2. `AGENTS.md`
3. `DECISIONS.md` (Authoritative Architectural & Engineering Decisions Log)
4. `AI_AGENT_RULES.md`
5. `REUSABLES.md`
6. `current schema.md` (authoritative DB source of truth)
7. `AWS_INFRASTRUCTURE_ARCHITECTURE.md`
8. `ARCHITECTURE_GUARDRAILS.md`
9. `DATABASE_CHANGE_POLICY.md`
10. `FRONTEND_STANDARDS.md`
11. `BACKEND_STANDARDS.md`
12. `TESTING_STRATEGY.md`
13. `SAFE_CHANGE_ENGINEERING_RULE.md`
14. `log-PlatformCatalyst.md` (last 2000 lines)
15. `PRE_MERGE_TEST_AND_DEPLOY_GATE.md` (Mandatory 13-step pre-merge, full-stack test, push & deploy gate; also enforced via the `zerpai-governance` agent skill)

## PR Scope Discipline (Strict)
- Only include files needed for the exact task.
- Never generate PRs with broad unrelated project changes.
- Keep in-progress work on personal branches; open focused PRs only.
- If a file is changed, AI output must justify why that file is required.

## Reusables and Theming
- Check `REUSABLES.md` first; use existing reusable abstractions where possible.
- If repeated pattern appears in 2+ touched places, suggest reusable extraction/promotion.
- No hardcoded colors in feature code; use centralized `AppTheme`/approved theme tokens.

## Database Integrity
- `current schema.md` is authoritative. In conflicts, `current schema.md` wins.
- `PRD/prd_schema.md` is secondary cross-reference.

## Enforcement
- If required context files are not read, AI should pause and request/perform context loading before proposing implementation.
