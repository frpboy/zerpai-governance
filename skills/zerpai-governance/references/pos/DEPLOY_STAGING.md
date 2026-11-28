# ZERPAI POS — Staging Deployment & Rollback Runbook (Secret-Free)

> **Scope:** Staging only (`pos-staging.zerpai.com`), AWS account `009736588281`, region `ap-south-2`.
> **Authorization:** Staging-only deploys require explicit user/maintainer authorization AND passing `.\scripts\quality-gate.ps1 -Mode Full` (`DEPLOY_VERIFIED`). Never run production scripts or target production resources.

---

## 1. Repositories & Layout

| Component | Canonical Remote | Authorized Branch (`DEC-091`) | Notes |
| --- | --- | --- | --- |
| POS Frontend + Backend | `https://github.com/ZABNIX/zerpaiposnew.git` | `frpboy/main` | `backend/` is a directory inside `zerpaiposnew` (not a submodule; `.gitmodules` absent). |
| ERP Companion (Gate) | `https://github.com/ZABNIX/zerpai-new.git` | `PlatformCatalyst/main` | Must be clean and pushed. Point `$env:ZERPAI_ERP_DIR` to a clean ERP checkout/worktree. |

If your ERP checkout is on another branch (e.g., `muzammil/main`), create a separate clean worktree for the gate:

```powershell
git -C <your-erp-repo> fetch origin
git -C <your-erp-repo> worktree add <erp-gate-dir> origin/PlatformCatalyst/main
$env:ZERPAI_ERP_DIR = "<erp-gate-dir>"
```

---

## 2. Staging AWS Resources (POS)

- **AWS Account:** `009736588281` | **Primary Region:** `ap-south-2` | **CloudFront ACM Region:** `us-east-1`
- **Frontend Domain:** `https://pos-staging.zerpai.com` | **API Base URL:** `https://pos-staging.zerpai.com/api/v1`
- **Upstream ERP Staging API:** `https://staging.zerpai.com/api/v1`
- **S3 Bucket:** `zerpai-pos-staging-web-009736588281`
- **CloudFront Distribution:** `EWL989TCPKNRI` (`dba5tyk4a5r3b.cloudfront.net`)
- **ECR Repository:** `zerpai-pos-backend-staging`
- **ECS Cluster / Service / Task Family:** `zerpai-cluster` / `zerpai-pos-backend-staging` / `zerpai-pos-backend-staging`
- **CloudWatch Log Group:** `/ecs/zerpai-pos-backend-staging`
- **Cognito User Pool (Shared Staging):** `ap-south-2_cOqK4ew4Z`
- **Secrets Manager / RDS (POS Backend):** None directly on POS backend (`secrets: null`; POS backend proxies to ERP staging).

---

## 3. Pre-Deploy Gate (Mandatory)

Verify identity and run the Full-mode quality gate from the POS root:

```powershell
aws sts get-caller-identity --output json
.\scripts\quality-gate.ps1 -Mode Full
```

- Evidence is written to `$env:ZERPAI_ERP_DIR\artifacts\release-evidence\latest-evidence.json`.
- `deploy-staging.ps1 -Execute` enforces this via `$env:ZERPAI_ERP_DIR\scripts\aws\assert-release-gate.ps1` (`mode == "Full"`, `eligibility == "DEPLOY_VERIFIED"`, `< 24h` old, matching ERP & POS HEAD SHAs).

---

## 4. Deploy Commands (From POS Root)

```powershell
# Dry-run preflight (zero AWS writes)
.\deploy-staging.ps1 -Target All

# Deploy Frontend + Backend to staging (mutating)
.\deploy-staging.ps1 -Target All -Execute

# Or deploy individually:
.\deploy-staging.ps1 -Target Frontend -Execute
.\deploy-staging.ps1 -Target Backend -Execute
```

**Required `--dart-define` flags (set automatically by `deploy-staging.ps1`):**
- `POS_ENV=staging`
- `POS_API_BASE_URL=https://pos-staging.zerpai.com/api/v1`
- `POS_RELEASE_ID=staging-<timestamp>-<12charSha>`

**Migrations:** None. POS backend has no direct DB migrations.

**CI Alternative:** Trigger GitHub Actions workflow **"ZERPAI POS - CI and Staging Deployment"** (`.github/workflows/zerpai-pos-staging.yml`) on `main` if local Docker/ECR login is blocked by endpoint policy.

---

## 5. Staging Rollback (Separate from Production)

**Never** run `scripts/aws/rollback-production.ps1` on staging.

```powershell
# 1. List recent POS staging task definition revisions
aws ecs list-task-definitions --family-prefix zerpai-pos-backend-staging --region ap-south-2 --sort DESC --max-items 5

# 2. Roll back POS backend ECS service to a prior revision
.\deploy-staging.ps1 -Target Backend -RollbackBackendRevision <revision> -Execute
```

For frontend rollback, re-sync an archived build from `build\staging-archive\<timestamp>` to `s3://zerpai-pos-staging-web-009736588281` and invalidate CloudFront `EWL989TCPKNRI`.

---

## 6. Post-Deploy Verification

1. `GET https://pos-staging.zerpai.com/version.json` — confirm `git_sha` matches shipped HEAD.
2. `GET https://pos-staging.zerpai.com/api/v1/health` — confirm healthy response.
3. Log in with staging test roles (Cashier / Branch Manager / Org Admin) and test checkout, held carts/recall, return/exchange, R33 receipt printing, and ERP↔POS sync.
4. Check CloudWatch Logs in `/ecs/zerpai-pos-backend-staging` (`ap-south-2`).
