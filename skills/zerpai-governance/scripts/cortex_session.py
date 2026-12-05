"""Link a validated local ATCP scope to a Cortex memory session at the SAME HTTPS origin.
Uses one individual token. Never creates a second reservation or closes ATCP.
"""
import argparse
import json
import os
import sys
from pathlib import Path
from cortex_context import MemoryClient
from registry_client import inspect_current, outside, read_scope
from reliability_gate import repo_identity, read_json, require, evidence_file


class SessionClient(MemoryClient):
    def call(self,route,payload=None):
        if route not in ("/api/v1/governance/session",):
            return super().call(route,payload)
        return self.send(route,payload)


def linked_session(root,scope,binding,client,fetch=None):
    require(binding["url"]==client.base+"/v1/action","ATCP and Cortex must use the same pinned HTTPS gateway")
    kwargs={} if fetch is None else {"fetch":fetch}
    before=inspect_current(root,scope,binding,**kwargs)
    result=client.call("/api/v1/governance/session",
                       {"taskId":binding["taskId"],"revision":binding["revision"],"fence":binding["fence"]})
    require(result.get("reservationAuthority")=="ATCP" and result.get("taskId")==binding["taskId"]
            and result.get("repository","").casefold()==before["repository"].casefold()
            and result.get("branch")==before["branch"] and result.get("baseline")==before["base"]
            and isinstance(result.get("session"),str) and result["session"],"Unexpected linked memory session")
    after=inspect_current(root,scope,binding,**kwargs)
    require(before==after,"Local scope changed during session linking")
    return {"status":"LINKED_MEMORY_SESSION_NOT_WRITE_AUTHORIZATION","session":result["session"],
            "taskId":binding["taskId"],"scopeRevision":binding["revision"],"repository":before["repository"],
            "base":before["base"],"branch":before["branch"],"worktreeFingerprint":before["worktreeFingerprint"],
            "reservationAuthority":"ATCP","writeAuthorized":False}


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    for name in ("repo","scope","binding","output"):p.add_argument("--"+name,required=True)
    p.add_argument("--confirm-link",action="store_true")
    a=p.parse_args(argv)
    try:
        require(a.confirm_link,"Explicit approval to create a memory session required")
        root,_=repo_identity(a.repo)
        out=Path(a.output).resolve()
        require(not out.is_relative_to(root) and not out.exists() and out.parent.is_dir(),"Use new private output outside repo")
        binding=read_json(outside(root,a.binding));scope=read_scope(outside(root,a.scope))
        client=SessionClient(os.environ["CORTEX_URL"],os.environ["CORTEX_TOKEN"],os.environ.get("CORTEX_CA_FILE"))
        require(os.environ.get("ZMIRS_REGISTRY_TOKEN")==os.environ["CORTEX_TOKEN"],"Use one individual credential for integrated gateway")
        require(os.environ.get("ZMIRS_REGISTRY_URL")==client.base+"/v1/action","Registry endpoint must be pinned to gateway")
        result=linked_session(root,scope,binding,client)
        evidence_file(root,out,result)
        print(json.dumps(result));return 0
    except Exception as exc:
        print(json.dumps({"status":"BLOCKED","reason":type(exc).__name__}),file=sys.stderr);return 1


if __name__=="__main__":sys.exit(main())
