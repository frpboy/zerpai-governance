import sys
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from zmirs_checks import check_collisions, validate_candidate, InvalidEvidence, path_ok, whitespace_difference


class ShadowChecks(unittest.TestCase):
    def setUp(self):
        self.result = dict(repository="ZABNIX/zerpai-new", base="base", head="head", candidate="candidate", tree="tree", changedPaths=["a.ts"])
        self.expected = {k: v for k, v in self.result.items() if k != "changedPaths"}
        self.expected.update(taskId="T", scopeRevision="1", reservationToken="token", policyDigest="policy", registryRevision="reg")
        self.task = dict(taskId="T", owner="owner", sessionId="implementation", objective="fix", scopeRevision="1", reservationToken="token", branch="fix/T", repository=self.result["repository"], base="base", materialUnknowns=[], reservationState="ACTIVE", criteria=["C"], criterionOutcomes={"C":"fix verified"}, resources=["file/ZABNIX/zerpai-new/a.ts"], paths={"a.ts": dict(base="base", operations=["MODIFY"], regions=[[2, 2]])}, budget=dict(files=1, addedLines=1, deletedLines=1, hunks=1), registryIds=["REG-001"], requiredTests=["test"])
        self.bundle = dict(schemaVersion=1, task=self.task, activeTasks=[], context=dict(self.expected, unknowns=[], policies="AIDP-001 ATCP-001 BPP-001 IVP-001 MSP-001 PCMP-001 SMCP-001 SMCP-002 TECP-001 ERP-REL-001".split()), tests={"test":dict(self.expected,status="PASS",skipped=False,flaky=False,outputReference="fixture")})
        self.bundle["ownerAcceptance"] = dict(self.expected,owner="owner",accepted=True,openFindings=[])
        self.registry = dict(schemaVersion=1, revision="reg", records={"REG-001":dict(status="VERIFIED",requiredTests=["test"])})
        self.diff = b"diff --git a/a.ts b/a.ts\n--- a/a.ts\n+++ b/a.ts\n@@ -2 +2 @@\n-old\n+new\n"

    def run_check(self):
        def fake_git(*args):
            self.assertEqual(args, (".", "diff", "--no-renames", "--no-ext-diff", "--no-textconv", "--unified=0", "base", "candidate", "--", ":(literal)a.ts"))
            return self.diff
        return validate_candidate(".",self.result,"policy",self.bundle,self.registry,fake_git)

    def test_structure_not_authority(self):
        self.assertFalse(self.run_check()["mergeAuthorized"])

    def test_owner_acceptance_requires_no_separate_reviewers(self):
        self.bundle["ownerAcceptance"] = dict(self.expected,owner="owner",accepted=True,openFindings=[])
        self.assertFalse(self.run_check()["mergeAuthorized"])

    def test_explicit_exclusions(self):
        for pattern in ("a.ts", "*.TS", "A.TS"):
            with self.subTest(pattern=pattern):
                self.task["exclusions"] = [pattern]
                with self.assertRaisesRegex(InvalidEvidence, "Explicitly excluded"):
                    self.run_check()
        self.task["exclusions"] = ["other.ts"]
        self.assertFalse(self.run_check()["mergeAuthorized"])

    def test_invalid_exclusions(self):
        self.task["exclusions"] = "a.ts"
        with self.assertRaisesRegex(InvalidEvidence, "Invalid exclusions"):
            self.run_check()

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

    def test_wrong_owner_acceptance(self):
        self.bundle["ownerAcceptance"]["owner"] = "other"
        with self.assertRaisesRegex(InvalidEvidence,"owner acceptance"): self.run_check()

    def test_overlap(self):
        self.bundle["activeTasks"] = [dict(taskId="T2",state="STALE",resources=["file/zabnix/ZERPAI-new/a.ts"])]
        with self.assertRaisesRegex(InvalidEvidence,"overlap"): self.run_check()

    def test_formatting(self):
        self.diff = self.diff.replace(b"+new",b"+ old")
        self.assertTrue(self.run_check()["whitespaceReviewSignals"])

    def test_source_metadata_strings(self):
        self.diff = self.diff.replace(b"+new", b"+new file mode 120000; Binary files ")
        self.assertFalse(self.run_check()["mergeAuthorized"])

    def test_missing_resources(self):
        self.task["resources"] = []
        with self.assertRaisesRegex(InvalidEvidence, "Missing resources"): self.run_check()

    def test_omitted_path(self):
        self.task["resources"] = ["api/x"]
        with self.assertRaisesRegex(InvalidEvidence, "omitted"): self.run_check()

    def test_missing_criteria_outcome(self):
        self.task["criterionOutcomes"] = {}
        with self.assertRaisesRegex(InvalidEvidence, "criterion outcomes"): self.run_check()

    def test_whitespace_literal(self):
        self.diff = self.diff.replace(b"-old\n+new", b'-return "a b"\n+return "ab"')
        self.assertTrue(self.run_check()["whitespaceReviewSignals"])

    def test_insert(self):
        self.diff = self.diff.replace(b"@@ -2 +2 @@\n-old", b"@@ -2,0 +3 @@")
        self.assertEqual(self.run_check()["measured"]["deletedLines"], 0)

    def test_empty_add(self):
        self.diff = b"diff --git a/a.ts b/a.ts\nnew file mode 100644\nindex 0000000..e69de29\n"
        self.task["paths"]["a.ts"]["operations"] = ["ADD"]
        self.assertEqual(self.run_check()["measured"]["hunks"], 0)

    def test_mode_change(self):
        self.diff = b"diff --git a/a.ts b/a.ts\nold mode 100644\nnew mode 100755\n"
        with self.assertRaisesRegex(InvalidEvidence, "Unsupported"): self.run_check()

    def test_whitespace_lookup_large(self):
        from unittest.mock import patch
        import re
        left=["left "+str(i) for i in range(2000)]
        right=["right "+str(i) for i in range(2000)]
        with patch("zmirs_checks.re.sub",wraps=re.sub) as normalize:
            self.assertFalse(whitespace_difference(left,right))
            self.assertLessEqual(normalize.call_count,len(left)+len(right))
        self.assertTrue(whitespace_difference(["ab"],["ab","a b"]))
        self.assertFalse(whitespace_difference(["ab"],["ab"]))

    def test_budget_blocks_before_whitespace(self):
        from unittest.mock import patch
        self.task["budget"]["addedLines"]=0
        with patch("zmirs_checks.whitespace_difference",side_effect=AssertionError("budget checked too late")):
            with self.assertRaisesRegex(InvalidEvidence,"Budget"):self.run_check()

    def test_paths(self):
        for p in ("../a", "a/../b", "/a", "a\\b", "a/.git/b", "a//b"):
            self.assertFalse(path_ok(p))
        self.assertTrue(path_ok("a/b.ts"))

    def test_cross_repo_security(self):
        self.task["resources"] = ["security/entity"]
        self.assertEqual(check_collisions(self.task,[dict(taskId="X",state="PR_OPEN",resources=["security/entity/read"])])[0]["severity"],"CRITICAL")


if __name__ == "__main__": unittest.main()
