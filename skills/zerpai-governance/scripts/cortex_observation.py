"""Explicit sanitized engineering-memory outbox. No background upload or write authority.

Queue a developer-confirmed summary with an immutable source object and retry ID.
Flush only through the pinned unified HTTPS gateway with a current local scope.
The original queue is retained; an exclusive receipt records successful delivery.
"""
import argparse
import json
import os
import re
import sys
import uuid
from pathlib import Path
from cortex_context import SECRET
from cortex_session import SessionClient, linked_session
from registry_client import outside, read_scope
from reliability_gate import repo_identity, read_json, evidence_file, require, gtext
from zmirs_checks import path_ok

KINDS={"CODE_OBSERVATION","BUG_FINDING","REGRESSION_FIX","BUSINESS_RULE","ARCHITECTURE_DECISION","FAILED_APPROACH","DEPENDENCY","OPEN_QUESTION"}
UUID=re.compile(r"^[a-f0-9-]{36}$")


class ObservationClient(SessionClient):
    def call(self,route,payload=None):
        if route=="/api/v1/knowledge":return self.send(route,payload)
        return super().call(route,payload)


def observation_payload(root,observation,session,request_id=None):
    require(isinstance(observation,dict) and set(observation)=={"kind","title","body","source"},"Use a sanitized observation object, never logs or scope snapshots")
    require(observation["kind"] in KINDS,"Unknown observation kind")
    for key,limit in (("title",160),("body",8000)):
        value=observation[key]
        require(isinstance(value,str) and 0<len(value.strip())<=limit and not SECRET.search(value),"Invalid or suspected secret in observation")
    source=observation["source"]
    require(isinstance(source,dict) and set(source)<= {"path","symbol"} and "path" in source,"Invalid source pointer")
    path=source["path"]
    require(path_ok(path) and len(path)<=512 and not SECRET.search(path)
            and not any(p.casefold().startswith(".env") or p.casefold() in ("node_modules","log.md","logs") for p in path.split("/"))
            and not path.casefold().endswith((".pem",".key",".pfx",".p12")),"Sensitive or unsupported source path")
    symbol=source.get("symbol","")
    require(isinstance(symbol,str) and len(symbol)<=240 and (not symbol or re.fullmatch(r"[\w.$:#<>-]+",symbol)),"Invalid symbol")
    require(isinstance(session,str) and UUID.fullmatch(session),"Invalid linked session")
    head=gtext(root,"rev-parse","HEAD")
    blob=gtext(root,"rev-parse",head+":"+path)
    require(gtext(root,"cat-file","-t",blob)=="blob" and re.fullmatch(r"[a-f0-9]{40}",blob),"Expected tracked Git blob")
    return {"session":session,"request_id":request_id or uuid.uuid4().hex,
            "kind":observation["kind"],"title":observation["title"],"body":observation["body"],
            "source":{"path":path,"symbol":symbol},"source_commit":head,"blob_sha":blob}


def queue(root,receipt,observation,out):
    root,identity=repo_identity(root)
    require(receipt.get("status")=="LINKED_MEMORY_SESSION_NOT_WRITE_AUTHORIZATION" and
            receipt.get("reservationAuthority")=="ATCP" and receipt.get("repository","").casefold()==identity.casefold(),"Invalid linked receipt")
    require(receipt.get("branch")==gtext(root,"branch","--show-current"),"Linked branch changed")
    payload=observation_payload(root,observation,receipt["session"])
    record={"schemaVersion":1,"taskId":receipt["taskId"],"scopeRevision":receipt["scopeRevision"],
            "repository":identity,"base":receipt["base"],"branch":receipt["branch"],"payload":payload}
    out=Path(out).resolve()
    evidence_file(root,out,record)
    return {"status":"QUEUED_NOT_SENT","outbox":str(out),"requestId":payload["request_id"]}


def flush(root,scope,binding,record,client,sent):
    root,identity=repo_identity(root)
    require(record.get("schemaVersion")==1 and record.get("repository","").casefold()==identity.casefold() and
            record.get("taskId")==binding["taskId"] and record.get("scopeRevision")==binding["revision"],
            "Queued scope revision changed; reconcile without rewriting the original")
    payload=record["payload"]
    require(set(payload)=={"session","request_id","kind","title","body","source","source_commit","blob_sha"} and
            re.fullmatch(r"[a-f0-9]{32}",payload["request_id"]),"Invalid queued observation")
    # Validate the immutable source at its original commit, not the current HEAD.
    require(re.fullmatch(r"[a-f0-9]{40}",payload["source_commit"]) and re.fullmatch(r"[a-f0-9]{40}",payload["blob_sha"]),"Invalid source identity")
    source=payload["source"]
    require(path_ok(source["path"]) and gtext(root,"rev-parse",payload["source_commit"]+":"+source["path"])==payload["blob_sha"],"Source object unavailable or changed")
    linked=linked_session(root,scope,binding,client)
    require(payload["session"]==linked["session"] and record["base"]==linked["base"] and record["branch"]==linked["branch"],"Queued session differs from current linked session")
    sent=Path(sent).resolve()
    require(not sent.is_relative_to(root) and not sent.exists() and sent.parent.is_dir(),"Use new private delivery receipt")
    result=client.call("/api/v1/knowledge",payload)
    require(isinstance(result.get("knowledge"),str) and UUID.fullmatch(result["knowledge"]),"Unexpected delivery response")
    receipt={"status":"OBSERVATION_DELIVERED_NOT_SOURCE_VERIFIED","requestId":payload["request_id"],
             "knowledge":result["knowledge"],"taskId":binding["taskId"],"sourceVerified":False,"canonical":False}
    evidence_file(root,sent,receipt)
    return receipt


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("action",choices=["queue","flush"])
    for name in ("repo","outbox"):p.add_argument("--"+name,required=True)
    for name in ("receipt","observation","scope","binding","sent"):p.add_argument("--"+name)
    p.add_argument("--confirm-sanitized",action="store_true")
    a=p.parse_args(argv)
    try:
        require(a.confirm_sanitized,"Explicit approval of sanitized observation required")
        root,_=repo_identity(a.repo)
        if a.action=="queue":
            require(a.receipt and a.observation,"Linked receipt and sanitized JSON required")
            result=queue(root,read_json(outside(root,a.receipt)),read_json(outside(root,a.observation)),a.outbox)
        else:
            require(a.scope and a.binding and a.sent,"Current scope, binding and new receipt required")
            client=ObservationClient(os.environ["CORTEX_URL"],os.environ["CORTEX_TOKEN"],os.environ.get("CORTEX_CA_FILE"))
            require(os.environ.get("ZMIRS_REGISTRY_TOKEN")==os.environ["CORTEX_TOKEN"] and
                    os.environ.get("ZMIRS_REGISTRY_URL")==client.base+"/v1/action","Use the same individual gateway credential")
            result=flush(root,read_scope(outside(root,a.scope)),read_json(outside(root,a.binding)),read_json(outside(root,a.outbox)),client,a.sent)
        print(json.dumps(result));return 0
    except Exception as exc:
        print(json.dumps({"status":"BLOCKED_OUTBOX_RETAINED","reason":type(exc).__name__}),file=sys.stderr);return 1


if __name__=="__main__":sys.exit(main())
