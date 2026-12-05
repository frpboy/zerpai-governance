"""Build one linked, explicitly uncertified catalogue from historical regression data.

No duplicate authoritative regression records: historical REG IDs and status are
retained as source references. The catalogue is a read-only derived view until
domain owners reconcile actual source, tests and approved business intent.
"""
import argparse
import hashlib
import json
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
REGISTRY=ROOT/"references/erp/scripts-regression-registry.json"
INVARIANTS={
    "INV-001":"Balanced journal entries: debits equal credits, subject to approved precision/posting rules.",
    "INV-002":"Users cannot access unauthorized entity data.",
    "INV-003":"Invoice cancellation reverses applicable stock movements correctly.",
    "INV-004":"Duplicate requests cannot create duplicate financial transactions.",
    "INV-005":"Purchase bill associations preserve valid purchase order relationships.",
    "INV-006":"Tax totals reconcile with invoice totals under approved calculation rules.",
    "INV-007":"Database migrations do not unintentionally execute twice.",
    "INV-008":"Existing valid permissions do not disappear during unrelated changes.",
    "INV-009":"Transaction edits preserve unaffected data and associations.",
    "INV-010":"Failed financial transactions do not leave partial ledger or inventory updates.",
}


def catalogue(path=REGISTRY):
    path=Path(path).resolve(strict=True)
    raw=path.read_bytes()
    source_path=path.relative_to(ROOT).as_posix() if path.is_relative_to(ROOT) else str(path)
    source=json.loads(raw)
    expected={f"REG-{i:03}" for i in range(1,23)}
    rows=source["regressions"]
    actual={r["id"] for r in rows}
    if len(actual)!=len(rows) or not expected<=actual:
        raise ValueError("Historical regression identities were lost or duplicated")
    records={}
    for item in rows:
        rid=item["id"]
        # Paths/status from historical data are not test names or execution evidence.
        records[rid]={"kind":"REG","title":item["title"],"repository":item["repo"],
                      "historicalStatus":item["status"],"historicalTestPath":item["testPath"],
                      "status":"DISCOVERED" if item["testPath"] else "COVERAGE_MISSING",
                      "testStatus":"NOT_RUN","requiredTests":[],"owner":None,
                      "source":{"path":source_path,"id":rid}}
    for rid,rule in INVARIANTS.items():
        records[rid]={"kind":"INV","rule":rule,"status":"PROPOSED","testStatus":"NOT_RUN",
                      "owner":None,"requiredTests":[],"source":{"policy":"BPP-001"},
                      "unknowns":["Domain-owner semantics, exceptions, test oracle and coverage not verified"]}
    payload={"schemaVersion":1,"sourceDigest":"sha256:"+hashlib.sha256(raw).hexdigest(),
             "records":records,"registryStates":{"FEAT":"NOT_DISCOVERED","REG":"RECONCILIATION_REQUIRED",
                                                "INV":"PROPOSED","COMP":"NOT_DISCOVERED"},
             "status":"CATALOGUE_NOT_CERTIFIED"}
    payload["revision"]="sha256:"+hashlib.sha256(json.dumps(payload,sort_keys=True,separators=(",",":")).encode()).hexdigest()
    return payload


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out",type=Path)
    args=parser.parse_args()
    data=json.dumps(catalogue(),indent=2)+"\n"
    if args.out:
        # Never overwrite approved records or an application file.
        with args.out.open("x",encoding="utf-8") as f:f.write(data)
    else:
        print(data,end="")


if __name__=="__main__":main()
