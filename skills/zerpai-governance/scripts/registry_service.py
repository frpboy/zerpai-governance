"""Reference ATCP service. Run only in approved private infrastructure behind TLS.
No production deployment, role provisioning or semantic/host enforcement is implied.
"""
import hashlib
import hmac
import json
import os
import re
import secrets
import time
from dataclasses import dataclass, replace
from pathlib import Path
from wsgiref.simple_server import make_server

from zmirs_checks import check_collisions, normalized_resources, path_ok, InvalidEvidence

DDL = """
CREATE TABLE IF NOT EXISTS zmirs_tasks (
  id text PRIMARY KEY, owner_id text NOT NULL, owner_person_id text NOT NULL, revision bigint NOT NULL,
  active_scope jsonb, pending_scope jsonb, state text NOT NULL,
  fence text, lease_until timestamptz
 );
-- Existing reference databases require verified owner identity reconciliation.
ALTER TABLE zmirs_tasks ADD COLUMN IF NOT EXISTS owner_person_id text;
CREATE TABLE IF NOT EXISTS zmirs_events (
  id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  task_id text NOT NULL, actor text NOT NULL, action text NOT NULL,
  revision bigint NOT NULL, detail jsonb NOT NULL,
  created_at timestamptz NOT NULL DEFAULT clock_timestamp()
);
CREATE TABLE IF NOT EXISTS zmirs_requests (
  actor text NOT NULL, request_id text NOT NULL, digest text NOT NULL,
  response jsonb NOT NULL, PRIMARY KEY(actor, request_id)
);
"""
REPOSITORIES = {"zabnix/zerpai-new", "zabnix/zerpaiposnew", "frpboy/zerpai-governance", "zabnix/zabnix-cortex"}
ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.:-]{0,127}$")
SHA = re.compile(r"^[a-f0-9]{40}$")


class Denied(ValueError):
    pass


def require(condition, reason):
    if not condition:
        raise Denied(reason)


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)


def identifier(value):
    return isinstance(value, str) and ID.fullmatch(value) is not None


def nonblank(value):
    return isinstance(value, str) and bool(value.strip())


def scope_validate(scope):
    require(isinstance(scope, dict), "Scope object required")
    required = {"repository", "base", "startingHead", "branch", "sessionId", "objective",
                "criteria", "criterionOutcomes", "resources", "paths", "budget",
                "materialUnknowns", "registryIds", "requiredTests", "workspace",
                "risk", "dependencies", "exclusions"}
    require(set(scope) == required, "Missing or unknown scope fields")
    require(isinstance(scope["repository"], str) and scope["repository"].casefold() in REPOSITORIES, "Unapproved repository")
    require(all(isinstance(scope[k], str) and SHA.fullmatch(scope[k]) for k in ("base", "startingHead")), "Full SHA required")
    require(scope["base"] == scope["startingHead"], "New scope must start from its declared canonical baseline")
    require(nonblank(scope["branch"]) and "/" in scope["branch"] and not scope["branch"].startswith(("refs/", "/")), "Task branch required")
    require(all(nonblank(scope[k]) for k in ("sessionId", "objective", "workspace")), "Missing task context")
    require(scope["materialUnknowns"] == [], "Material impact unresolved")
    require(scope["risk"] in ("LOW", "MEDIUM", "HIGH", "CRITICAL"), "Invalid risk")
    for k in ("criteria", "registryIds", "requiredTests", "dependencies", "exclusions"):
        v = scope[k]
        require(isinstance(v, list) and all(nonblank(i) for i in v) and len(set(v)) == len(v), "Invalid " + k)
    require(scope["criteria"] and scope["requiredTests"] and scope["registryIds"], "Missing criteria, tests or registry IDs")
    require(isinstance(scope["criterionOutcomes"], dict) and set(scope["criterionOutcomes"]) == set(scope["criteria"]) and all(nonblank(v) for v in scope["criterionOutcomes"].values()), "Missing criterion outcomes")
    resources = normalized_resources(scope["resources"])
    paths = scope["paths"]
    require(isinstance(paths, dict) and paths and all(path_ok(p) for p in paths), "Missing or unsafe paths")
    require(len({p.casefold() for p in paths}) == len(paths), "Case-colliding paths")
    prefix = "file/" + scope["repository"].casefold() + "/"
    require({prefix+p.casefold() for p in paths} <= resources, "Missing file resources")
    for p, rule in paths.items():
        require(isinstance(rule, dict) and set(rule) == {"base", "operations", "regions"}, "Invalid path rule")
        require(rule["base"] == scope["base"], "Stale path rule")
        ops, regions = rule["operations"], rule["regions"]
        require(isinstance(ops, list) and ops and all(o in ("ADD", "MODIFY", "DELETE") for o in ops) and len(set(ops)) == len(ops), "Invalid operations")
        require(isinstance(regions, list) and regions and all(isinstance(x, list) and len(x) == 2 and all(type(n) is int for n in x) and 0 <= x[0] <= x[1] for x in regions), "Invalid regions")
    budget = scope["budget"]
    require(isinstance(budget, dict) and set(budget) == {"files", "addedLines", "deletedLines", "hunks"} and all(type(v) is int and v >= 0 for v in budget.values()), "Invalid budget")
    require(budget["files"] >= len(paths), "Budget smaller than scope")
    return scope


@dataclass(frozen=True)
class Principal:
    id: str
    role: str
    person_id: str
    # None preserves standalone reference behavior; gateway passes exact membership roles.
    repository_roles: dict | None = None


def owner_authorized(actor, row):
    return (actor.role == "developer" and actor.id == row["owner_id"]
            and actor.person_id == row["owner_person_id"])


class Registry:
    """One short transaction/admission lock per operation, no long coding lock.
    Expired active tasks remain collision blockers; no automatic reassignment.
    All identifiers and role decisions come from the authenticated server principal.
    """
    def __init__(self, dsn, lease_seconds, closure_key=None):
        require(type(lease_seconds) is int and 30 <= lease_seconds <= 86400, "Invalid lease configuration")
        self.dsn, self.lease_seconds = dsn, lease_seconds
        # Retained only for compatibility with callers of the previous constructor.

    def connect(self):
        import psycopg
        from psycopg.rows import dict_row
        return psycopg.connect(self.dsn, row_factory=dict_row, connect_timeout=5)

    def initialize(self):
        # Explicit operator-only initialization; never called by normal requests.
        with self.connect() as conn:
            conn.execute("SELECT pg_advisory_xact_lock(973224601)")
            conn.execute(DDL)

    def action(self, actor, body):
        from psycopg.types.json import Jsonb
        require(isinstance(actor, Principal) and identifier(actor.id) and identifier(actor.person_id) and actor.role in ("developer", "reviewer", "ci"), "Invalid principal")
        require(isinstance(body, dict), "Invalid request")
        require(set(body) <= {"action", "requestId", "taskId", "revision", "scope", "fence", "evidence"}, "Unknown request fields")
        action, key, taskid = (body.get(k) for k in ("action", "requestId", "taskId"))
        require(all(identifier(x) for x in (action, key, taskid)), "Invalid action or identifiers")
        digest = hashlib.sha256(canonical(body).encode()).hexdigest()
        with self.connect() as conn:
            conn.execute("SET LOCAL lock_timeout = '5s'")
            conn.execute("SET LOCAL statement_timeout = '15s'")
            conn.execute("SELECT pg_advisory_xact_lock(973224601)")
            row = conn.execute("SELECT *, lease_until > clock_timestamp() AS live FROM zmirs_tasks WHERE id=%s", (taskid,)).fetchone()
            require(actor.repository_roles is not None, "Repository membership required")
            if actor.repository_roles is not None:
                roles=actor.repository_roles
                require(isinstance(roles,dict) and all(k in REPOSITORIES and v in ("developer","reviewer","ci") for k,v in roles.items()),"Invalid repository membership")
                if action!="snapshot":
                    candidate_scope=body.get("scope") if action=="propose" else (row["active_scope"] or row["pending_scope"] if row else None)
                    require(isinstance(candidate_scope,dict) and isinstance(candidate_scope.get("repository"),str),"Repository membership required")
                    repo=candidate_scope["repository"].casefold()
                    require(repo in roles,"Repository membership required")
                    # Do not expose existing rows/receipts in another repository via a reused task ID.
                    if row:
                        stored=row["active_scope"] or row["pending_scope"]
                        require(stored and stored["repository"].casefold()==repo,"Task repository mismatch")
                    actor=replace(actor,role=roles[repo])
            prior = conn.execute("SELECT digest,response FROM zmirs_requests WHERE actor=%s AND request_id=%s", (actor.id,key)).fetchone()
            if prior:
                require(prior["digest"] == digest, "Idempotency key reused")
                # Historical mutation receipt is not a current authorization.
                return dict(prior["response"], replay=True, authorization=False)
            if action == "snapshot":
                # No secrets, raw scope contents or fence from other tasks.
                rows = conn.execute("SELECT id,revision,state,active_scope,lease_until,lease_until > clock_timestamp() AS live FROM zmirs_tasks WHERE active_scope IS NOT NULL AND state NOT IN ('CLOSED','CANCELLED') ORDER BY id").fetchall()
                if actor.repository_roles is not None:
                    rows=[x for x in rows if x["active_scope"]["repository"].casefold() in actor.repository_roles]
                revision = conn.execute("SELECT COALESCE(MAX(id),0) AS rev FROM zmirs_events").fetchone()["rev"]
                return {"status":"SNAPSHOT_NOT_AUTHORIZATION", "registryRevision":str(revision), "activeTasks":[{"taskId":x["id"],"revision":x["revision"],"state":x["state"] if x["live"] else ("AWAITING_CLAIM" if x["lease_until"] is None else "STALE"),"resources":x["active_scope"]["resources"]} for x in rows]}
            if action == "inspect":
                require(row is not None and (actor.role == "reviewer" or (actor.id == row["owner_id"] and actor.person_id == row["owner_person_id"])), "Task access denied")
                return {"status":"TASK_NOT_AUTHORIZATION","taskId":taskid,"revision":row["revision"],"state":row["state"],"owner":row["owner_id"],"activeScope":row["active_scope"],"pendingScope":row["pending_scope"],"live":row["live"] is True}
            if action == "propose":
                require(actor.role == "developer" and row is None and body.get("revision") == 0, "Task already exists or invalid proposer")
                scope = scope_validate(body.get("scope"))
                conn.execute("INSERT INTO zmirs_tasks(id,owner_id,owner_person_id,revision,pending_scope,state) VALUES(%s,%s,%s,1,%s,'PREFLIGHT')",(taskid,actor.id,actor.person_id,Jsonb(scope)))
                rev, state = 1, "PREFLIGHT"
            else:
                require(row is not None, "Unknown task")
                require(type(body.get("revision")) is int and body["revision"] == row["revision"], "Stale task revision")
                rev, state = row["revision"], row["state"]
                require(identifier(row["owner_person_id"]), "Owner identity requires reconciliation")
                owner = owner_authorized(actor, row)
                live = state == "RESERVED" and row["live"] is True
                unclaimed = state == "RESERVED" and row["fence"] is None and row["lease_until"] is None
                has_fence = nonblank(body.get("fence")) and row["fence"] is not None and hmac.compare_digest(body["fence"],row["fence"])
                if action == "check":
                    require((owner or actor.role == "ci") and live and has_fence, "Stale, expired or unauthorized reservation")
                    # Always check current state; do not store idempotent authorization.
                    return {"status":"CURRENT_RESERVATION", "taskId":taskid,"revision":rev,"owner":row["owner_id"],"scope":row["active_scope"],"authorization":False}
                if action == "expand":
                    require(owner and live and has_fence and row["pending_scope"] is None, "Expansion requires current owner reservation")
                    new = scope_validate(body.get("scope"))
                    old = row["active_scope"]
                    require(all(new[k] == old[k] for k in ("repository","base","startingHead","branch","sessionId","workspace")), "Expansion cannot change identity")
                    require(normalized_resources(old["resources"]) <= normalized_resources(new["resources"]), "Expansion cannot release reserved resources")
                    # While pending, old approval remains valid at its existing revision.
                    conn.execute("UPDATE zmirs_tasks SET pending_scope=%s WHERE id=%s",(Jsonb(new),taskid))
                elif action == "approve":
                    require(owner and row["pending_scope"] is not None and state in ("PREFLIGHT","RESERVED") and (state == "PREFLIGHT" or (live and has_fence)), "Owner approval of current pending scope required")
                    # The owner must name the exact pending scope digest; revision alone
                    # cannot distinguish pending proposal from a later one.
                    scope = row["pending_scope"]
                    if row["active_scope"] is not None:
                        require(normalized_resources(row["active_scope"]["resources"]) <= normalized_resources(scope["resources"]), "Expansion cannot release reserved resources")
                    require(body.get("evidence") == hashlib.sha256(canonical(scope).encode()).hexdigest(), "Pending scope digest mismatch")
                    rows = conn.execute("SELECT id,active_scope,state FROM zmirs_tasks WHERE id<>%s AND active_scope IS NOT NULL AND state NOT IN ('CLOSED','CANCELLED')",(taskid,)).fetchall()
                    peers = [dict(taskId=x["id"],state=x["state"],resources=x["active_scope"]["resources"]) for x in rows]
                    require(not check_collisions(dict(taskId=taskid,resources=scope["resources"]),peers), "Resource collision requires coordination")
                    rev += 1
                    state = "RESERVED"
                    # Hold resources while awaiting owner claim; start the lease on claim.
                    conn.execute("UPDATE zmirs_tasks SET revision=%s,active_scope=%s,pending_scope=NULL,state=%s,fence=NULL,lease_until=NULL WHERE id=%s",(rev,Jsonb(scope),state,taskid))
                elif action == "claim":
                    require(owner and (live or unclaimed) and body.get("evidence") == hashlib.sha256(canonical(row["active_scope"]).encode()).hexdigest(), "Current owner and approved scope digest required")
                    # Token returned only to owner. Rotate on claim.
                    rev += 1
                    fence = secrets.token_hex(32)
                    conn.execute("UPDATE zmirs_tasks SET revision=%s,fence=%s,lease_until=clock_timestamp()+%s*interval '1 second' WHERE id=%s",(rev,fence,self.lease_seconds,taskid))
                elif action == "reclaim":
                    require(owner and state == "RESERVED" and row["lease_until"] is not None and row["live"] is False and has_fence and row["pending_scope"] is None, "Expired owner reservation and previous fence required")
                    evidence = body.get("evidence")
                    require(isinstance(evidence,dict) and set(evidence)=={"scopeDigest","reason"} and evidence["scopeDigest"]==hashlib.sha256(canonical(row["active_scope"]).encode()).hexdigest() and nonblank(evidence["reason"]) and len(evidence["reason"])<=500, "Owner reconciliation evidence required")
                    rev += 1
                    fence = secrets.token_hex(32)
                    conn.execute("UPDATE zmirs_tasks SET revision=%s,fence=%s,lease_until=clock_timestamp()+%s*interval '1 second' WHERE id=%s",(rev,fence,self.lease_seconds,taskid))
                elif action == "heartbeat":
                    require(owner and live and has_fence, "Stale reservation")
                    conn.execute("UPDATE zmirs_tasks SET lease_until=clock_timestamp()+%s*interval '1 second' WHERE id=%s",(self.lease_seconds,taskid))
                elif action == "reject":
                    require(owner and row["pending_scope"] is not None and (state == "PREFLIGHT" or (live and has_fence)) and body.get("evidence") == hashlib.sha256(canonical(row["pending_scope"]).encode()).hexdigest(), "Owner approval of pending-scope rejection required")
                    conn.execute("UPDATE zmirs_tasks SET pending_scope=NULL WHERE id=%s",(taskid,))
                    if state == "PREFLIGHT":
                        state = "CANCELLED"
                        conn.execute("UPDATE zmirs_tasks SET state=%s WHERE id=%s",(state,taskid))
                elif action == "close":
                    require(owner and live and has_fence and row["pending_scope"] is None, "Current owner reservation required for closure")
                    evidence = body.get("evidence")
                    require(isinstance(evidence, dict) and set(evidence) == {"scopeDigest", "disposition", "evidenceReference", "ownerAccepted"}, "Owner closure evidence required")
                    require(evidence["scopeDigest"] == hashlib.sha256(canonical(row["active_scope"]).encode()).hexdigest() and evidence["disposition"] in ("INTEGRATED", "CANCELLED_PRESERVED") and evidence["ownerAccepted"] is True and nonblank(evidence["evidenceReference"]), "Invalid owner closure evidence")
                    rev += 1
                    state = "CLOSED"
                    conn.execute("UPDATE zmirs_tasks SET revision=%s,state=%s,pending_scope=NULL,fence=NULL,lease_until=NULL WHERE id=%s",(rev,state,taskid))
                else:
                    raise Denied("Unsupported operation")
            response = {"status":state,"taskId":taskid,"revision":rev,"authorization":False}
            if action in ("claim", "reclaim"):
                response["fence"] = fence
            if action in ("propose","expand"):
                response["scopeDigest"] = hashlib.sha256(canonical(body["scope"]).encode()).hexdigest()
            if action == "approve":
                response["scopeDigest"] = body["evidence"]
            # Append decision history, preserving approved/rejected scope versions without fences.
            detail = {k:body[k] for k in ("scope","evidence") if k in body}
            if action == "approve":
                detail["approvedScope"] = scope
                detail["approvalAuthority"] = "OWNER"
                detail["independentApproval"] = False
            conn.execute("INSERT INTO zmirs_events(task_id,actor,action,revision,detail) VALUES(%s,%s,%s,%s,%s)",(taskid,actor.id,action,rev,Jsonb(detail)))
            # Do not persist or replay fencing secrets in request receipts.
            stored = {k:v for k,v in response.items() if k != "fence"}
            conn.execute("INSERT INTO zmirs_requests(actor,request_id,digest,response) VALUES(%s,%s,%s,%s)",(actor.id,key,digest,Jsonb(stored)))
            return response


def auth(config, header):
    require(header.startswith("Bearer ") and len(header) <= 4096, "Authentication required")
    digest = hashlib.sha256(header[7:].encode()).hexdigest()
    matches = [p for p in config if hmac.compare_digest(p["tokenSha256"],digest)]
    require(len(matches) == 1, "Authentication required")
    require(identifier(matches[0].get("personId")), "Missing verified person identity")
    roles = matches[0].get("repositoryRoles")
    require(isinstance(roles,dict) and roles and all(k in REPOSITORIES and v in ("developer","reviewer","ci") for k,v in roles.items()), "Repository membership required")
    return Principal(matches[0]["id"],matches[0]["role"],matches[0]["personId"],roles)


def application(registry, principals):
    def handle(env, start):
        status = "200 OK"
        try:
            require(env.get("REQUEST_METHOD") == "POST" and env.get("PATH_INFO") == "/v1/action", "Unsupported request")
            actor = auth(principals, env.get("HTTP_AUTHORIZATION",""))
            n = int(env.get("CONTENT_LENGTH") or 0)
            require(0 < n <= 256*1024, "Invalid request size")
            body = json.loads(env["wsgi.input"].read(n))
            response = registry.action(actor,body)
        except (Denied, InvalidEvidence, ValueError, KeyError, TypeError, AttributeError):
            # Avoid reflecting private data or authentication details.
            status, response = "403 Forbidden", {"status":"BLOCKED","reason":"Invalid, stale, conflicting or unauthorized request"}
        except Exception:
            status, response = "503 Service Unavailable", {"status":"BLOCKED","reason":"Registry unavailable"}
        output = canonical(response).encode()
        start(status,[("Content-Type","application/json"),("Content-Length",str(len(output))),("Cache-Control","no-store")])
        return [output]
    return handle


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=["init","serve"])
    parser.add_argument("--port",type=int,default=8765)
    args = parser.parse_args()
    registry = Registry(os.environ["ZMIRS_REGISTRY_DSN"],int(os.environ["ZMIRS_LEASE_SECONDS"]))
    if args.action == "init":
        registry.initialize()
    else:
        principals = json.loads(Path(os.environ["ZMIRS_PRINCIPALS_FILE"]).read_text(encoding="utf-8"))
        require(isinstance(principals,list) and principals and all(isinstance(p,dict) and set(p)=={"id","role","personId","tokenSha256","repositoryRoles"} and identifier(p["id"]) and identifier(p["personId"]) and p["role"] in ("developer","reviewer","ci") and re.fullmatch(r"[a-f0-9]{64}",p["tokenSha256"]) and isinstance(p["repositoryRoles"],dict) and p["repositoryRoles"] and all(k in REPOSITORIES and v in ("developer","reviewer","ci") for k,v in p["repositoryRoles"].items()) for p in principals),"Invalid principal configuration")
        require(len({p["id"] for p in principals})==len(principals) and len({p["tokenSha256"] for p in principals})==len(principals),"Duplicate principals")
        # Reference only: private reverse proxy/TLS and managed production server required.
        with make_server("127.0.0.1",args.port,application(registry,principals)) as server:
            server.serve_forever()
