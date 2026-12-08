import subprocess
import hashlib
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
from registry_client import inspect_scope, inspect_current, read_scope, InvalidEvidence


class OwnerAuthority(unittest.TestCase):
    def test_owner_identity_requires_exact_principal_and_person(self):
        from registry_service import Principal, owner_authorized
        row = {"owner_id": "owner", "owner_person_id": "person"}
        self.assertTrue(owner_authorized(Principal("owner", "developer", "person"), row))
        self.assertFalse(owner_authorized(Principal("alias", "developer", "person"), row))
        self.assertFalse(owner_authorized(Principal("owner", "developer", "other"), row))
        self.assertFalse(owner_authorized(Principal("owner", "reviewer", "person"), row))

    def test_authenticated_principal_carries_repository_membership(self):
        from registry_service import auth, Denied
        config=[{"id":"owner","role":"developer","personId":"person", "tokenSha256":hashlib.sha256(b"fixture").hexdigest(), "repositoryRoles":{"frpboy/zerpai-governance":"developer"}}]
        self.assertEqual(auth(config,"Bearer fixture").repository_roles,{"frpboy/zerpai-governance":"developer"})
        config[0].pop("repositoryRoles")
        with self.assertRaises(Denied): auth(config,"Bearer fixture")


class RealGitScope(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name).resolve()
        self.run_git("init","-q","-b","fix/task")
        self.run_git("config","user.name","fixture")
        self.run_git("config","user.email","fixture@example.invalid")
        self.run_git("config","core.autocrlf","false")
        self.run_git("remote","add","origin","https://github.com/ZABNIX/zerpai-new.git")
        (self.root/"a.ts").write_text("one\ntwo\nthree\n",encoding="utf-8")
        (self.root/".gitignore").write_text("ignored.txt\n",encoding="utf-8")
        self.run_git("add",".")
        self.run_git("commit","-qm","fixture")
        self.base=self.run_git("rev-parse","HEAD").strip()
        self.binding=dict(taskId="T",revision=1)
        self.approved=dict(repository="ZABNIX/zerpai-new",startingHead=self.base,base=self.base,branch="fix/task",paths={"a.ts":dict(base=self.base,operations=["MODIFY"],regions=[[2,2]])},requiredTests=["test"],registryIds=["REG-001"],exclusions=[],budget=dict(files=1,addedLines=10,deletedLines=10,hunks=2))
        self.scope=dict(taskId="T",startingHead=self.base,branch="fix/task",baseline={"status":""},authorizedFiles=["a.ts"],requiredTests=["test"],explicitExclusions=[],authorizedDeletedFiles=[],expansions=[])

    def run_git(self,*args):
        return subprocess.run(["git","-C",str(self.root),*args],check=True,capture_output=True,text=True).stdout

    def check(self):
        return inspect_scope(self.root,self.scope,self.binding,{"scope":self.approved})

    def test_clean_and_dirty_fingerprint(self):
        old=self.check()
        (self.root/"a.ts").write_text("one\nchanged\nthree\n",encoding="utf-8")
        new=self.check()
        self.assertNotEqual(old["worktreeFingerprint"],new["worktreeFingerprint"])
        self.assertEqual(new["measured"]["addedLines"],1)
        self.assertFalse(new["mergeAuthorized"])

    def test_out_of_scope_hunk(self):
        (self.root/"a.ts").write_text("changed\ntwo\nthree\n",encoding="utf-8")
        with self.assertRaisesRegex(InvalidEvidence,"Unauthorized hunk"):self.check()

    def test_untracked_file(self):
        (self.root/"new.ts").write_text("hello\n",encoding="utf-8")
        with self.assertRaisesRegex(InvalidEvidence,"Out-of-scope"):self.check()
        self.scope["authorizedFiles"].append("new.ts")
        self.approved["paths"]["new.ts"]=dict(base=self.base,operations=["ADD"],regions=[[0,0]])
        self.approved["budget"]["files"]=2
        self.assertEqual(self.check()["measured"]["addedLines"],1)

    def test_empty_add(self):
        (self.root/"new.ts").touch()
        self.scope["authorizedFiles"].append("new.ts")
        self.approved["paths"]["new.ts"]=dict(base=self.base,operations=["ADD"],regions=[[0,0]])
        self.approved["budget"]["files"]=2
        self.assertEqual(self.check()["measured"]["hunks"],0)

    def test_divergent_index(self):
        (self.root/"a.ts").write_text("one\nstaged\nthree\n",encoding="utf-8")
        self.run_git("add","a.ts")
        (self.root/"a.ts").write_text("one\ntwo\nthree\n",encoding="utf-8")
        with self.assertRaisesRegex(InvalidEvidence,"Divergent"):self.check()

    def test_committed_then_unstaged_edit(self):
        (self.root/"a.ts").write_text("one\ncommitted\nthree\n",encoding="utf-8")
        self.run_git("add","a.ts");self.run_git("commit","-qm","task edit")
        (self.root/"a.ts").write_text("one\nsecond edit\nthree\n",encoding="utf-8")
        self.assertEqual(self.check()["measured"]["addedLines"],1)

    def test_fingerprint_uses_measured_bytes(self):
        from unittest.mock import patch
        import registry_client
        (self.root/"a.ts").write_text("one\nchanged\nthree\n",encoding="utf-8")
        head=self.run_git("rev-parse","HEAD").strip()
        raw=registry_client.git(self.root,"diff","--no-renames","--no-ext-diff","--no-textconv","--unified=0",self.base,"--",":(literal)a.ts")
        original=registry_client.git
        calls=[]
        def counted(root,*args,**kwargs):
            if "--unified=0" in args:
                calls.append(args)
                if len(calls)>1:raise AssertionError("patch reread")
            return original(root,*args,**kwargs)
        with patch("registry_client.git",side_effect=counted):
            result=self.check()
        expected=hashlib.sha256(head.encode()+b"a.ts\0"+hashlib.sha256(raw).digest()).hexdigest()
        self.assertEqual(result["worktreeFingerprint"],expected)
        self.assertEqual(len(calls),1)

    def test_ignored_approval_blocked(self):
        self.scope["authorizedFiles"].append("ignored.txt")
        self.approved["paths"]["ignored.txt"]=dict(base=self.base,operations=["ADD"],regions=[[0,0]])
        with self.assertRaisesRegex(InvalidEvidence,"ignored-file"):self.check()

    def test_recreated_staged_deletion(self):
        self.run_git("rm","a.ts")
        (self.root/"a.ts").write_text("recreated\n",encoding="utf-8")
        self.approved["paths"]["a.ts"].update(operations=["ADD","DELETE"],regions=[[0,3]])
        self.approved["budget"]["deletedLines"]=0
        self.scope["authorizedDeletedFiles"]=["a.ts"]
        with self.assertRaisesRegex(InvalidEvidence,"Divergent"):self.check()

    def test_unapproved_ignored_file(self):
        (self.root/"ignored.txt").write_text("fixture",encoding="utf-8")
        with self.assertRaisesRegex(InvalidEvidence,"Ignored-file"):self.check()

    def test_live_recheck(self):
        calls=[]
        def fetch(binding):
            calls.append(binding)
            if len(calls)==2:raise InvalidEvidence("expired")
            return {"scope":self.approved}
        with self.assertRaisesRegex(InvalidEvidence,"expired"):
            inspect_current(self.root,self.scope,self.binding,fetch)
        self.assertEqual(len(calls),2)

    def test_scope_digest(self):
        path=self.root/"fixture.json"
        raw=json.dumps(self.scope).encode()
        path.write_bytes(raw)
        expected=hashlib.sha256(raw).hexdigest()
        self.assertEqual(read_scope(path,expected),self.scope)
        path.write_bytes(b"{}")
        with self.assertRaisesRegex(InvalidEvidence,"changed"):
            read_scope(path,expected)

    def test_duplicate_scope_keys(self):
        path=self.root/"fixture.json"
        path.write_bytes(b'{"taskId":"A","taskId":"B"}')
        with self.assertRaisesRegex(InvalidEvidence,"Duplicate"):
            read_scope(path)

    def test_legacy_expansion_blocked(self):
        self.scope["expansions"]=[{"approvedBy":"developer"}]
        with self.assertRaisesRegex(InvalidEvidence,"Legacy"):self.check()


if __name__=="__main__":unittest.main()
