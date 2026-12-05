"""Inspect preservation and prepare a task worktree without switching a developer's checkout.

Local evidence is private and is not reservation, restore certification, or merge authority.
"""
import argparse
import hashlib
import json
import os
import re
import sys
from pathlib import Path
from datetime import datetime, timezone

from reliability_gate import Blocked, require, git, gtext, paths, repo_identity, commit, evidence_file
from zmirs_checks import path_ok

TASK_BRANCH = re.compile(r"^task/[A-Za-z0-9][A-Za-z0-9._-]{0,95}$")


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def file_identity(root, relative):
    require(path_ok(relative), "Unsupported path in preservation inventory")
    target=root/relative
    require(not any(p.is_symlink() for p in target.parents if p!=root and p.is_relative_to(root)),
            "Symlink parent requires explicit preservation review")
    if target.is_symlink():
        return {"kind":"symlink","digest":digest(os.fsencode(os.readlink(target)))}
    if not target.exists():
        return {"kind":"absent"}
    require(target.is_file(),"Submodule or nonregular path requires separate preservation review")
    h=hashlib.sha256()
    with target.open("rb") as f:
        for block in iter(lambda:f.read(1024*1024),b""):h.update(block)
    return {"kind":"file","size":target.stat().st_size,"digest":h.hexdigest()}


def local_snapshot(root, protected=()):
    root, identity=repo_identity(root)
    head=gtext(root,"rev-parse","HEAD")
    branch=gtext(root,"branch","--show-current")
    staged=git(root,"diff","--cached","--no-ext-diff","--no-textconv","--binary","HEAD","--")
    unstaged=git(root,"diff","--no-ext-diff","--no-textconv","--binary","--")
    touched=paths(root,"diff","--cached","--no-renames","--name-only","-z","HEAD","--")
    touched|=paths(root,"diff","--no-renames","--name-only","-z","--")
    touched|=paths(root,"ls-files","--others","--exclude-standard","-z")
    require(all(path_ok(p) for p in protected),"Invalid protected preservation path")
    ignored=paths(root,"ls-files","--others","--ignored","--exclude-standard","-z")
    # Hash only explicitly selected ignored files, not all local dependencies or secrets.
    selected=touched|set(protected)
    contents={p:file_identity(root,p) for p in sorted(selected)}
    refs={}
    for line in gtext(root,"for-each-ref","--format=%(refname) %(objectname)","refs/heads","refs/remotes","refs/tags").splitlines():
        name,sha=line.split(" ",1)
        refs[name]=sha
    worktree={"repository":identity,"head":head,"branch":branch,
              "indexDigest":digest(git(root,"ls-files","--stage","-z")),
              "stagedPatchDigest":digest(staged),"unstagedPatchDigest":digest(unstaged),
              "statusDigest":digest(git(root,"status","--porcelain=v1","-z","--untracked-files=all")),
              "files":contents,"ignoredPaths":sorted(ignored),
              "protectedPaths":sorted(set(protected))}
    fingerprint=digest(json.dumps(worktree,sort_keys=True,separators=(",",":")).encode())
    return {"schemaVersion":1,"state":worktree,"fingerprint":fingerprint,
            "refs":refs,"worktreeInventory":gtext(root,"worktree","list","--porcelain"),
            "timestamp":datetime.now(timezone.utc).isoformat(),"status":"PRESERVATION_INVENTORY_ONLY"}


def canonical_main(root):
    # Restrict to the verified origin and exact main ref. No fetch or ref changes.
    _,identity=repo_identity(root)
    line=gtext(root,"ls-remote","--exit-code","origin","refs/heads/main").splitlines()
    require(len(line)==1,"Canonical main is missing or ambiguous")
    sha,ref=line[0].split()
    require(ref=="refs/heads/main","Unexpected remote response")
    return commit(root,sha)


def prepare(root, destination, branch, base, protected=(), resolve=canonical_main):
    root,identity=repo_identity(root)
    require(isinstance(branch,str) and TASK_BRANCH.fullmatch(branch),"Use task/<unique-task-id>")
    gtext(root,"check-ref-format","--branch",branch)
    destination=Path(destination).resolve()
    require(not destination.exists(),"Destination already exists")
    require(destination.parent.is_dir(),"Destination parent must already exist")
    require(not destination.is_relative_to(root) and not root.is_relative_to(destination),
            "Use a separate sibling workspace")
    base=commit(root,base)
    before=local_snapshot(root,protected)
    require("refs/heads/"+branch not in before["refs"],"Task branch already exists")
    require(resolve(root)==base,"Canonical main moved; verify a new baseline")
    # No force, no shared branch switch, no reset or stash. Existing hooks are preserved.
    git(root,"worktree","add","-b",branch,str(destination),base)
    after=local_snapshot(root,protected)
    require(before["fingerprint"]==after["fingerprint"],"Original checkout changed; preserve all work and investigate")
    require(all(after["refs"].get(k)==v for k,v in before["refs"].items()),
            "Existing ref changed; preserve all work and investigate")
    require(after["refs"].get("refs/heads/"+branch)==base,"Task branch is not at the baseline")
    require(gtext(destination,"rev-parse","HEAD")==base and gtext(destination,"branch","--show-current")==branch,
            "Unexpected new checkout identity")
    require(not git(destination,"status","--porcelain=v1","-z","--untracked-files=all"),
            "New checkout is dirty; preserve it and investigate")
    require(resolve(root)==base,"Canonical main moved during setup; preserve checkout, re-evaluate task")
    return {"schemaVersion":1,"repository":identity,"base":base,"branch":branch,
            "destination":str(destination),"before":before,"after":after,
            "status":"ISOLATED_TASK_WORKTREE_CREATED_NOT_RESERVED","writeAuthorized":False}


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action",choices=["inventory","prepare"])
    parser.add_argument("--repo",required=True)
    parser.add_argument("--evidence",required=True)
    parser.add_argument("--protected-path",action="append",default=[])
    parser.add_argument("--destination")
    parser.add_argument("--branch")
    parser.add_argument("--base")
    parser.add_argument("--confirm-create",action="store_true")
    args=parser.parse_args(argv)
    try:
        root,_=repo_identity(args.repo)
        out=Path(args.evidence).resolve()
        require(not out.is_relative_to(root) and not out.exists(),"Use a new private evidence path outside repository")
        require(out.parent.is_dir(),"Evidence parent must exist")
        if args.action=="prepare":
            require(args.confirm_create and args.destination and args.branch and args.base,
                    "Explicit checkout creation confirmation, destination, branch and base required")
            dest=Path(args.destination).resolve()
            require(not out.is_relative_to(dest),"Evidence must be outside the new worktree")
            result=prepare(root,dest,args.branch,args.base,args.protected_path)
        else:
            result=local_snapshot(root,args.protected_path)
        evidence_file(root,out,result)
        print(json.dumps({"status":result["status"],"evidence":str(out),"writeAuthorized":False}))
        return 0
    except (Blocked,OSError,ValueError,KeyError) as exc:
        print(json.dumps({"status":"BLOCKED","reason":str(exc),"cleanupPerformed":False}),file=sys.stderr)
        return 1


if __name__=="__main__":sys.exit(main())
