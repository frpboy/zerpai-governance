import hashlib
import hmac
import sys
import unittest
from datetime import datetime, timezone
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
from trusted_candidate import verify, digest, canonical, InvalidEvidence


class TrustedEvidence(unittest.TestCase):
    def setUp(self):
        self.key=b"x"*32
        self.clock=datetime(2026,12,5,8,0,tzinfo=timezone.utc)
        self.result=dict(repository="ZABNIX/zerpai-new",base="b",head="h",candidate="c",tree="t",reviewPaths=["protected"],requiredSuites=["suite"],suiteMinimums={"suite":1},zmirs={"namedTests":["test"]})
        self.task=dict(taskId="T",scopeRevision="1",risk="HIGH")
        self.registry={"revision":"reg"}
        self.definition=digest(b"assert")
        self.config=dict(schemaVersion=1,repository=self.result["repository"],targetBranch="main",maxAgeSeconds=600,workflowId=123,workflowPath=".github/workflows/trusted.yml",workflowDigest=digest(b"trusted workflow"),functionalReviewers=[11],technicalReviewers=[12],testDefinitions={"test":{"path":"test.ts","digest":self.definition}})
        self.config["ownerUserId"]=10
        self.signed={k:self.result[k] for k in ("repository","base","head","candidate","tree")}
        self.signed.update(policyDigest="policy",registryDigest="registry",registryRevision="reg",scopeDigest=digest(canonical(self.task)),taskId="T",scopeRevision="1",status="PASS",generatedAt=self.clock.isoformat(),prNumber=1,runId=2,workflowDigest=self.config["workflowDigest"],humanApprovals=[11,12],tests={"test":dict(definitionDigest=self.definition,status="PASS",skipped=False,flaky=False,outputReference="fixture",assertions=1)},suites={"suite":dict(exitCode=0,executed=1,failed=0,skipped=0,flaky=0)})
        self.signed["ownerAcceptance"]={"userId":10,"accepted":True}
        repo={"full_name":"ZABNIX/zerpai-new"}
        self.pr=dict(state="open",draft=False,number=1,base=dict(repo=repo,ref="main",sha="b"),head=dict(repo=repo,sha="h"),merge_commit_sha="c",user={"id":10})
        self.ref={"object":{"sha":"b"}}
        self.run=dict(id=2,workflow_id=123,path=".github/workflows/trusted.yml",status="completed",conclusion="success",head_sha="c",event="pull_request",pull_requests=[dict(number=1,base=dict(sha="b"),head=dict(sha="h"))],repository=repo,updated_at=self.clock.isoformat())
        self.reviews=[dict(id=i,user={"id":i,"type":"User"},state="APPROVED",commit_id="h",body="ZMIRS-APPROVAL base=b head=h candidate=c tree=t",submitted_at=self.clock.isoformat()) for i in (11,12)]
        self.comments=[dict(user={"id":10,"type":"User"},body="ZMIRS-OWNER-ACCEPT base=b head=h candidate=c tree=t")]

    def get(self,path):
        if path.endswith("/pulls/1"):return self.pr
        if path.endswith("/git/ref/heads/main"):return self.ref
        if path.endswith("/actions/runs/2"):return self.run
        if path.endswith("/reviews?per_page=100"):return self.reviews
        if path.endswith("/issues/1/comments?per_page=100"):return self.comments
        self.fail("Unexpected GitHub API request")

    def call(self,key=None,signature=None,source=b"assert",workflow=b"trusted workflow"):
        env=dict(schemaVersion=1,payload=self.signed,hmacSha256=signature or hmac.new(self.key,canonical(self.signed),hashlib.sha256).hexdigest())
        def git(*args):
            if args==(".","show","c:.github/workflows/trusted.yml"):return workflow
            self.assertEqual(args,(".","show","c:test.ts"))
            return source
        return verify(".",self.result,"policy","registry",self.registry,{"task":self.task},self.config,env,key or self.key,self,git,self.clock)

    def test_match_not_authorization(self):
        self.assertFalse(self.call()["mergeAuthorized"])

    def test_owner_acceptance_without_independent_reviews(self):
        self.config["ownerUserId"] = 10
        self.signed["ownerAcceptance"] = {"userId":10,"accepted":True}
        self.reviews = []
        self.assertFalse(self.call()["mergeAuthorized"])

    def test_owner_acceptance_rejects_other_author(self):
        self.config["ownerUserId"] = 10
        self.signed["ownerAcceptance"] = {"userId":10,"accepted":True}
        self.comments[0]["user"]["id"] = 11
        with self.assertRaisesRegex(InvalidEvidence,"owner acceptance"):self.call()

    def test_forged_signature(self):
        with self.assertRaisesRegex(InvalidEvidence,"signature"):self.call(signature="0"*64)

    def test_base_moved(self):
        self.ref["object"]["sha"]="new"
        with self.assertRaisesRegex(InvalidEvidence,"target moved"):self.call()

    def test_candidate_changed(self):
        self.pr["merge_commit_sha"]="new"
        with self.assertRaisesRegex(InvalidEvidence,"candidate differs"):self.call()

    def test_wrong_workflow(self):
        self.run["workflow_id"]=999
        with self.assertRaisesRegex(InvalidEvidence,"workflow"):self.call()

    def test_workflow_content_changed(self):
        with self.assertRaisesRegex(InvalidEvidence,"workflow definition changed"):self.call(workflow=b"modified workflow")

    def test_head_only_run(self):
        self.run["head_sha"]="h"
        with self.assertRaisesRegex(InvalidEvidence,"current revision"):self.call()

    def test_wrong_pr_run(self):
        self.run["pull_requests"][0]["number"]=3
        with self.assertRaisesRegex(InvalidEvidence,"current PR"):self.call()

    def test_stale_base_approval(self):
        self.comments[0]["body"]="ZMIRS-OWNER-ACCEPT base=old head=h candidate=old tree=old"
        with self.assertRaisesRegex(InvalidEvidence,"owner acceptance"):self.call()

    def test_test_changed(self):
        with self.assertRaisesRegex(InvalidEvidence,"definition changed"):self.call(source=b"weakened")

    def test_missing_owner_acceptance(self):
        self.signed.pop("ownerAcceptance")
        with self.assertRaisesRegex(InvalidEvidence,"owner acceptance"):self.call()

    def test_suite_minimum(self):
        self.result["suiteMinimums"]["suite"]=10
        self.signed["suites"]["suite"]["executed"]=9
        with self.assertRaisesRegex(InvalidEvidence,"incomplete suite"):self.call()
        self.signed["suites"]["suite"]["executed"]=10
        self.assertFalse(self.call()["mergeAuthorized"])

    def test_missing_minimums(self):
        del self.result["suiteMinimums"]
        with self.assertRaisesRegex(InvalidEvidence,"suite minimums"):self.call()

    def test_skipped(self):
        self.signed["tests"]["test"]["skipped"]=True
        with self.assertRaisesRegex(InvalidEvidence,"named-test"):self.call()

    def test_stale_scope(self):
        self.task["scopeRevision"]="2"
        with self.assertRaisesRegex(InvalidEvidence,"mismatched"):self.call()

    def test_bot_is_not_human(self):
        self.comments[0]["user"]["type"]="Bot"
        with self.assertRaisesRegex(InvalidEvidence,"owner acceptance"):self.call()


if __name__=="__main__":unittest.main()
