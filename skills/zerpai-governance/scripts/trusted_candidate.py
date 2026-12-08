"""Server-side evidence verifier for the existing reliability candidate guard.

Requires an external, independently controlled trust configuration and signing key.
Never run privileged verification or expose keys inside candidate-controlled jobs.
No merge, deployment or mutation is performed.
"""
import hashlib
import hmac
import json
import os
import re
import urllib.request
from datetime import datetime, timezone
from pathlib import PurePosixPath
from urllib.parse import quote
from zmirs_checks import InvalidEvidence, path_ok


def need(ok,message):
    if not ok:
        raise InvalidEvidence(message)


def digest(data):
    return "sha256:"+hashlib.sha256(data).hexdigest()


def canonical(data):
    return json.dumps(data,sort_keys=True,separators=(",",":"),allow_nan=False).encode()


def iso(value):
    stamp=datetime.fromisoformat(value.replace("Z","+00:00"))
    need(stamp.tzinfo is not None,"Timestamp requires timezone")
    return stamp.astimezone(timezone.utc)


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):
        raise InvalidEvidence("GitHub API redirect refused")


class GitHub:
    """Fixed GitHub API origin; no URL supplied by the candidate is followed."""
    def __init__(self,token):
        need(isinstance(token,str) and bool(token.strip()) and not any(c in token for c in "\r\n"),"Trusted GitHub credential required")
        self.token=token

    def get(self,path):
        need(path.startswith("/repos/") and not path.startswith("//"),"Invalid API path")
        req=urllib.request.Request("https://api.github.com"+path,headers={"Authorization":"Bearer "+self.token,"Accept":"application/vnd.github+json","X-GitHub-Api-Version":"2022-11-28"})
        with urllib.request.build_opener(NoRedirect()).open(req,timeout=15) as response:
            raw=response.read(8*1024*1024+1)
        need(len(raw)<=8*1024*1024,"Oversized GitHub response")
        return json.loads(raw)


def verify(root,result,policy_digest,registry_digest,registry,bundle,config,envelope,key,github,git,now=None):
    """Return evidence match only; the trusted service must still enforce eligibility.
    HMAC protects attestation integrity only if its key never leaves trusted infrastructure.
    """
    need(isinstance(key,bytes) and len(key)>=32,"Trusted attestation key missing/too short")
    need(config.get("schemaVersion")==1 and config.get("repository")==result["repository"],"Trust config repository mismatch")
    need(envelope.get("schemaVersion")==1 and isinstance(envelope.get("payload"),dict),"Invalid attestation envelope")
    signed=envelope["payload"]
    expected_sig=hmac.new(key,canonical(signed),hashlib.sha256).hexdigest()
    need(isinstance(envelope.get("hmacSha256"),str) and hmac.compare_digest(expected_sig,envelope["hmacSha256"]),"Attestation signature mismatch")
    task=bundle["task"]
    expected={k:result[k] for k in ("repository","base","head","candidate","tree")}
    expected.update(policyDigest=policy_digest,registryDigest=registry_digest,registryRevision=registry["revision"],scopeDigest=digest(canonical(task)),taskId=task["taskId"],scopeRevision=task["scopeRevision"])
    need(all(signed.get(k)==v for k,v in expected.items()),"Stale or mismatched signed candidate evidence")
    need(signed.get("status")=="PASS","Trusted attestation is not PASS")
    clock=now or datetime.now(timezone.utc)
    age=(clock-iso(signed["generatedAt"])).total_seconds()
    limit=config.get("maxAgeSeconds")
    need(type(limit) is int and 0<limit<=86400 and 0<=age<=limit,"Attestation expired or future dated")
    number=signed.get("prNumber")
    run_id=signed.get("runId")
    need(type(number) is int and number>0 and type(run_id) is int and run_id>0,"Invalid PR or CI run ID")
    repo=result["repository"]
    need(re.fullmatch(r"(?:ZABNIX/(?:zerpai-new|zerpaiposnew|zabnix-cortex)|frpboy/zerpai-governance)",repo,re.I),"Unapproved repository")
    api="/repos/"+repo
    pr=github.get(api+"/pulls/"+str(number))
    base_ref=config.get("targetBranch")
    need(isinstance(base_ref,str) and base_ref and not base_ref.startswith("refs/"),"Invalid target branch")
    need(pr.get("state")=="open" and pr.get("draft") is False and pr.get("number")==number,"PR not currently open for review")
    need(pr["base"]["repo"]["full_name"].casefold()==repo.casefold() and pr["base"]["ref"]==base_ref and pr["base"]["sha"]==result["base"],"Live PR base changed")
    need(pr["head"]["repo"]["full_name"].casefold()==repo.casefold() and pr["head"]["sha"]==result["head"],"Live PR head changed")
    need(pr.get("merge_commit_sha")==result["candidate"],"Live GitHub candidate differs")
    canonical_ref=github.get(api+"/git/ref/heads/"+quote(base_ref,safe="/"))
    need(canonical_ref["object"]["sha"]==result["base"],"Canonical target moved")
    run=github.get(api+"/actions/runs/"+str(run_id))
    need(run.get("id")==run_id and run.get("workflow_id")==config.get("workflowId") and run.get("path","").split("@",1)[0]==config.get("workflowPath"),"Unapproved workflow identity")
    need(run.get("status")=="completed" and run.get("conclusion")=="success" and run.get("head_sha")==result["candidate"],"CI run did not succeed on current revision")
    need(run.get("event")=="pull_request","Unexpected CI event")
    links=run.get("pull_requests")
    need(isinstance(links,list) and any(x.get("number")==number and x.get("base",{}).get("sha")==result["base"] and x.get("head",{}).get("sha")==result["head"] for x in links),"CI run not bound to current PR")
    workflow_path=config.get("workflowPath")
    need(path_ok(workflow_path) and workflow_path.startswith(".github/workflows/"),"Invalid trusted workflow path")
    workflow_digest=digest(git(root,"show",result["candidate"]+":"+workflow_path))
    need(workflow_digest==config.get("workflowDigest") and signed.get("workflowDigest")==workflow_digest,"Trusted workflow definition changed")
    need(run["repository"]["full_name"].casefold()==repo.casefold(),"CI repository mismatch")
    need(iso(run["updated_at"])<=iso(signed["generatedAt"]),"Attestation predates completed CI")
    # Required named tests are independently supplied by the pinned registry plus task.
    required=set(result["zmirs"]["namedTests"])
    definitions=config.get("testDefinitions")
    need(isinstance(definitions,dict) and required and required<=set(definitions),"Missing trusted named test definitions")
    tests=signed.get("tests")
    need(isinstance(tests,dict) and required<=set(tests),"Missing signed named-test results")
    for name in sorted(required):
        definition=definitions[name]
        path=definition["path"]
        need(path_ok(path),"Invalid trusted test path")
        actual=digest(git(root,"show",result["candidate"]+":"+path))
        need(actual==definition["digest"],"Trusted test definition changed: "+name)
        row=tests[name]
        need(row.get("definitionDigest")==actual and row.get("status")=="PASS" and row.get("skipped") is False and row.get("flaky") is False and isinstance(row.get("outputReference"),str) and bool(row["outputReference"].strip()) and type(row.get("assertions")) is int and row["assertions"]>0,"Invalid signed named-test result: "+name)
    suites=signed.get("suites")
    need(isinstance(suites,dict) and set(result["requiredSuites"])<=set(suites),"Required suites missing from attestation")
    minimums=result.get("suiteMinimums")
    need(isinstance(minimums,dict) and set(minimums)==set(result["requiredSuites"]) and all(type(n) is int and n>0 for n in minimums.values()),"Invalid or missing trusted suite minimums")
    for name in result["requiredSuites"]:
        row=suites[name]
        need(row.get("exitCode")==0 and type(row.get("executed")) is int and row["executed"]>=minimums[name] and all(type(row.get(x)) is int and row[x]==0 for x in ("failed","skipped","flaky")),"Failed or incomplete suite: "+name)
    # Owner acceptance is an authenticated GitHub comment bound to the exact candidate.
    owner_id=config.get("ownerUserId")
    need(type(owner_id) is int and owner_id>0,"Invalid trusted owner identity")
    acceptance=signed.get("ownerAcceptance")
    need(acceptance=={"userId":owner_id,"accepted":True},"Signed owner acceptance missing")
    comments=github.get(api+"/issues/"+str(number)+"/comments?per_page=100")
    need(isinstance(comments,list) and len(comments)<100,"Owner acceptance pagination requires verification")
    marker="ZMIRS-OWNER-ACCEPT base="+result["base"]+" head="+result["head"]+" candidate="+result["candidate"]+" tree="+result["tree"]
    need(any((row.get("user") or {}).get("id")==owner_id and (row.get("user") or {}).get("type")=="User" and marker in (row.get("body") or "").splitlines() for row in comments),"Authenticated owner acceptance missing")
    return {"status":"TRUSTED_EVIDENCE_MATCH_NOT_MERGE_AUTHORIZATION","prNumber":number,"runId":run_id,"candidate":result["candidate"],"tree":result["tree"],"namedTests":sorted(required),"mergeAuthorized":False,"releaseAuthorized":False}
