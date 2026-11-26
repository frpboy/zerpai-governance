> **AI-agent override for authorized personal branches — DEC-091 (2026-11-04):** The historical team-wide PR/feature-branch process below does **not apply to AI work on the owner's authorized branches**. For ZABNIX/zerpaiposnew and ZABNIX/zerpai-pos-backend, use only frpboy/main; for ZABNIX/zerpai-new, use only PlatformCatalyst/main. No PRs, no new branches, no other developer merges or pushes, no force. Follow [ZERPAI_AGENT_BRANCH_POLICY.md](ZERPAI_AGENT_BRANCH_POLICY.md).

# ZERPAI POS — Daily Branch Merging Protocol

A step-by-step operational guide for **Arun** (`ARUNTHOMAS3`), **Sinan**, and **Asaru** to merge daily changes cleanly into `main` without merge conflicts, lost work, or broken builds.

---

## 🎯 The Core Invariant

1. **`main` is protected:** No developer ever pushes directly to `main`.
2. **All merges happen via GitHub Pull Requests (PRs)** targeting `main`.
3. **Peer Review Rule:** Team members review & approve each other's PR (Sinan or Asaru reviews Arun's PR; Arun reviews Sinan/Asaru's PR — 1 required approval, no self-approvals).
4. **Automated Gates:** Gate 1 (Flutter Quality) and Gate 2 (NestJS Backend Quality) must both pass green on GitHub Actions before the merge button unlocks.
5. **No forced merges:** If a feature or fix is incomplete or failing tests by the 4:30 PM cutoff, it remains safely on your branch overnight. Never force-merge incomplete work.

---

## ⏰ Daily Merging Timeline (IST)

```
09:30 AM  Morning Sync: Fetch latest main into local branch (Arun / Sinan / Asaru)
   │
10:00 AM  Independent Development & Local Commits
   │
03:30 PM  PR Creation Cutoff: Push branch to GitHub & open PR to main
   │
04:00 PM  Reciprocal Code Review: Team members review & approve PRs
   │
04:30 PM  Conflict Check & CI Green Verification
   │
04:45 PM  Sequential Merge: Slot 1 Developer (Arun) merges first
   │
05:00 PM  Re-sync & Merge: Next Developer pulls updated main, verifies, merges
   │
05:15 PM  Evening Baseline: All developers pull integrated main
```

---

## 🔄 The Sequential Merge Protocol (Preventing Race Conditions)

If multiple developers hit "Merge" on GitHub at the exact same moment, the subsequent merge can cause unseen logical collisions or trigger merge conflicts on `main`. 

To eliminate this, use the **Sequential Merge Protocol**:

```mermaid
sequenceDiagram
    autonumber
    actor Arun as Arun (Slot 1)
    actor Team as Sinan / Asaru (Slot 2)
    participant GitHub as GitHub (main)

    Arun->>GitHub: Push arun/main PR & CI passes
    Team->>GitHub: Push PR & CI passes
    Team->>Arun: Approves Arun's PR
    Arun->>Team: Approves Teammate's PR
    Arun->>GitHub: Merges PR #1 into main
    Note over GitHub: main updated with Arun's code
    Team->>GitHub: git fetch origin main & git merge origin/main
    Note over Team: Verifies tests pass with Arun's latest code
    Team->>GitHub: Pushes merged branch (CI re-runs & passes)
    Team->>GitHub: Merges PR #2 into main
    Note over GitHub: main now cleanly contains integrated work!
    Arun->>GitHub: git pull origin main (Clean baseline for tomorrow)
    Team->>GitHub: git pull origin main (Clean baseline for tomorrow)
```

---

## 🛠️ Step-by-Step Command Playbook

### Phase 1: Morning Sync (09:30 AM)

Start every working day by updating your local `main` and integrating it into your active branch:

#### For Arun:
```bash
git fetch --prune origin
git switch main
git pull --ff-only origin main
git switch arun/main
git merge origin/main
```

#### For Sinan:
```bash
git fetch --prune origin
git switch main
git pull --ff-only origin main
git switch sinan/main
git merge origin/main
```

#### For Asaru:
```bash
git fetch --prune origin
git switch main
git pull --ff-only origin main
git switch asaru/main
git merge origin/main
```

---

### Phase 2: Opening the PR (03:30 PM)

Before pushing, run a quick local verification:

```bash
# 1. Run Flutter and backend tests locally
flutter test
cd zerpai-pos-backend && npm test -- --runInBand && cd ..

# 2. Check changed files
git status
git diff --check

# 3. Commit and push to origin
git add <specific-files>
git commit -m "feat(pos): your meaningful commit message"
### Phase 2: Opening the PR (03:30 PM)

Before pushing, run a quick local verification:

```bash
# 1. Run Flutter and backend tests locally
flutter test
cd zerpai-pos-backend && npm test -- --runInBand && cd ..

# 2. Check changed files
git status
git diff --check

# 3. Commit and push to origin
git add <specific-files>
git commit -m "feat(pos): your meaningful commit message"
git push -u origin arun/main   # (or sinan/main / asaru/main)
```

Then go to GitHub and click **New Pull Request**:
- **Base branch:** `main`
- **Compare branch:** `arun/main` (or `sinan/main` / `asaru/main`)
- Fill out the checklist in `.github/pull_request_template.md`.

---

### Phase 3: Reciprocal Code Review (04:00 PM)

- **Sinan / Asaru** opens Arun's PR on GitHub:
  - Check Files Changed.
  - Verify no accidental deletions or secret exposures.
  - If satisfied, click **Review changes → Approve**.
- **Arun** opens Teammates' PRs on GitHub:
  - Check Files Changed.
  - Verify UI contracts, API assumptions, and business calculations.
  - If satisfied, click **Review changes → Approve**.

---

### Phase 4: Sequential Merging (04:45 PM – 05:15 PM)

#### 1. Slot 1 Merges First (Arun):
- Ensure CI check is green (Gate 1 & Gate 2 passed).
- Ensure 1 approval is present.
- Click **Squash and merge** (or **Merge pull request**).

#### 2. Slot 2 Syncs & Re-verifies (Sinan / Asaru):
Before merging PR #2, teammates pull the freshly merged `main` into their branch:

```bash
git fetch origin main
git merge origin/main
```

- If Git merges cleanly:
  ```bash
  # Verify test suite with integrated changes
  flutter test
  cd zerpai-pos-backend && npm test -- --runInBand && cd ..
  git push origin <your-branch-name>
  ```
- If there is a merge conflict:
  ```bash
  # Review conflicting files
  git status
  # Open files, resolve conflict markers (<<<<<<<, =======, >>>>>>>)
  git add <resolved-files>
  git commit -m "merge: resolve conflicts with latest main"
  git push origin <your-branch-name>
  ```
- Once CI on PR #2 turns green again, click **Squash and merge**.

---

### Phase 5: Evening Baseline Sync (05:15 PM)

All developers pull the unified `main` so tomorrow begins with zero drift:

```bash
git switch main
git pull --ff-only origin main

# Update your working branch to the new baseline
git switch arun/main    # For Arun
# (or git switch sinan/main / asaru/main)
git merge origin/main
```

---

## 🚨 Emergency Rollback Playbook (If Staging Breaks)

If a merged PR introduces an unexpected defect into `main`, **never force-push or reset `main`**. Use GitHub's built-in safe revert:

1. On GitHub, navigate to the merged Pull Request.
2. Click the **Revert** button at the bottom of the PR page.
3. GitHub opens a new branch and PR: `revert-<pr-number>-<branch-name>`.
4. The other developer approves the revert PR.
5. Merge the revert PR into `main`.
6. The offending author investigates and fixes the issue locally on their branch before re-submitting tomorrow.
