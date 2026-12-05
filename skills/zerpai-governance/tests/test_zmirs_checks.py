import sys
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from zmirs_checks import check_collisions, validate_candidate, InvalidEvidence, path_ok


class ShadowChecks(unittest.TestCase):
    def setUp(self):
        self.result = dict(repository="ZABNIX/zerpai-new", base="base", head="head", candidate="candidate", tree="tree", changedPaths=["a.ts"])
        self.expected = {k: v for k, v in self.result.items() if k != "changedPaths"}
        self.expected.update(taskId="T", scopeRevision="1", reservationToken="token", policyDigest="policy", registryRevision="reg")
        self.task = dict(taskId="T", owner="owner", sessionId="implementation", objective="fix", scopeRevision="1", reservationToken="token", branch="fix/T", repository=self.result["repository"], base="base", materialUnknowns=[], reservationState="ACTIVE", criteria=["C"], resources=["file/repo/a.ts"], paths={"a.ts": dict(base="base", operations=["MODIFY"], regions=[[2, 2]])}, budget=dict(files=1, addedLines=1, deletedLines=1, hunks=1), registryIds=["REG-001"], requiredTests=["test"])
        self.bundle = dict(schemaVersion=1, task=self.task, activeTasks=[], context=dict(self.expected, unknowns=[], policies="AIDP-001 ATCP-001 BPP-001 IVP-001 MSP-001 PCMP-001 SMCP-001 SMCP-002 TECP-001 ERP-REL-001".split()), tests={"test":dict(self.expected,status="PASS",skipped=False,flaky=False,outputReference="fixture")}, reviews={r:dict(self.expected,sessionId=r,status="REVIEW_COMPLETE",openFindings=[]) for r in ("independentReview","regressionVerification","integrationReview")})
        self.registry = dict(schemaVersion=1, revision="reg", records={"REG-001":dict(status="VERIFIED",requiredTests=["test"])})
        self.diff = b"diff --git a/a.ts b/a.ts\n--- a/a.ts\n+++ b/a.ts\n@@ -2 +2 @@\n-old\n+new\n"

    def run_check(self):
        return validate_candidate(".",self.result,"policy",self.bundle,self.registry,lambda *args:self.diff)

    def test_structure_not_authority(self):
        self.assertFalse(self.run_check()["mergeAuthorized"])

    def test_scope(self):
        self.task["paths"]["a.ts"]["regions"] = [[3,3]]
        with self.assertRaisesRegex(InvalidEvidence,"Unauthorized hunk"): self.run_check()

    def test_budget(self):
        self.task["budget"]["addedLines"] = 0
        with self.assertRaisesRegex(InvalidEvidence,"Budget"): self.run_check()

    def test_stale(self):
        self.bundle["context"]["head"] = "old"
        with self.assertRaisesRegex(InvalidEvidence,"Stale"): self.run_check()

    def test_skipped(self):
        self.bundle["tests"]["test"]["skipped"] = True
        with self.assertRaisesRegex(InvalidEvidence,"named test"): self.run_check()

    def test_self_review(self):
        self.bundle["reviews"]["independentReview"]["sessionId"] = "implementation"
        with self.assertRaisesRegex(InvalidEvidence,"nonindependent"): self.run_check()

    def test_overlap(self):
        self.bundle["activeTasks"] = [dict(taskId="T2",state="STALE",resources=["file/repo/a.ts"])]
        with self.assertRaisesRegex(InvalidEvidence,"overlap"): self.run_check()

    def test_formatting(self):
        self.diff = self.diff.replace(b"+new",b"+ old")
        with self.assertRaisesRegex(InvalidEvidence,"Formatting"): self.run_check()

    def test_paths(self):
        for p in ("../a", "a/../b", "/a", "a\\b", "a/.git/b", "a//b"):
            self.assertFalse(path_ok(p))
        self.assertTrue(path_ok("a/b.ts"))

    def test_cross_repo_security(self):
        self.task["resources"] = ["security/entity"]
        self.assertEqual(check_collisions(self.task,[dict(taskId="X",state="PR_OPEN",resources=["security/entity/read"])])[0]["severity"],"CRITICAL")


if __name__ == "__main__": unittest.main()
