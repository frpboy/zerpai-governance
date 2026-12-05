"""ZMIRS shadow checks. Input records are untrusted; never grants write or merge authority."""
import re
from pathlib import PurePosixPath


class InvalidEvidence(ValueError):
    pass


def need(condition, message):
    if not condition:
        raise InvalidEvidence(message)


def text(value):
    return isinstance(value, str) and bool(value.strip())


def unique_strings(value, label):
    need(isinstance(value, list) and all(text(v) for v in value), "Invalid " + label)
    need(len(value) == len(set(value)), "Duplicate " + label)
    return set(value)


def path_ok(path):
    return (text(path) and not any(c in path for c in "\\:\r\n\0")
            and not path.startswith("/") and all(p not in ("", ".", "..", ".git")
            for p in path.split("/")) and str(PurePosixPath(path)) == path)


def check_collisions(task, others):
    """Conservative declared-resource signals, not atomic admission or semantic proof."""
    resources = unique_strings(task.get("resources"), "resources")
    findings = []
    seen = set()
    for other in others:
        oid = other.get("taskId")
        need(text(oid) and oid not in seen and oid != task.get("taskId"), "Invalid peer task")
        seen.add(oid)
        if other.get("state") in ("CLOSED", "CANCELLED", "INTEGRATED"):
            continue
        for left in sorted(resources):
            for right in sorted(unique_strings(other.get("resources"), "peer resources")):
                # Canonical hierarchical resource IDs use '/' and include repo for file/symbol.
                if left == right or left.startswith(right + "/") or right.startswith(left + "/"):
                    severity = "MEDIUM" if left.startswith("file/") and right.startswith("file/") and left == right else "HIGH"
                    if left.startswith(("security/", "governance/")) or right.startswith(("security/", "governance/")):
                        severity = "CRITICAL"
                    findings.append({"taskId": oid, "resource": left, "peerResource": right, "severity": severity})
    return findings


def validate_candidate(root, result, policy_digest, bundle, registry, git):
    """Check structural consistency against the existing exact-candidate guard result.

    The caller must independently authenticate all sources, reviews and actual tests.
    Even complete input can only return an advisory structural result.
    """
    need(bundle.get("schemaVersion") == 1 and registry.get("schemaVersion") == 1, "Unknown schema")
    task, context = bundle["task"], bundle["context"]
    for k in ("taskId", "owner", "sessionId", "objective", "scopeRevision", "reservationToken", "branch"):
        need(text(task.get(k)), "Missing task " + k)
    need(task.get("materialUnknowns") == [], "Unresolved or unspecified material unknowns")
    need(task.get("reservationState") == "ACTIVE", "Missing or inactive reservation snapshot")
    need(unique_strings(task.get("criteria"), "criteria"), "Missing acceptance criteria")
    need(task.get("repository") == result["repository"] and task.get("base") == result["base"], "Task baseline mismatch")
    expected = {k: result[k] for k in ("repository", "base", "head", "candidate", "tree")}
    expected.update(taskId=task["taskId"], scopeRevision=task["scopeRevision"], reservationToken=task["reservationToken"], policyDigest=policy_digest)
    need(text(registry.get("revision")), "Missing registry revision")
    expected["registryRevision"] = registry["revision"]
    for k, v in expected.items():
        need(context.get(k) == v, "Stale context: " + k)
    need(context.get("unknowns") == [], "Unresolved context")
    need({"AIDP-001", "ATCP-001", "BPP-001", "IVP-001", "MSP-001", "PCMP-001", "SMCP-001", "SMCP-002", "TECP-001", "ERP-REL-001"} <= unique_strings(context.get("policies"), "policies"), "Missing mandatory policy reference")
    findings = check_collisions(task, bundle["activeTasks"])
    need(not findings, "Unresolved declared resource overlap; independent coordination required")
    scopes = task["paths"]
    need(isinstance(scopes, dict) and all(path_ok(p) for p in scopes), "Invalid approved paths")
    need(set(result["changedPaths"]) <= set(scopes), "Out-of-scope candidate paths")
    added = removed = hunks = 0
    for path in result["changedPaths"]:
        scope = scopes[path]
        need(scope.get("base") == result["base"], "Region baseline mismatch: " + path)
        raw = git(root, "diff", "--no-renames", "--no-ext-diff", "--no-textconv", "--unified=0", result["base"], result["candidate"], "--", ":(literal)" + path).decode("utf-8", "strict")
        need(not any(s in raw for s in ("Binary files ", "GIT binary patch", "old mode ", "new mode ", "mode 120000", "mode 160000")), "Unsupported binary or mode change: " + path)
        operation = "ADD" if "new file mode " in raw else "DELETE" if "deleted file mode " in raw else "MODIFY"
        need(operation in unique_strings(scope.get("operations"), "operations"), "Unauthorized operation: " + path)
        regions = scope.get("regions")
        need(isinstance(regions, list) and all(isinstance(r, list) and len(r) == 2 and all(type(n) is int for n in r) and 0 <= r[0] <= r[1] for r in regions), "Invalid approved regions: " + path)
        matches = list(re.finditer(r"^@@ -(\d+)(?:,(\d+))? \+\d+(?:,\d+)? @@[^\n]*$", raw, re.M))
        need(matches, "No attributable text hunks: " + path)
        for i, match in enumerate(matches):
            start = int(match[1]); count = int(match[2] or 1); end = start + max(0, count - 1)
            need(any(a <= start <= end <= b for a, b in regions), "Unauthorized hunk: " + path)
            body = raw[match.end():matches[i+1].start() if i+1 < len(matches) else len(raw)].splitlines()
            plus = [l[1:] for l in body if l.startswith("+")]; minus = [l[1:] for l in body if l.startswith("-")]
            need(not (plus and minus and [re.sub(r"\s+", "", l) for l in plus] == [re.sub(r"\s+", "", l) for l in minus]), "Formatting-only hunk: " + path)
            added += len(plus); removed += len(minus); hunks += 1
    budget = task["budget"]
    measured = {"files": len(result["changedPaths"]), "addedLines": added, "deletedLines": removed, "hunks": hunks}
    for k, v in measured.items():
        need(type(budget.get(k)) is int and 0 <= v <= budget[k], "Budget review required: " + k)
    records = registry["records"]
    need(isinstance(records, dict) and records, "Missing registry records")
    ids = unique_strings(task.get("registryIds"), "registry IDs")
    need(ids and ids <= set(records), "Missing or unknown registry coverage")
    required = set()
    for rid in ids:
        row = records[rid]
        need(row.get("status") == "VERIFIED", "Unverified registry record: " + rid)
        required.update(unique_strings(row.get("requiredTests"), "registered tests"))
    required.update(unique_strings(task.get("requiredTests"), "task tests"))
    need(required, "No named tests")
    tests = bundle["tests"]
    need(isinstance(tests, dict) and required <= set(tests), "Missing named test evidence")
    for tid in required:
        row = tests[tid]
        need(all(row.get(k) == v for k, v in expected.items()) and row.get("status") == "PASS" and row.get("skipped") is False and row.get("flaky") is False and text(row.get("outputReference")), "Invalid or stale named test: " + tid)
    sessions = {task["sessionId"]}
    reviews = bundle["reviews"]
    for role in ("independentReview", "regressionVerification", "integrationReview"):
        row = reviews[role]; sid = row.get("sessionId")
        need(text(sid) and sid not in sessions and all(row.get(k) == v for k, v in expected.items()) and row.get("status") == "REVIEW_COMPLETE" and row.get("openFindings") == [], "Incomplete, stale or nonindependent review: " + role)
        sessions.add(sid)
    return {"status": "ADVISORY_STRUCTURE_ONLY_NOT_CERTIFIED", "measured": measured, "namedTests": sorted(required), "authorityVerified": False, "mergeAuthorized": False}
