import json,os,subprocess,tempfile,unittest
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor

GATE=Path(__file__).resolve().parents[1]/'scripts'/'quality-gate.ps1'
class CortexGate(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name); self.repo=self.root/'repo'; self.repo.mkdir()
        def git(*args): subprocess.run(['git','-C',str(self.repo),*args],check=True,capture_output=True)
        git('init','-q','-b','task/fixture');git('config','user.name','Fixture');git('config','user.email','fixture@example.invalid');git('remote','add','origin','https://github.com/ZABNIX/ZABNIX-Cortex.git')
        (self.repo/'tests').mkdir();(self.repo/'scripts').mkdir()
        for f in ('requirements.txt','requirements-dev.txt'): (self.repo/f).write_text('')
        (self.repo/'tests'/'test_example.py').write_text('def test_fixture(): assert True\n')
        (self.repo/'scripts'/'demo.py').write_text('print("synthetic demo")\n')
        git('add','.');git('commit','-qm','fixture')
        self.env=dict(os.environ,ZERPAI_GOVERNANCE_DATA_DIR=str(self.root/'data'))
        self.env.pop('ZERPAI_ZMIRS_REQUIRE_REGISTRY',None)
    def run_gate(self,mode='Baseline',*extra):
        return subprocess.run(['pwsh','-NoProfile','-File',str(GATE),'-Mode',mode,'-Scope','CortexOnly','-CortexRoot',str(self.repo),*extra],capture_output=True,text=True,env=self.env,timeout=90)
    def test_unsupported_modes_fail_closed(self):
        for mode in ('PrePush','MergeCandidate','Full'):
            result=self.run_gate(mode);self.assertNotEqual(result.returncode,0);self.assertIn('CortexOnly supports Baseline only',result.stdout+result.stderr)
    def test_baseline_executes_suites(self):
        result=self.run_gate();self.assertEqual(result.returncode,0,result.stdout+result.stderr)
        self.assertIn('CORTEX-PYTEST',result.stdout);self.assertIn('CORTEX-DEMO',result.stdout)
    def test_required_registry_cannot_be_bypassed(self):
        self.env['ZERPAI_ZMIRS_REQUIRE_REGISTRY']='1'
        result=self.run_gate();self.assertNotEqual(result.returncode,0);self.assertIn('Registry-required',result.stdout+result.stderr)
    def test_lookalike_remote_rejected(self):
        subprocess.run(['git','-C',str(self.repo),'remote','set-url','origin','https://github.com/ZABNIX/ZABNIX-Cortex-fake'],check=True)
        result=self.run_gate();self.assertNotEqual(result.returncode,0);self.assertIn('Cortex repository identity mismatch',result.stdout+result.stderr)
    def test_native_failure_fails_gate(self):
        (self.repo/'scripts'/'demo.py').write_text('import sys;sys.exit(7)\n')
        result=self.run_gate('Baseline','-AllowDirtyBaseline');self.assertNotEqual(result.returncode,0);self.assertIn('CORTEX-DEMO',result.stdout+result.stderr)
        records=list((self.root/'data'/'runs').glob('*.json')); self.assertEqual(len(records),1)
        checks=json.loads(records[0].read_text(encoding='utf-8-sig'))['checks']
        self.assertTrue(any(x['id']=='CORTEX-DEMO' and x['status']=='FAIL' and x['exitCode']==7 for x in checks))
    def test_native_timeout_fails_closed(self):
        (self.repo/'scripts'/'demo.py').write_text('import time;time.sleep(10)\n')
        result=self.run_gate('Baseline','-AllowDirtyBaseline','-CommandTimeoutSeconds','1');self.assertNotEqual(result.returncode,0)
        records=list((self.root/'data'/'runs').glob('*.json'));self.assertEqual(len(records),1)
        checks=json.loads(records[0].read_text(encoding='utf-8-sig'))['checks']
        self.assertTrue(any(x['id']=='CORTEX-DEMO' and x['status']=='BLOCKED' and x['exitCode']==124 for x in checks))
    def test_concurrent_evidence_is_exclusive(self):
        with ThreadPoolExecutor(2) as pool: results=list(pool.map(lambda _:self.run_gate('PrePush'),range(2)))
        files=list((self.root/'data'/'runs').glob('*.json'));self.assertEqual(len(files),2)
        self.assertTrue(all(json.loads(p.read_text(encoding='utf-8-sig'))['status']=='BLOCKED' for p in files))

if __name__=='__main__':unittest.main()
