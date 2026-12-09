"""Explicit maintainer ATCP operator, including exclusive private claim binding output.
Never prints fences, credentials, scopes, or server error bodies.
"""
import argparse
import json
import os
import sys
from pathlib import Path
from registry_client import registry_call, require
from reliability_gate import read_json, evidence_file, repo_identity


def operate(root,body,out,confirm=False,call=registry_call):
    require(isinstance(body,dict) and body.get("action") in
            ("propose","inspect","snapshot","approve","claim","reclaim","heartbeat","expand","reject","close"),"Unsupported operation")
    action=body["action"]
    require(confirm or action in ("inspect","snapshot"),"Explicit operator confirmation required")
    root,_=repo_identity(root)
    out=Path(out).resolve()
    require(not out.is_relative_to(root) and not out.exists() and out.parent.is_dir(),
            "Use a new private output file outside repository")
    response=call(body)
    require(isinstance(response,dict) and response.get("status")!="BLOCKED","Operation denied")
    if action in ("claim","reclaim"):
        require(response.get("status")=="RESERVED" and response.get("taskId")==body.get("taskId")
                and type(response.get("revision")) is int and isinstance(response.get("fence"),str)
                and not response.get("replay"),"No current claim fence returned; inspect and reconcile")
        payload={"taskId":response["taskId"],"revision":response["revision"],"fence":response["fence"],"url":os.environ["ZMIRS_REGISTRY_URL"]}
    else:
        payload={k:v for k,v in response.items() if k!="fence"}
    evidence_file(root,out,payload)
    return {"status":response.get("status"),"output":str(out),"writeAuthorized":False}


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--repo",required=True);p.add_argument("--request",required=True)
    p.add_argument("--output",required=True);p.add_argument("--confirm",action="store_true")
    a=p.parse_args(argv)
    try:
        root,_=repo_identity(a.repo)
        request=Path(a.request).resolve(strict=True)
        require(not request.is_relative_to(root),"Request must be outside repository")
        print(json.dumps(operate(root,read_json(request),a.output,a.confirm)));return 0
    except Exception as exc:
        print(json.dumps({"status":"BLOCKED","reason":type(exc).__name__,"automaticCleanup":False}),file=sys.stderr)
        return 1


if __name__=="__main__":sys.exit(main())
