"""Read-only Cortex engineering-memory adapter. ATCP remains the reservation authority.
No task, session, lease, observation, hook or application writes are performed.
"""
import argparse
import json
import os
import re
import ssl
import sys
import urllib.request
from urllib.parse import urlsplit
from reliability_gate import repo_identity, gtext, REMOTE, Blocked, require

MAX_RESPONSE=2*1024*1024
SECRET=re.compile(r"(?i)(-----BEGIN [A-Z ]*PRIVATE KEY-----|github_pat_|gh[pousr]_|(?:AKIA|ASIA)[A-Z0-9]{16}|(?:password|secret|api[_-]?key|token)\s*[:=]|(?:postgres(?:ql)?|mysql|redis)://)")


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):
        return None


def canonical(remote):
    match=REMOTE.fullmatch(remote)
    require(match is not None,"Unrecognized repository identity")
    return match.group(1).casefold()


class MemoryClient:
    def __init__(self,base,token,cafile=None):
        url=urlsplit(base)
        require(url.scheme=="https" and url.hostname and not url.username and not url.password
                and url.path in ("","/") and not url.query and not url.fragment,
                "Explicit HTTPS Cortex origin required")
        require(isinstance(token,str) and bool(token.strip()) and not any(c in token for c in "\r\n"),
                "Cortex credential required")
        self.base=base.rstrip("/")
        self.token=token
        context=ssl.create_default_context(cafile=cafile)
        self.opener=urllib.request.build_opener(urllib.request.ProxyHandler({}),NoRedirect(),
                                              urllib.request.HTTPSHandler(context=context))

    def call(self,route,payload=None):
        require((route=="/api/v1/repositories" and payload is None) or
                (route=="/api/v1/context/search" and payload is not None),"Unsupported memory route")
        return self.send(route,payload)

    def send(self,route,payload=None):
        req=urllib.request.Request(self.base+route,
            data=json.dumps(payload).encode() if payload is not None else None,
            headers={"Authorization":"Bearer "+self.token,"Content-Type":"application/json"},
            method="POST" if payload is not None else "GET")
        with self.opener.open(req,timeout=15) as response:
            raw=response.read(MAX_RESPONSE+1)
        require(len(raw)<=MAX_RESPONSE,"Cortex response too large")
        return json.loads(raw)


def lookup(root,query,client):
    require(isinstance(query,str) and 0<len(query.strip())<=300 and not SECRET.search(query),
            "Use short sanitized search terms; never include credentials or source")
    root,identity=repo_identity(root)
    head=gtext(root,"rev-parse","HEAD")
    branch=gtext(root,"branch","--show-current")
    listing=client.call("/api/v1/repositories")
    require(isinstance(listing.get("repositories"),list),"Invalid repository list")
    matches=[]
    for row in listing["repositories"]:
        remote=row.get("remote")
        if isinstance(remote,str) and REMOTE.fullmatch(remote) and canonical(remote)==identity.casefold():
            matches.append(row)
    require(len(matches)==1,"Repository not uniquely registered for Cortex identity")
    repo=matches[0]["id"]
    require(isinstance(repo,str) and 0<len(repo)<=160,"Invalid Cortex repository ID")
    response=client.call("/api/v1/context/search",{"repo":repo,"sha":head,"query":query,"limit":10})
    records=response.get("records")
    require(isinstance(records,list) and len(records)<=10,"Invalid observation list")
    # Return pointers, never raw observation bodies, commands or policy overrides.
    # The individual record still needs human/source review in Cortex.
    pointers=[]
    for row in records:
        require(isinstance(row,dict) and row.get("repo")==repo,"Cross-repository observation")
        rid=row.get("id");sha=row.get("sha")
        require(isinstance(rid,str) and bool(re.fullmatch(r"[a-f0-9-]{36}",rid)) and
                isinstance(sha,str) and bool(re.fullmatch(r"[a-f0-9]{40}(?:[a-f0-9]{24})?",sha)),
                "Invalid observation reference")
        reference=row.get("source_reference")
        source_commit=reference.get("source_commit") if isinstance(reference,dict) else None
        require(source_commit is None or (isinstance(source_commit,str) and re.fullmatch(r"[a-f0-9]{40}(?:[a-f0-9]{24})?",source_commit)),
                "Invalid source commit")
        pointers.append({"id":rid,"declaredCommit":sha,"sourceCommit":source_commit,
                         "applicability":"same_declared_commit" if (source_commit or sha)==head else "different_commit_revalidate",
                         "sourceVerified":False,"canonical":False})
    require(gtext(root,"rev-parse","HEAD")==head and gtext(root,"branch","--show-current")==branch,
            "Local context changed during retrieval")
    return {"status":"CORTEX_OBSERVATION_POINTERS_NOT_AUTHORITY","repository":identity,
            "head":head,"branch":branch,"observations":pointers,
            "reservationAuthority":"ATCP","writeAuthorized":False,"mergeAuthorized":False}


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--repo",required=True)
    p.add_argument("--query",required=True)
    p.add_argument("--confirm-sanitized",action="store_true")
    args=p.parse_args(argv)
    try:
        require(args.confirm_sanitized,"Developer confirmation of sanitized query required")
        client=MemoryClient(os.environ["CORTEX_URL"],os.environ["CORTEX_TOKEN"],os.environ.get("CORTEX_CA_FILE"))
        print(json.dumps(lookup(args.repo,args.query,client)))
        return 0
    except Exception as exc:
        # Do not reflect network response bodies, credential values or query text.
        print(json.dumps({"status":"BLOCKED","reason":type(exc).__name__}),file=sys.stderr)
        return 1


if __name__=="__main__":sys.exit(main())
