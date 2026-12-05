"""Live ATCP reservation checks integrated with the existing local scope validator.
Local checks are post-diff/advisory prevention, not a trusted host mediator.
"""
import argparse
import hashlib
import json
import os
import re
import subprocess
import ssl
import sys
import urllib.request
import uuid
from pathlib import Path
from urllib.parse import urlsplit
from zmirs_checks import measure_changes, path_ok, InvalidEvidence, check_exclusions
from reliability_gate import git, gtext, read_json

POLICIES = {
    "AIDP-001":"AI_FIRST_DEVELOPMENT_POLICY.md",
    "ATCP-001":"ATCP-001_TASK_COORDINATION_AND_PREFLIGHT.md",
    "BPP-001":"BPP-001_BUSINESS_BEHAVIOUR_PRESERVATION_POLICY.md",
    "IVP-001":"IVP-001_INDEPENDENT_VERIFICATION_POLICY.md",
    "MSP-001":"MANDATORY_MERGE_SAFETY_POLICY.md",
    "PCMP-001":"PCMP-001_SHARED_CONTEXT_AND_POLICY_LOADING.md",
    "SMCP-001/002":"STRICT_MINIMAL_CHANGE_POLICY.md",
    "TECP-001":"TASK_EXECUTION_COMPLETION_POLICY.md",
    "ERP-REL-001":"ENGINEERING_RELIABILITY_POLICY.md",
    "LCCP-001":"LEANCTX_COMPATIBILITY_POLICY.md",
}
REMOTE = re.compile(r"^(?:https://github\.com/|git@github\.com:|ssh://git@github\.com/)(ZABNIX/(?:zerpai-new|zerpaiposnew|zabnix-cortex)|frpboy/zerpai-governance)(?:\.git)?$",re.I)


def require(ok,message):
    if not ok:
        raise InvalidEvidence(message)


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):
        raise InvalidEvidence("Registry redirect refused")


def registry_call(body):
    endpoint_url=os.environ.get("ZMIRS_REGISTRY_URL")
    require(isinstance(endpoint_url,str),"Registry endpoint required")
    endpoint=urlsplit(endpoint_url)
    require(endpoint.scheme=="https" and endpoint.hostname and not endpoint.username and not endpoint.password and not endpoint.query and not endpoint.fragment and endpoint.path=="/v1/action","Private HTTPS registry endpoint required")
    token=os.environ.get("ZMIRS_REGISTRY_TOKEN")
    require(token and "\n" not in token and "\r" not in token,"Registry credential missing")
    req=urllib.request.Request(endpoint_url,data=json.dumps(body).encode(),headers={"Authorization":"Bearer "+token,"Content-Type":"application/json"},method="POST")
    try:
        tls=ssl.create_default_context(cafile=os.environ.get("ZMIRS_REGISTRY_CA_FILE"))
        with urllib.request.build_opener(urllib.request.ProxyHandler({}),NoRedirect(),urllib.request.HTTPSHandler(context=tls)).open(req,timeout=15) as response:
            payload=response.read(2*1024*1024+1)
        require(len(payload)<=2*1024*1024,"Oversized registry response")
        data=json.loads(payload)
        require(isinstance(data,dict),"Invalid registry response")
        return data
    except (OSError,ValueError) as exc:
        raise InvalidEvidence("Registry unavailable or reservation denied") from exc


def request(binding,action="check"):
    require(isinstance(binding,dict) and set(binding)=={"taskId","revision","fence","url"}, "Invalid reservation binding")
    require(os.environ.get("ZMIRS_REGISTRY_URL") == binding["url"], "Registry endpoint does not match independently configured authority")
    require(action=="check","Use the explicit operator for registry mutations")
    require(type(binding["revision"]) is int and binding["revision"]>0 and isinstance(binding["fence"],str) and bool(re.fullmatch(r"[a-f0-9]{64}",binding["fence"])),"Invalid fencing binding")
    body=dict(action=action,taskId=binding["taskId"],revision=binding["revision"],fence=binding["fence"],requestId=uuid.uuid4().hex)
    data=registry_call(body)
    require(data.get("status")=="CURRENT_RESERVATION" and data.get("taskId")==binding["taskId"] and data.get("revision")==binding["revision"],"Stale registry response")
    return data


def outside(root,path):
    candidate=Path(path).resolve(strict=True)
    require(not candidate.is_relative_to(root),"Binding and scope must be outside repository")
    return candidate


def file_paths(root,*args):
    return set(git(root,*args).decode("utf-8","strict").rstrip("\0").split("\0"))-{""}


def inspect_scope(root,scope,binding,response):
    approved=response["scope"]
    remote=REMOTE.fullmatch(gtext(root,"config","--get","remote.origin.url"))
    require(remote and approved["repository"].casefold()==remote.group(1).casefold(),"Repository mismatch")
    head=gtext(root,"rev-parse","HEAD")
    branch=gtext(root,"branch","--show-current")
    base=scope["startingHead"]
    require(scope["taskId"]==binding["taskId"] and base==approved["startingHead"]==approved["base"] and scope["branch"]==branch==approved["branch"],"Task/base/branch mismatch")
    require(scope["baseline"]["status"]=="","Strict registry mode requires an isolated clean starting baseline")
    require(not scope.get("expansions"),"Legacy self-declared expansion is not valid for registry mode")
    paths=approved["paths"]
    require(set(scope["authorizedFiles"])==set(paths),"Local scope differs from registry; reconcile without overwriting baseline")
    require(set(scope["requiredTests"])==set(approved["requiredTests"]),"Required tests differ from registry")
    require(set(scope["explicitExclusions"])==set(approved["exclusions"]),"Exclusions differ from registry")
    require(set(scope["authorizedDeletedFiles"])=={p for p,v in paths.items() if "DELETE" in v["operations"]},"Deletion approval differs from registry")
    # Never mutate a real worktree/index to inspect it.
    require(gtext(root,"merge-base",base,head)==base,"Starting baseline not an ancestor")
    require(not file_paths(root,"diff","--name-only","--diff-filter=U","-z"),"Unmerged paths")
    changed=file_paths(root,"diff","--no-renames","--name-only","-z",base,"--")
    untracked=file_paths(root,"ls-files","--others","--exclude-standard","-z")
    # Check the index separately; staged work that is not in the working tree
    # must not escape authorization. Do not silently certify hidden staged content.
    staged=file_paths(root,"diff","--cached","--no-renames","--name-only","-z","HEAD","--")
    indexed=file_paths(root,"diff","--cached","--no-renames","--name-only","-z",base,"--")
    unstaged=file_paths(root,"diff","--no-renames","--name-only","-z")
    require(not (staged & (unstaged | untracked)),"Divergent index and worktree require reconciliation")
    require(not (indexed & untracked),"Baseline index deletion and untracked recreation require reconciliation")
    require(indexed <= changed,"Staged changes hidden by worktree")
    changed |= untracked
    check_exclusions(changed, approved["exclusions"])
    require(all(path_ok(p) for p in changed|set(paths)),"Unsafe path")
    require(len({p.casefold() for p in changed})==len(changed),"Case-colliding changed paths")
    for p in changed|set(paths):
        path=root/p
        require(not any(q.is_symlink() for q in (path,*path.parents) if q!=root and q.is_relative_to(root)),"Symlink path unsupported")
    ignored=file_paths(root,"ls-files","--others","--ignored","--exclude-standard","-z")
    require(not ignored,"Ignored-file presence requires separate filesystem evidence; blocked")
    # check-ignore also identifies approved paths which have not been created yet.
    for p in paths:
        require(not git(root,"check-ignore","--",p,allowed=(0,1)),"Explicit ignored-file scope requires separate filesystem evidence; blocked")
    def diff_for(path):
        if path in untracked:
            return git(root,"diff","--no-index","--no-ext-diff","--no-textconv","--unified=0","--",os.devnull,str(root/path),allowed=(0,1))
        return git(root,"diff","--no-renames","--no-ext-diff","--no-textconv","--unified=0",base,"--",":(literal)"+path)
    # Hash exactly the bytes measured by the validator, without storing raw patches.
    digest=hashlib.sha256()
    digest.update(head.encode())
    def measured_diff(path):
        raw=diff_for(path)
        digest.update(path.encode()+b"\0"+hashlib.sha256(raw).digest())
        return raw
    measured,signals=measure_changes(sorted(changed),paths,base,approved["budget"],measured_diff)
    policy_dir=Path(__file__).resolve().parents[1]/"policies"
    policy_hashes={k:hashlib.sha256((policy_dir/v).read_bytes()).hexdigest() for k,v in POLICIES.items()}
    policy_hashes["SKILL"]=hashlib.sha256((policy_dir.parent/"SKILL.md").read_bytes()).hexdigest()
    return {"status":"LOCAL_SCOPE_CHECK_NOT_AUTHORIZATION","taskId":scope["taskId"],"scopeRevision":binding["revision"],"repository":approved["repository"],"branch":branch,"head":head,"base":base,"worktreeFingerprint":digest.hexdigest(),"policyDigests":policy_hashes,"requiredTests":approved["requiredTests"],"registryIds":approved["registryIds"],"measured":measured,"whitespaceReviewSignals":signals,"mergeAuthorized":False,"testsExecuted":False}


def inspect_current(root,scope,binding,fetch=request):
    before=fetch(binding)
    result=inspect_scope(root,scope,binding,before)
    after=fetch(binding)
    require(before==after,"Registry reservation changed during scope inspection")
    return result


def read_scope(path, expected_digest=None):
    raw=path.read_bytes()
    if expected_digest is not None:
        require(hashlib.sha256(raw).hexdigest()==expected_digest,"Scope record changed after initialization")
    def unique(pairs):
        result={}
        for k,v in pairs:
            require(k not in result,"Duplicate scope key")
            result[k]=v
        return result
    return json.loads(raw.decode("utf-8-sig"),object_pairs_hook=unique)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo",required=True)
    parser.add_argument("--scope",required=True)
    parser.add_argument("--binding",required=True)
    parser.add_argument("--scope-sha256")
    args=parser.parse_args()
    try:
        root=Path(gtext(args.repo,"rev-parse","--show-toplevel")).resolve()
        scope=read_scope(outside(root,args.scope),args.scope_sha256)
        binding=read_json(outside(root,args.binding))
        result=inspect_current(root,scope,binding)
        print(json.dumps(result))
        return 0
    except Exception as exc:
        # Fail closed without printing credentials, binding contents or source.
        print(json.dumps({"status":"BLOCKED","reason":str(exc) if isinstance(exc,InvalidEvidence) else type(exc).__name__}),file=sys.stderr)
        return 1


if __name__=="__main__":sys.exit(main())
