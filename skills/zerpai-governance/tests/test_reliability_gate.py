import importlib.util
import json
from pathlib import Path
import subprocess
import tempfile
import unittest
import sys

spec=importlib.util.spec_from_file_location('gate',Path(__file__).resolve().parents[1]/'scripts/reliability_gate.py')
gate=importlib.util.module_from_spec(spec); spec.loader.exec_module(gate)

class GitFixture(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name)/'repo'; self.root.mkdir()
        self.git('init','-b','main'); self.git('config','user.email','test@example.invalid'); self.git('config','user.name','Fixture')
        self.git('remote','add','origin','https://github.com/ZABNIX/zerpai-new.git')
        self.write('app.txt','original'); self.write('test.txt','test'); self.save('initial')
        self.git('switch','-c','feature'); self.write('app.txt','feature'); self.head=self.save('feature')
        self.git('switch','main'); self.write('other.txt','base'); self.base=self.save('base')
        self.git('merge','--no-ff','feature','-m','candidate'); self.candidate=self.git('rev-parse','HEAD')
        self.policy={'schemaVersion':1,'repository':'ZABNIX/zerpai-new','protectedPaths':['protected*'],'testPaths':['test*'],'alwaysSuites':['smoke'],'impactRules':[{'paths':['*'],'suites':['smoke']}],'suites':{'smoke':{'argv':[sys.executable,'-c','print(1)'],'cwd':'.','timeoutSeconds':10}}}
    def git(self,*args): return subprocess.check_output(['git','-C',str(self.root),*args],stderr=subprocess.STDOUT,text=True).strip()
    def write(self,name,value): (self.root/name).write_text(value)
    def save(self,msg): self.git('add','-A'); self.git('commit','-m',msg); return self.git('rev-parse','HEAD')
    def check(self,approval=None): return gate.candidate_check(self.root,self.base,self.head,self.candidate,self.policy,approval)
    def test_clean_combined_candidate(self): self.assertEqual(self.check()['changedPaths'],['app.txt'])
    def test_policy_suite_minimum(self):
        self.policy["suites"]["smoke"]["playwrightMinimumTests"]=10
        self.assertEqual(self.check()["suiteMinimums"],{"smoke":10})

    def test_json_snapshot_reads_once(self):
        import hashlib
        from unittest.mock import patch
        raw=b'{"revision":"original"}'
        with patch.object(Path,"read_bytes",side_effect=[raw,AssertionError("reread")]) as reader:
            data,digest=gate.read_json_snapshot(Path(self.tmp.name)/"registry.json")
        self.assertEqual(data,{"revision":"original"})
        self.assertEqual(digest,"sha256:"+hashlib.sha256(raw).hexdigest())
        self.assertEqual(reader.call_count,1)

    def test_stale_base(self):
        self.base=self.git('rev-parse',self.base+'^')
        with self.assertRaises(gate.Blocked): self.check()
    def test_dirty(self):
        self.write('app.txt','dirty')
        with self.assertRaises(gate.Blocked): self.check()
    def test_hidden_merge_rewrite(self):
        self.write('app.txt','silently reverted'); self.git('add','-A'); self.git('commit','--amend','--no-edit'); self.candidate=self.git('rev-parse','HEAD')
        with self.assertRaisesRegex(gate.Blocked,'tree differs'): self.check()
    def test_review_required_and_bound(self):
        self.policy['protectedPaths']=['app.txt']
        with self.assertRaises(gate.Blocked): self.check()
        approval={'candidate':self.candidate,'base':self.base,'head':self.head,'repository':self.policy['repository'],'reviewedPaths':['app.txt'],'reviewReference':'fixture-review'}
        self.assertEqual(self.check(approval)['reviewPaths'],['app.txt'])
        approval['head']=self.base
        with self.assertRaises(gate.Blocked): self.check(approval)
    def test_unclassified(self):
        self.policy['impactRules'][0]['paths']=['other.txt']
        with self.assertRaises(gate.Blocked): self.check()
    def test_discovery_rejected(self):
        self.policy['suites']['smoke']['argv']=['playwright','test','--list']
        with self.assertRaises(gate.Blocked): self.check()
    def test_suite_runs(self): self.assertEqual(gate.run_suites(self.root,self.policy,self.check()),[{'id':'smoke','exitCode':0}])
    def test_privileged_suite_environment(self):
        import os
        from unittest.mock import patch
        for key in sorted(gate.PRIVILEGED_ENV):
            with self.subTest(key=key), patch.dict(os.environ,{key:"fixture-only"}):
                with self.assertRaisesRegex(gate.Blocked,"Privileged credentials"):
                    gate.run_suites(self.root,self.policy,self.check())
        policy=Path(self.tmp.name)/"policy.json"
        policy.write_text(json.dumps(self.policy),encoding="utf-8")
        output=Path(self.tmp.name)/"evidence.json"
        with patch.dict(os.environ,{"ZMIRS_CLOSURE_KEY_HEX":"fixture-only"}):
            self.assertEqual(gate.main(["candidate","--repo",str(self.root),"--base",self.base,
                "--head",self.head,"--candidate",self.candidate,"--policy",str(policy),
                "--run-suites","--evidence",str(output)]),1)
        self.assertFalse(output.exists())

    def test_suite_filters_zmirs_environment(self):
        import os
        from unittest.mock import patch
        self.policy["suites"]["smoke"]["argv"]=[sys.executable,"-c",
            "import os; assert not any(k.upper().startswith(('ZMIRS_', 'CORTEX_')) for k in os.environ)"]
        with patch.dict(os.environ,{"ZMIRS_FIXTURE_PRIVATE":"fixture-only","CORTEX_FIXTURE_PRIVATE":"fixture-only"}):
            self.assertEqual(gate.run_suites(self.root,self.policy,self.check())[0]["exitCode"],0)

    def test_suite_fails(self):
        self.policy['suites']['smoke']['argv']=[sys.executable,'-c','raise SystemExit(2)']
        with self.assertRaises(gate.Blocked): gate.run_suites(self.root,self.policy,self.check())
    def test_external_policy(self):
        with self.assertRaises(gate.Blocked): gate.external(self.root,self.root/'policy.json')
    def test_evidence_no_overwrite(self):
        p=Path(self.tmp.name)/'evidence.json'; gate.evidence_file(self.root,p,{'pass':True})
        with self.assertRaises(FileExistsError): gate.evidence_file(self.root,p,{})
    def test_governance_identity(self):
        self.git('remote','set-url','origin','https://github.com/frpboy/zerpai-governance.git')
        self.assertEqual(gate.repo_identity(self.root)[1],'frpboy/zerpai-governance')

    def test_cortex_repository_identity(self):
        for remote in ("https://github.com/ZABNIX/ZABNIX-Cortex.git",
                       "git@github.com:ZABNIX/ZABNIX-Cortex.git",
                       "ssh://git@github.com/ZABNIX/ZABNIX-Cortex"):
            self.git("remote","set-url","origin",remote)
            self.assertEqual(gate.repo_identity(self.root)[1],"ZABNIX/ZABNIX-Cortex")
        self.git("remote","set-url","origin","https://github.com/ZABNIX/ZABNIX-Cortex-copy.git")
        with self.assertRaises(gate.Blocked):gate.repo_identity(self.root)

    def test_wrong_remote(self):
        self.git('remote','set-url','origin','https://github.com/other/repo.git')
        with self.assertRaises(gate.Blocked): self.check()

class ReleaseFixture(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup); root=Path(self.tmp.name)
        self.front=root/'frontend.zip'; self.front.write_bytes(b'fixture')
        self.mig=root/'migrations'; self.mig.mkdir(); (self.mig/'001.sql').write_text('SELECT 1;'); (self.mig/'002.sql').write_text('SELECT 2;')
        self.manifest={'schemaVersion':1,'repository':'ZABNIX/zerpai-new','commit':'a'*40,'releaseId':'fixture','frontendBundleDigest':gate.sha256(self.front),'backendImageDigest':'sha256:'+'b'*64,'governancePolicyDigest':'sha256:'+'c'*64,'migrations':[{'id':x,'digest':gate.sha256(self.mig/(x+'.sql'))} for x in ('001','002')]}
        self.staging=dict(self.manifest,environment='staging',certification='PASS'); self.prod=dict(self.manifest,environment='production'); self.ledger={}
    def check(self): return gate.release_check(self.staging,self.prod,self.front,self.manifest['backendImageDigest'],self.ledger,self.mig)
    def test_pass(self): self.assertEqual(len(self.check()['pendingMigrations']),2)
    def test_wrong_commit(self):
        self.prod['commit']='d'*40
        with self.assertRaises(gate.Blocked): self.check()
    def test_wrong_frontend(self):
        self.front.write_bytes(b'wrong')
        with self.assertRaises(gate.Blocked): self.check()
    def test_migration_modified(self):
        (self.mig/'001.sql').write_text('SELECT 9;')
        with self.assertRaises(gate.Blocked): self.check()
    def test_applied_checksum(self):
        self.ledger={'001':'sha256:'+'e'*64}
        with self.assertRaises(gate.Blocked): self.check()
    def test_ledger_gap(self):
        self.ledger={'002':self.manifest['migrations'][1]['digest']}
        with self.assertRaises(gate.Blocked): self.check()
    def test_already_applied(self):
        self.ledger={'001':self.manifest['migrations'][0]['digest']}
        self.assertEqual([x['id'] for x in self.check()['pendingMigrations']],['002'])
    def test_uncertified(self):
        self.staging['certification']='FAIL'
        with self.assertRaises(gate.Blocked): self.check()

if __name__=='__main__': unittest.main()
