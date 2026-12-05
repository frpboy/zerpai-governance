"""ZMIRS shadow checks. Input records are untrusted; never grants write or merge authority."""
import fnmatch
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
            for p in path.casefold().split("/")) and str(PurePosixPath(path)) == path)


def normalized_resources(values):
    raw = unique_strings(values, "resources")
    need(raw, "Missing resources")
    normalized = set()
    for item in raw:
        need(path_ok(item), "Invalid resource ID")
        normalized.add(item.casefold())
    need(len(raw) == len(normalized), "Case-colliding resource IDs")
    return normalized


def check_collisions(task, others):
    """Conservative declared-resource signals, not atomic admission or semantic proof."""
    resources = normalized_resources(task.get("resources"))
    findings = []
    seen = set()
    for other in others:
        oid = other.get("taskId")
        need(text(oid) and oid not in seen and oid != task.get("taskId"), "Invalid peer task")
        seen.add(oid)
        if other.get("state") in ("CLOSED", "CANCELLED", "INTEGRATED"):
            continue
        for left in sorted(resources):
            for right in sorted(normalized_resources(other.get("resources"))):
                # Canonical hierarchical resource IDs use '/' and include repo for file/symbol.
                if left == right or left.startswith(right + "/") or right.startswith(left + "/"):
                    severity = "MEDIUM" if left.startswith("file/") and right.startswith("file/") and left == right else "HIGH"
                    if left.startswith(("security/", "governance/")) or right.startswith(("security/", "governance/")):
                        severity = "CRITICAL"
                    findings.append({"taskId": oid, "resource": left, "peerResource": right, "severity": severity})
    return findings


def check_exclusions(changed_paths, exclusions):
    patterns = unique_strings(exclusions, "exclusions")
    need(not any(fnmatch.fnmatchcase(p.casefold(), pattern.casefold())
                 for p in changed_paths for pattern in patterns),
         "Explicitly excluded changed path")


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
    criteria = unique_strings(task.get("criteria"), "criteria")
    need(criteria, "Missing acceptance criteria")
    outcomes = task.get("criterionOutcomes")
    need(isinstance(outcomes, dict) and set(outcomes) == criteria and all(text(x) for x in outcomes.values()), "Missing criterion outcomes")
    need(task.get("repository") == result["repository"] and task.get("base") == result["base"], "Task baseline mismatch")
    expected = {k: result[k] for k in ("repository", "base", "head", "candidate", "tree")}
    expected.update(taskId=task["taskId"], scopeRevision=task["scopeRevision"], reservationToken=task["reservationToken"], policyDigest=policy_digest)
    need(text(registry.get("revision")), "Missing registry revision")
    expected["registryRevision"] = registry["revision"]
    for k, v in expected.items():
        need(context.get(k) == v, "Stale context: " + k)
    need(context.get("unknowns") == [], "Unresolved context")
    need({"AIDP-001", "ATCP-001", "BPP-001", "IVP-001", "MSP-001", "PCMP-001", "SMCP-001", "SMCP-002", "TECP-001", "ERP-REL-001"} <= unique_strings(context.get("policies"), "policies"), "Missing mandatory policy reference")
    scopes = task["paths"]
    need(isinstance(scopes, dict) and all(path_ok(p) for p in scopes), "Invalid approved paths")
    need(set(result["changedPaths"]) <= set(scopes), "Out-of-scope candidate paths")
    check_exclusions(result["changedPaths"], task.get("exclusions", []))
    resources = normalized_resources(task.get("resources"))
    prefix = "file/" + result["repository"].casefold() + "/"
    need({prefix + p.casefold() for p in result["changedPaths"]} <= resources, "Changed path omitted from resources")
    findings = check_collisions(task, bundle["activeTasks"])
    need(not findings, "Unresolved declared resource overlap; independent coordination required")
    measured, whitespace_signals = measure_changes(result["changedPaths"], scopes, result["base"], task["budget"], lambda path: git(root, "diff", "--no-renames", "--no-ext-diff", "--no-textconv", "--unified=0", result["base"], result["candidate"], "--", ":(literal)" + path))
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
    return {"status": "ADVISORY_STRUCTURE_ONLY_NOT_CERTIFIED", "measured": measured, "whitespaceReviewSignals": whitespace_signals, "namedTests": sorted(required), "authorityVerified": False, "mergeAuthorized": False}


def measure_changes(changed_paths, scopes, base, budget, diff_for):
    """Shared exact text-diff scope checks for candidate and isolated task."""
    need(set(changed_paths) <= set(scopes), "Out-of-scope changed paths")
    need(all(type(budget.get(k)) is int and budget[k]>=0 for k in ("files","addedLines","deletedLines","hunks")), "Invalid change budget")
    need(len(changed_paths)<=budget["files"],"Budget review required: files")
    added = removed = hunks = 0
    whitespace_signals = []
    for path in changed_paths:
        scope = scopes[path]
        need(scope.get("base") == base, "Region baseline mismatch: " + path)
        raw = diff_for(path).decode("utf-8", "strict")
        metadata = re.split(r"^@@ ", raw, maxsplit=1, flags=re.M)[0].splitlines()
        need(not any(line.startswith(("Binary files ", "GIT binary patch", "old mode ", "new mode ")) or
                     re.fullmatch(r"(?:new file mode|deleted file mode) (?:120000|160000)", line) or
                     re.fullmatch(r"index [0-9a-f]+\.\.[0-9a-f]+ (?:120000|160000)", line)
                     for line in metadata), "Unsupported binary or mode change: " + path)
        operation = "ADD" if any(line.startswith("new file mode ") for line in metadata) else "DELETE" if any(line.startswith("deleted file mode ") for line in metadata) else "MODIFY"
        need(operation in unique_strings(scope.get("operations"), "operations"), "Unauthorized operation: " + path)
        regions = scope.get("regions")
        need(isinstance(regions, list) and all(isinstance(r, list) and len(r) == 2 and all(type(n) is int for n in r) and 0 <= r[0] <= r[1] for r in regions), "Invalid approved regions: " + path)
        matches = list(re.finditer(r"^@@ -(\d+)(?:,(\d+))? \+\d+(?:,\d+)? @@[^\n]*$", raw, re.M))
        if not matches:
            need(operation in ("ADD", "DELETE") and any(re.fullmatch(r"index (?:0+\.\.e69de29[0-9a-f]*|e69de29[0-9a-f]*\.\.0+)", line) for line in metadata), "No attributable text hunks: " + path)
            continue
        for i, match in enumerate(matches):
            start = int(match[1]); count = int(match[2] or 1); end = start + max(0, count - 1)
            need(any(a <= start <= end <= b for a, b in regions), "Unauthorized hunk: " + path)
            body = raw[match.end():matches[i+1].start() if i+1 < len(matches) else len(raw)].splitlines()
            plus = [l[1:] for l in body if l.startswith("+")]; minus = [l[1:] for l in body if l.startswith("-")]
            added += len(plus); removed += len(minus); hunks += 1
            for k,v in (("addedLines",added),("deletedLines",removed),("hunks",hunks)):
                need(v<=budget[k],"Budget review required: "+k)
            # Whitespace may be semantic (literals, Python/YAML indentation, multiline text).
            # Report suspicious hunks for independent review rather than claiming equivalence.
            if (any(not line.strip() for line in plus + minus) or
                whitespace_difference(plus,minus)):
                whitespace_signals.append({"path": path, "baseLine": start})
    measured = {"files": len(changed_paths), "addedLines": added, "deletedLines": removed, "hunks": hunks}
    for k, v in measured.items():
        need(type(budget.get(k)) is int and 0 <= v <= budget[k], "Budget review required: " + k)
    return measured, whitespace_signals


def whitespace_difference(plus,minus):
    """Linear normalized lookup; detect different originals sharing a normalized value."""
    originals={}
    for line in minus:
        normalized=re.sub(r"\s+","",line)
        if normalized not in originals: originals[normalized]=line
        elif originals[normalized]!=line: originals[normalized]=None
    for line in plus:
        normalized=re.sub(r"\s+","",line)
        if normalized in originals and originals[normalized]!=line:return True
    return False
