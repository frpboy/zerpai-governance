# SMCP-001 — Strict Minimal Change & Scope Protection

**Status:** mandatory for every governed AI task.  **Enforcement:** opt-in; it
does not affect a developer or repository until the governance skill is invoked
with change-scope enforcement.

## Principle

Maximum necessary investigation. Minimum necessary modification. Zero
unauthorized changes. A working result is unacceptable when it includes an
unnecessary or unauthorized change.

## Before the first application write

The agent must understand the request, inspect the implementation and reusable
patterns, trace dependencies and regressions, record Git state, and determine
the smallest unambiguous change. Read access is not write permission. Material
uncertainty about behavior, architecture, data, security, or scope requires a
focused developer clarification and the status
`BLOCKED_PENDING_DEVELOPER_CLARIFICATION`.

Create a task scope with `scripts/initialize-change-scope.ps1` before writing.
The generated record is user-local, never committed to an application
repository, and captures the repository identity, branch, starting HEAD,
developer baseline (staged, unstaged, and untracked content), authorized files,
regions, tests, and explicit exclusions.

## Scope and editing rules

Use targeted edits and existing patterns. Do not rewrite files, reformat,
rename, refactor, upgrade dependencies, alter CI/CD, database schemas,
configuration, authentication, deployment, unrelated tests, or another
developer's work unless specifically authorized. A material scope expansion
must be approved by the developer before the additional write and recorded in
the task scope; an agent cannot approve its own expansion.
The active conversation is the authoritative approval source. Record the actual
developer statement, IST timestamp, session identifier, affected files and
reason, and append the approval to the configured developer log. The validator
checks record structure; editable metadata cannot authenticate identity or stop
deliberate tampering by an agent with equivalent filesystem permissions.

Run `scripts/validate-change-scope.ps1` after changes and before completion,
commit, push, merge, or deployment. It fails closed for missing or invalid scope
records and reports files, lines, hunks, protected paths, formatting-only diffs,
generated artifacts, and developer-baseline conflicts. Automated checks cannot
judge business necessity: the agent must review every attributable hunk.
Explicit exclusions are repository-relative PowerShell wildcard file patterns
and are enforced automatically. Code-region restrictions and semantic
necessity require manual hunk review; the validator does not prove either.

## Completion

Run relevant targeted and regression checks, preserve pre-existing work, and
report objective, implementation, changed files and statistics, reasons,
expansions, preserved work, real test results, unrelated findings, uncertainty,
and scope result. Valid final states are `PASS`, `BLOCKED_SCOPE_VIOLATION`,
`BLOCKED_PENDING_DEVELOPER_CLARIFICATION`, `BLOCKED_REGRESSION`, and
`BLOCKED_EXISTING_WORK_CONFLICT`.
