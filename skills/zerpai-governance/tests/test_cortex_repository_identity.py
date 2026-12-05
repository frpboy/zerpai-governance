"""Exact repository admission fixtures, not live registry authority."""
import sys
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from registry_client import REMOTE as CLIENT_REMOTE
from reliability_gate import REMOTE as GATE_REMOTE
from registry_service import scope_validate, Denied

class CortexIdentity(unittest.TestCase):
    def test_exact_remotes(self):
        for regex in (CLIENT_REMOTE, GATE_REMOTE):
            for name in ("ZABNIX/ZABNIX-Cortex", "ZABNIX/zerpai-new", "ZABNIX/zerpaiposnew", "frpboy/zerpai-governance"):
                for prefix in ("https://github.com/", "git@github.com:", "ssh://git@github.com/"):
                    for suffix in ("", ".git"):
                        self.assertIsNotNone(regex.fullmatch(prefix+name+suffix))
            for name in ("ZABNIX/ZABNIX-Cortex-copy", "ZABNIX/other", "other/ZABNIX-Cortex", "ZABNIX/ZABNIX-Cortex/extra"):
                self.assertIsNone(regex.fullmatch("https://github.com/"+name))
    def test_scope_validation(self):
        sha = "a"*40
        def scope(repo):
            return dict(repository=repo, base=sha, startingHead=sha, branch="task/fixture", sessionId="fixture", objective="Synthetic test", criteria=["C"], criterionOutcomes={"C":"fixture"}, resources=["file/"+repo.casefold()+"/a.py"], paths={"a.py":dict(base=sha, operations=["MODIFY"], regions=[[1,1]])}, budget=dict(files=1, addedLines=2, deletedLines=2, hunks=1), materialUnknowns=[], registryIds=["FIXTURE"], requiredTests=["fixture"], workspace="fixture", risk="LOW", dependencies=[], exclusions=[])
        for repo in ("ZABNIX/ZABNIX-Cortex","ZABNIX/zerpai-new","ZABNIX/zerpaiposnew","frpboy/zerpai-governance"):
            self.assertEqual(scope_validate(scope(repo))["repository"],repo)
        for repo in ("ZABNIX/other","ZABNIX/ZABNIX-Cortex-copy"):
            with self.assertRaisesRegex(Denied,"Unapproved repository"):
                scope_validate(scope(repo))
