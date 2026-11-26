> **AI-agent override for authorized personal branches — DEC-091 (2026-11-04):** The historical team-wide PR/feature-branch process below does **not apply to AI work on the owner's authorized branches**. For ZABNIX/zerpaiposnew and ZABNIX/zerpai-pos-backend, use only frpboy/main; for ZABNIX/zerpai-new, use only PlatformCatalyst/main. No PRs, no new branches, no other developer merges or pushes, no force. Follow [ZERPAI_AGENT_BRANCH_POLICY.md](ZERPAI_AGENT_BRANCH_POLICY.md).

# ZERPAI POS — Daily Git Branch Merging & Collaboration Plan

Team workflow for 3 developers · Arun, Sinan & Asaru · Flutter + NestJS + ERP integration

My recommendation is to use protected `main` with short-lived feature branches and daily pull requests (PRs). All developers can work independently throughout the day, review each other's code, and merge approved changes without overwriting unfinished work.

The objective is to integrate code every working day, but never force a merge simply because the day has ended.

> 📘 **Quick Operational Playbook:** See [DAILY_MERGE_PLAN.md](file:///c:/Users/HP/Documents/zerpai/POS/POS/DAILY_MERGE_PLAN.md) for the exact daily schedule, sequential merge sequence, and Git commands for Arun, Sinan, and Asaru.

---

## 1. Recommended Git branching architecture

Each feature branch starts from `main`. Neither developer merges directly into another developer's working branch.

| Branch      | Purpose                                       | Who may merge         |
| ----------- | --------------------------------------------- | --------------------- |
| `main`      | Stable, accepted integration code             | Approved PRs only     |
| `arun/*`    | Arun's feature/task branches                  | After review and CI   |
| `sinan/*`   | Sinan's feature/task branches                 | After review and CI   |
| `asaru/*`   | Asaru's feature/task branches                 | After review and CI   |
| `hotfix/*`  | Urgent production defects                     | Expedited reviewed PR |
| `release/*` | Optional stabilization for a specific release | Release owner         |

> A permanent `develop` branch is unnecessary. Short-lived task branches keep synchronization clean and avoid drift.

---

## 2. Daily operating schedule

Suggested daily workflow in IST:

| Time          | Arun (`arun/main`)    | Sinan (`sinan/main`)                | Asaru (`asaru/main`)            |
| ------------- | ----------------------------------- | ----------------------------------- | ------------------------------- |
| 9:30 AM       | Fetch latest `main`                 | Fetch latest `main`                 | Fetch latest `main`             |
| 9:45 AM       | Announce changed files & priorities | Announce changed files              | Announce changed files          |
| 10 AM–3:30 PM | Implement and commit                | Implement and commit                | Implement and commit            |
| 3:30 PM       | Push PR                             | Push PR                             | Push PR                         |
| 4:00 PM       | Reciprocal code reviews             | Reciprocal code reviews             | Reciprocal code reviews         |
| 4:30 PM       | Fix conflicts and rerun CI          | Fix conflicts and rerun CI          | Fix conflicts and rerun CI      |
| 5:00 PM       | Merge approved changes sequentially | Merge approved changes sequentially | Verify integrated functionality |
| 5:30 PM       | Confirm staging health              | Pull updated `main`                 | Pull updated `main`             |

Changes that are incomplete at the cutoff remain in their feature branches. They can continue the next day.

---

## 3. Mandatory GitHub protection settings

Set these in GitHub under **Settings → Rules → Rulesets** (or Branch Protection):

### GitHub configuration checklist
- [x] **Require pull request before merging:** No direct pushes to `main`.
- [x] **Require 1 approval:** The other developer reviews the change (no self-approvals).
- [x] **Require status checks to pass:** Build, analyze, unit tests, and integration checks.
- [x] **Require branch to be up to date:** Test against the latest `main`.
- [x] **Dismiss stale approvals:** Re-approval required after material new commits.
- [x] **Require resolved conversations:** Unresolved review comments block merging.
- [x] **Block force pushes and deletion:** Protect repository history.
- [x] **Apply protection to administrators:** Avoid routine bypasses.

---

## 4. Git commands for both developers

### Start each working day

```bash
git fetch --prune origin
git switch main
git pull --ff-only origin main

# Create a branch for a new task
git switch -c fix/product-loading
```

For an existing feature branch:

```bash
git fetch origin
git switch fix/product-loading

# Incorporate current main without rewriting a shared branch's published history
git merge origin/main
```

If a developer has uncommitted changes, they should commit or stash them before synchronization.

### End each working day

```bash
git status
git diff --check

git add <specific-files>
git commit -m "fix(pos): improve product loading"
git push -u origin fix/product-loading
```

Open a PR targeting `main`. Once approved and all CI checks are green, use **Squash and merge** for a short-lived task branch.

*(Note: For long-lived branches merged repeatedly into one another, use standard merge commits instead of repeated squash-merging to prevent conflict replay).*

---

## 5. Conflict prevention for ZERPAI POS

The greatest concern in this repository is not Git reporting a textual conflict. It is Git successfully merging two modifications that are logically incompatible (e.g. backend DTO contract vs. frontend parser mismatch).

### Responsibility Boundaries:

| Area                               | Primary developer             | Coordination rule                     |
| ---------------------------------- | ----------------------------- | ------------------------------------- |
| Active POS checkout, flows & fixes | Arun (`arun/main`)      | Coordinates contracts with team       |
| Product APIs, batches, pricing     | Sinan (`sinan/main`)          | Notify Arun & Asaru on model changes  |
| Flutter screens and layouts        | Asaru (`asaru/main`)          | Don't silently change API assumptions |
| POS checkout and payment logic     | Joint review (Arun/Sinan)     | Verify business behavior and calculations |
| ERP entity and warehouse mapping   | Joint review (Arun/Asaru)     | Mandatory cross-entity tests          |
| Shared models, auth and API client | Joint team review             | Discuss before editing                |

- Isolate changes into dedicated branches (`fix/*`, `feat/*`).
- Never replace the working repository wholesale with a backup ZIP.
- Agree on API contracts first before editing shared files.

---

## 6. Automated checks before every merge

Four verification gates for CI / PR testing:

1. **Gate 1 — Flutter Quality (Required):**
   - `flutter analyze`
   - `flutter test`
   - `flutter build web`
2. **Gate 2 — NestJS Quality (Required):**
   - `npm ci`
   - `npm run build`
   - `npm test -- --runInBand`
3. **Gate 3 — API Contract & Security:**
   - Validate product response models, authentication, organisation/entity scoping, and transaction contracts.
4. **Gate 4 — Staging Smoke Tests:**
   - Verify product lookup, batch selection, stock availability, checkout, payments, and critical ERP errors.

---

## 7. Safe conflict recovery and rollback

When a merge conflict happens, the developer responsible for the PR resolves it on their own feature branch—never directly on `main`:

```bash
git switch fix/product-loading
git fetch origin
git merge origin/main

# Review conflicting files
git status

# After manually resolving:
git add <resolved-files>
git commit
git push
```

- If resolving goes wrong before commit: `git merge --abort`.
- If an incorrect PR was already merged into `main`: revert via a new reviewed PR (`git revert`) rather than resetting or force-pushing `main`.

---

## 8. Deployment separation

Keep merging and deployment as separate milestones:
- **Merge:** Approved code enters `main` after checks pass.
- **Staging:** Automatically builds merged code for integrated testing.
- **Production:** Deploys a tested commit or tagged release after explicit validation.

---

## 9. Rollout schedule & team policy

| Day   | Implementation target                                                            |
| ----- | -------------------------------------------------------------------------------- |
| Day 1 | Inspect existing branches; protect `main`; establish backup and staging baseline |
| Day 2 | Add Flutter and NestJS CI checks; confirm both run successfully                  |
| Day 3 | Configure PR template, reviewers and shared-file ownership                       |
| Day 4 | Run the first coordinated daily merge with product-loading fixes                 |
| Day 5 | Test rollback, review branch hygiene, and finalize the merge policy              |

### Team Policy

> **No direct push to `main`. No overwriting someone else's branch. No force-pushing shared history. No merge without review and passing checks. No production release without validation.**
