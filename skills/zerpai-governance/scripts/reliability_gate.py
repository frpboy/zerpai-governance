#!/usr/bin/env python3
"""Standalone read-only Git checks; no merge, fetch, deployment or DB mutation."""
import argparse
import fnmatch
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
from datetime import datetime, timezone

VERSION = "0.6.0-rc1"
SHA = re.compile(r"^[0-9a-f]{40}$")
DIGEST = re.compile(r"^sha256:[0-9a-f]{64}$")
REMOTE = re.compile(r"^(?:https://github\.com/|git@github\.com:|ssh://git@github\.com/)(ZABNIX/(?:zerpai-new|zerpaiposnew|zabnix-cortex)|frpboy/zerpai-governance)(?:\.git)?$", re.I)
class Blocked(Exception): pass

def require(condition, message):
    if not condition: raise Blocked(message)

def parse_json(raw):
    def unique(pairs):
        result = {}
        for key, val in pairs:
            require(key not in result, f"Duplicate JSON key: {key}")
            result[key] = val
        return result
    return json.loads(raw.decode("utf-8-sig"), object_pairs_hook=unique)

def read_json(path):
    return parse_json(Path(path).read_bytes())

def read_json_snapshot(path):
    raw=Path(path).read_bytes()
    return parse_json(raw), "sha256:"+hashlib.sha256(raw).hexdigest()

def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""): h.update(chunk)
    return "sha256:" + h.hexdigest()

def git(root, *args, allowed=(0,)):
    # Do not inherit ambient Git overrides from an agent's session.
    env = {k:v for k,v in os.environ.items() if not k.startswith(("GIT_","ZMIRS_"))}
    env.update(GIT_OPTIONAL_LOCKS="0", GIT_NO_REPLACE_OBJECTS="1", GIT_TERMINAL_PROMPT="0")
    proc = subprocess.run(["git", "-C", str(root), *args], env=env,
                          stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=120)
    require(proc.returncode in allowed, f"Git {args[0]} failed ({proc.returncode})")
    return proc.stdout

def gtext(root, *args): return git(root,*args).decode("utf-8", errors="strict").strip()
def paths(root, *args): return set(git(root,*args).decode("utf-8", errors="strict").rstrip("\0").split("\0")) - {""}
def commit(root, value):
    require(isinstance(value,str) and SHA.fullmatch(value), "Expected full 40-character commit SHA")
    require(gtext(root,"rev-parse",value+"^{commit}")==value, "Commit unavailable or not a commit")
    return value

def repo_identity(root):
    root = Path(gtext(root,"rev-parse","--show-toplevel")).resolve()
    remote = gtext(root,"config","--get","remote.origin.url")
    match = REMOTE.fullmatch(remote)
    require(match, "Unauthorized repository origin")
    require(gtext(root,"rev-parse","--is-shallow-repository")=="false", "Full Git history required")
    identity=match.group(1).lower()
    return root, ("ZABNIX/ZABNIX-Cortex" if identity=="zabnix/zabnix-cortex" else "ZABNIX/"+identity.split("/",1)[1] if identity.startswith("zabnix/") else identity)

def clean(root, candidate):
    require(gtext(root,"rev-parse","HEAD")==candidate, "Checkout is not the candidate SHA")
    require(not git(root,"status","--porcelain=v1","-z","--untracked-files=all"), "Candidate checkout is dirty")

def changed(root,a,b): return paths(root,"diff","--no-renames","--name-only","-z",a,b,"--")
def deleted(root,a,b): return paths(root,"diff","--no-renames","--diff-filter=D","--name-only","-z",a,b,"--")
def matches(path, patterns): return any(fnmatch.fnmatchcase(path,p) for p in patterns)
def strings(value, label, nonempty=False):
    require(isinstance(value,list) and (value or not nonempty) and all(isinstance(x,str) and x for x in value), f"Invalid {label}")
    require(len(set(value))==len(value),f"Duplicate {label}")
    return value

def candidate_check(root, base, head, candidate, policy, approval=None):
    root, identity = repo_identity(root)
    base,head,candidate = (commit(root,x) for x in (base,head,candidate))
    clean(root,candidate)
    require(policy.get("schemaVersion")==1 and policy.get("repository")==identity,"Policy repository/schema mismatch")
    require(base!=head, "Base and head are identical")
    # Exact single-PR merge commit; no squash/rebase/merge-group inference.
    require(gtext(root,"show","-s","--format=%P",candidate).split()==[base,head], "Candidate must have exact ordered base/head parents")
    merge_bases = gtext(root,"merge-base","--all",base,head).splitlines()
    require(len(merge_bases)==1,"Ambiguous common ancestor")
    common=merge_bases[0]
    # --write-tree writes Git objects only, not working tree/index/refs.
    # Run on a disposable candidate checkout. A conflicted merge is rejected.
    automatic=gtext(root,"merge-tree","--write-tree",base,head).splitlines()[0]
    actual=gtext(root,"rev-parse",candidate+"^{tree}")
    require(automatic==actual,"Candidate tree differs from automatic merge; owner reconciliation and new candidate required")
    pr=changed(root,base,candidate)
    overlap=changed(root,common,base)&changed(root,common,head)
    protections=strings(policy.get("protectedPaths"),"protectedPaths",True)
    testpaths=strings(policy.get("testPaths"),"testPaths",True)
    impacted=sorted(pr)
    # Conservative review signals: test changes, deletes, shared/protected paths and overlap.
    review={p for p in pr if matches(p,protections+testpaths)} | deleted(root,base,candidate) | overlap
    if review:
        require(isinstance(approval,dict) and approval.get("candidate")==candidate and approval.get("base")==base and approval.get("head")==head and approval.get("repository")==identity,"Protected/overlapping/deleted paths require trusted candidate-bound review: "+", ".join(sorted(review)))
        approved=set(strings(approval.get("reviewedPaths"),"reviewedPaths"))
        require(review<=approved,"Review does not cover every flagged path")
        require(isinstance(approval.get("reviewReference"),str) and approval["reviewReference"].strip(),"Missing review reference")
    suites=policy.get("suites")
    require(isinstance(suites,dict) and suites,"No suite policy")
    required=set(strings(policy.get("alwaysSuites"),"alwaysSuites",True))
    rules=policy.get("impactRules")
    require(isinstance(rules,list) and rules,"No impact rules")
    covered=set()
    for rule in rules:
        patterns=strings(rule.get("paths"),"impact paths",True)
        ids=strings(rule.get("suites"),"impact suites",True)
        hit={p for p in pr if matches(p,patterns)}
        if hit: required.update(ids); covered.update(hit)
    require(pr<=covered,"Unclassified changed paths: "+", ".join(sorted(pr-covered)))
    for sid in required:
        suite=suites.get(sid)
        require(isinstance(suite,dict),f"Undefined required suite: {sid}")
        argv=suite.get("argv")
        require(isinstance(argv,list) and argv and all(isinstance(a,str) and a for a in argv),f"Invalid {sid} argv")
        require("--list" not in argv and "--listTests" not in argv,f"Discovery is not execution: {sid}")
        if "playwrightMinimumTests" in suite:
            require(type(suite["playwrightMinimumTests"]) is int and suite["playwrightMinimumTests"]>0,f"Invalid browser minimum: {sid}")
        require(isinstance(suite.get("cwd"),str),f"Invalid suite cwd: {sid}")
        require(type(suite.get("timeoutSeconds")) is int and 0<suite["timeoutSeconds"]<=3600,f"Invalid timeout: {sid}")
    return {"repository":identity,"base":base,"head":head,"candidate":candidate,"tree":actual,"changedPaths":impacted,"reviewPaths":sorted(review),"requiredSuites":sorted(required),"suiteMinimums":{sid:suites[sid].get("playwrightMinimumTests",1) for sid in sorted(required)}}

PRIVILEGED_ENV = frozenset(("ZMIRS_ATTESTATION_KEY_HEX", "ZMIRS_TRUSTED_GITHUB_TOKEN",
                           "ZMIRS_REGISTRY_TOKEN", "ZMIRS_REGISTRY_DSN", "ZMIRS_CLOSURE_KEY_HEX", "CORTEX_TOKEN"))

def require_unprivileged_suite_environment():
    require(not any(k.upper() in PRIVILEGED_ENV for k in os.environ),
            "Privileged credentials must not be present during candidate execution")

def run_suites(root, policy, result):
    require_unprivileged_suite_environment()
    root=Path(root).resolve(); records=[]
    for sid in result["requiredSuites"]:
        clean(root,result["candidate"])
        suite=policy["suites"][sid]; cwd=(root/suite["cwd"]).resolve()
        require(cwd.is_relative_to(root) and cwd.is_dir(),f"Invalid suite directory: {sid}")
        print(f"Running {sid}",flush=True)
        with tempfile.TemporaryDirectory(prefix="zerpai-suite-") as tmp:
            require_unprivileged_suite_environment()
            env={k:v for k,v in os.environ.items() if not k.upper().startswith(("ZMIRS_", "CORTEX_"))}; report=Path(tmp)/"playwright.json"
            browser="playwrightMinimumTests" in suite
            if browser:
                require(env.get("PLAYWRIGHT_BASE_URL"),"Isolated candidate browser target is required")
                env["PLAYWRIGHT_JSON_OUTPUT_FILE"]=str(report)
            try:
                code=subprocess.run(suite["argv"],cwd=cwd,env=env,timeout=suite["timeoutSeconds"],shell=False).returncode
            except (OSError,subprocess.TimeoutExpired) as exc: raise Blocked(f"Suite unavailable/timed out: {sid}: {type(exc).__name__}") from exc
            require(code==0,f"Suite failed: {sid} ({code})")
            record={"id":sid,"exitCode":code}
            if browser:
                stats=read_json(report).get("stats",{})
                require(all(type(stats.get(k)) is int and stats[k]>=0 for k in ("expected","unexpected","flaky","skipped")),"Incomplete Playwright statistics")
                require(stats["expected"]>=suite["playwrightMinimumTests"] and not any(stats[k] for k in ("unexpected","flaky","skipped")),"Browser tests missing, skipped, flaky or failing")
                record["browserStats"]=stats
            records.append(record)
        clean(root,result["candidate"])
    return records

def evidence_file(root, path, data):
    output=Path(path).resolve()
    require(not output.is_relative_to(Path(root).resolve()),"Evidence must be outside application checkout")
    # Exclusive create, never overwrite an existing evidence record.
    output.parent.mkdir(parents=True,exist_ok=True)
    with output.open("x",encoding="utf-8") as f: json.dump(data,f,indent=2); f.write("\n")

def external(root,path):
    p=Path(path).resolve()
    require(not p.is_relative_to(Path(root).resolve()),"Policy/review evidence must be outside candidate checkout")
    return p

def release_manifest(m):
    require(m.get("schemaVersion")==1,"Invalid release schema")
    require(m.get("repository") in ("ZABNIX/zerpai-new","ZABNIX/zerpaiposnew"),"Invalid release repository")
    require(isinstance(m.get("commit"),str) and SHA.fullmatch(m["commit"]),"Invalid release commit")
    require(isinstance(m.get("releaseId"),str) and re.fullmatch(r"[A-Za-z0-9._-]{1,100}",m["releaseId"]),"Invalid release ID")
    for key in ("frontendBundleDigest","backendImageDigest","governancePolicyDigest"):
        require(isinstance(m.get(key),str) and DIGEST.fullmatch(m[key]),f"Invalid {key}")
    migrations=m.get("migrations")
    require(isinstance(migrations,list),"Migration manifest is required (empty list allowed)")
    ids=[]
    for item in migrations:
        require(isinstance(item,dict) and isinstance(item.get("id"),str) and re.fullmatch(r"[A-Za-z0-9_.-]+",item["id"]),"Invalid migration ID")
        require(isinstance(item.get("digest"),str) and DIGEST.fullmatch(item["digest"]),"Invalid migration digest")
        ids.append(item["id"])
    require(ids==sorted(set(ids)),"Migration IDs must be unique and sorted")
    return {k:m[k] for k in ("schemaVersion","repository","commit","releaseId","frontendBundleDigest","backendImageDigest","governancePolicyDigest","migrations")}

def release_check(staging, requested, frontend, actual_backend_digest, ledger, migration_dir):
    require(staging.get("environment")=="staging" and staging.get("certification")=="PASS","Staging not certified")
    require(requested.get("environment")=="production","Requested environment is not production")
    expected=release_manifest(staging); actual=release_manifest(requested)
    require(expected==actual,"Requested release differs from certified staging identity")
    require(sha256(frontend)==expected["frontendBundleDigest"],"Frontend bundle digest mismatch")
    require(actual_backend_digest==expected["backendImageDigest"],"Backend image digest mismatch")
    require(isinstance(ledger,dict),"Invalid applied migration ledger")
    declared={x["id"]:x["digest"] for x in expected["migrations"]}
    require(all(k in declared and declared[k]==v for k,v in ledger.items()),"Applied migration missing or checksum changed")
    migration_dir=Path(migration_dir).resolve()
    require(migration_dir.is_dir(),"Migration archive directory unavailable")
    require({p.name for p in migration_dir.iterdir()}=={k+".sql" for k in declared},"Migration archive differs from declared files")
    for k,v in declared.items():
        f=migration_dir/(k+".sql")
        require(f.is_file() and not f.is_symlink() and sha256(f)==v,f"Migration content mismatch: {k}")
    applied=list(k for k in declared if k in ledger)
    require(applied==list(declared)[:len(applied)],"Applied migration history is not a prefix")
    return {"releaseId":expected["releaseId"],"commit":expected["commit"],"pendingMigrations":[x for x in expected["migrations"] if x["id"] not in ledger],"status":"IDENTITY_MATCH_ONLY"}

def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__); sub=parser.add_subparsers(dest="cmd",required=True)
    c=sub.add_parser("candidate")
    for key in ("repo","base","head","candidate","policy"): c.add_argument("--"+key,required=True)
    c.add_argument("--approval"); c.add_argument("--run-suites",action="store_true"); c.add_argument("--evidence")
    c.add_argument("--zmirs-bundle"); c.add_argument("--zmirs-registry")
    c.add_argument("--trusted-config"); c.add_argument("--trusted-attestation"); c.add_argument("--trusted-binding")
    r=sub.add_parser("release")
    for key in ("staging","requested","frontend","backend-digest","applied-ledger","migration-dir"): r.add_argument("--"+key,required=True)
    args=parser.parse_args(argv)
    try:
        if args.cmd=="candidate":
            trusted=bool(args.trusted_config or args.trusted_attestation or args.trusted_binding)
            require(not trusted or (args.trusted_config and args.trusted_attestation and args.trusted_binding and args.zmirs_bundle and args.zmirs_registry and not args.run_suites),"Trusted evidence requires all external inputs and no candidate suite execution")
            if args.run_suites: require_unprivileged_suite_environment()
            root,_=repo_identity(args.repo)
            policy,policy_digest=read_json_snapshot(external(root,args.policy))
            approval=read_json(external(root,args.approval)) if args.approval else None
            require(not args.run_suites or args.evidence,"Executed suites require an external evidence output")
            if args.evidence:
                out=external(root,args.evidence); require(not out.exists(),"Evidence path already exists")
            result=candidate_check(root,args.base,args.head,args.candidate,policy,approval)
            result.update(version=VERSION,policyDigest=policy_digest,timestamp=datetime.now(timezone.utc).isoformat(),status="STRUCTURAL_PASS_NOT_TESTED")
            require(bool(args.zmirs_bundle)==bool(args.zmirs_registry),"Both ZMIRS shadow inputs are required")
            if args.zmirs_bundle:
                from zmirs_checks import validate_candidate
                bundle=read_json(external(root,args.zmirs_bundle))
                registry,registry_digest=read_json_snapshot(external(root,args.zmirs_registry))
                result["zmirs"]=validate_candidate(root,result,policy_digest,bundle,registry,git)
            if args.run_suites:
                result["executedSuites"]=run_suites(root,policy,result)
                result["status"]="CONFIGURED_SUITES_PASS"
            if args.zmirs_bundle:
                result["status"]="ZMIRS_SHADOW_NOT_CERTIFIED"
            if trusted:
                from registry_client import request
                binding=read_json(external(root,args.trusted_binding))
                task=bundle["task"]
                def current_reservation():
                    live=request(binding)
                    require(task["taskId"]==binding["taskId"] and task["scopeRevision"]==str(binding["revision"]) and task["reservationToken"]==binding["fence"] and live["owner"]==task["owner"],"Current task reservation does not match candidate")
                    require(all(task.get(k)==v for k,v in live["scope"].items()),"Candidate scope differs from live approved scope")
                current_reservation()
                from trusted_candidate import verify, GitHub
                result["trustedEvidence"]=verify(root,result,policy_digest,registry_digest,registry,bundle,
                    read_json(external(root,args.trusted_config)),read_json(external(root,args.trusted_attestation)),
                    bytes.fromhex(os.environ["ZMIRS_ATTESTATION_KEY_HEX"]),GitHub(os.environ["ZMIRS_TRUSTED_GITHUB_TOKEN"]),git)
                current_reservation()
                result["status"]="TRUSTED_EVIDENCE_MATCH_NOT_MERGE_AUTHORIZATION"
            if args.evidence: evidence_file(root,args.evidence,result)
        else:
            result=release_check(read_json(args.staging),read_json(args.requested),args.frontend,args.backend_digest,read_json(args.applied_ledger),args.migration_dir)
        print(json.dumps(result,indent=2)); return 0
    except (Blocked,OSError,ValueError,KeyError,TypeError,AttributeError,IndexError,subprocess.SubprocessError) as exc:
        print(json.dumps({"status":"BLOCKED","reason":str(exc)}),file=sys.stderr); return 1

if __name__=="__main__": sys.exit(main())
