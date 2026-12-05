"""Read the exact supplied v6 handoff without unpacking or rewriting source.
The checked-in digest manifest identifies the normative documents; it does not certify implementation.
"""
import argparse
import hashlib
import json
import sys
from zipfile import ZipFile
from pathlib import Path

DIGESTS={
"START_HERE.md":"42d2d515c266aa04d87bbe70bb526af5476c53e6a112e46afadf496c28469da3",
"ZMIRS_MASTER_IMPLEMENTATION_PLAN_v6.md":"6943354ba81e446d526f1bea9a3f501a56819a0fad63919b9662138a8f75ff42",
"AIDP-001_AI_FIRST_DEVELOPMENT_POLICY.md":"b3011304040096320b1ef4b2d7d66785c0e40e06f7c46f865c5bfc6db4da8003",
"ATCP-001_TASK_COORDINATION_AND_PREFLIGHT.md":"ab934838079e6a80202e9ca4b1c34605331bb48be3e649a2bb89a14ff6ead3a1",
"BPP-001_BUSINESS_BEHAVIOUR_PRESERVATION_POLICY.md":"01d517ea25ed859e902309f7de51784f32f22154e9319747a95d370d66c989c4",
"IVP-001_INDEPENDENT_VERIFICATION_POLICY.md":"68a31be2ab31d8ca8390e07beee7f5077201546af10c3fa432e31c38d32cb765",
"MANDATORY_MERGE_SAFETY_POLICY.md":"8cd069f90db97ce298abd6f3d2ce56b8bfbf3c31dddd35fea5efa90d885e2cc8",
"PCMP-001_SHARED_CONTEXT_AND_POLICY_LOADING.md":"fc70597ea9bfb66fc0efec5035b3a9504b84ba5f1b8d4b202864efdd8e529304",
"zerpai-msp001.patch":"4a6544714c1efe437388e162578e41a1afa2ef76eb196010a4a8518af61885d6",
}


def verified_documents(path, expected=None):
    expected=DIGESTS if expected is None else expected
    with ZipFile(path) as archive:
        infos=archive.infolist()
        if len(infos)!=len(expected) or {x.filename for x in infos}!=set(expected):
            raise ValueError("Unexpected, missing or duplicate handoff member")
        result={}
        for info in infos:
            if info.file_size>128*1024:
                raise ValueError("Oversized handoff member")
            raw=archive.read(info)
            if hashlib.sha256(raw).hexdigest()!=expected[info.filename]:
                raise ValueError("Handoff digest mismatch: "+info.filename)
            result[info.filename]=raw.decode("utf-8")
        return result


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--zip",required=True,type=Path)
    p.add_argument("--document",choices=sorted(DIGESTS))
    args=p.parse_args(argv)
    try:
        data=verified_documents(args.zip)
        if args.document:
            # Do not apply the historical patch. Its text is reference only.
            sys.stdout.buffer.write(data[args.document].encode("utf-8"))
        else:
            print(json.dumps({"status":"ORIGINAL_HANDOFF_VERIFIED_NOT_IMPLEMENTATION_CERTIFIED",
                              "documents":DIGESTS},indent=2))
        return 0
    except (OSError,ValueError,RuntimeError) as exc:
        print("BLOCKED: "+str(exc),file=sys.stderr)
        return 1


if __name__=="__main__":sys.exit(main())
