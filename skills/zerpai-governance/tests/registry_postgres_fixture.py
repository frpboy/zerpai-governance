"""Run explicitly against a disposable PostgreSQL database, never an app DB."""
import hashlib
import os
import sys
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Barrier

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
from registry_service import Registry, Principal, Denied, canonical, auth


class RegistryFixture(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if os.environ.get("ZMIRS_DISPOSABLE_FIXTURE") != "1":
            raise RuntimeError("Explicit disposable fixture authorization required")
        cls.registry = Registry(os.environ["ZMIRS_REGISTRY_DSN"],60)
        from urllib.parse import urlsplit
        endpoint = urlsplit(os.environ["ZMIRS_REGISTRY_DSN"])
        if endpoint.hostname not in ("127.0.0.1", "localhost") or endpoint.path != "/zmirs_fixture" or endpoint.username != "zmirs_fixture":
            raise RuntimeError("Only the dedicated loopback fixture database is allowed")
        with cls.registry.connect() as conn:
            identity = conn.execute("SELECT current_database() AS db,current_user AS usr").fetchone()
            if identity != {"db":"zmirs_fixture","usr":"zmirs_fixture"}:
                raise RuntimeError("Unexpected fixture database identity")
        cls.registry.initialize()

    def setUp(self):
        with self.registry.connect() as c:
            c.execute("TRUNCATE zmirs_requests,zmirs_events,zmirs_tasks RESTART IDENTITY")
        self.dev = Principal("dev","developer")
        self.review = Principal("review","reviewer")

    def scope(self,path):
        sha = "a"*40
        return dict(repository="ZABNIX/zerpai-new",base=sha,startingHead=sha,branch="fix/task",sessionId="session",objective="fixture",criteria=["C"],criterionOutcomes={"C":"expected"},resources=["file/ZABNIX/zerpai-new/"+path],paths={path:dict(base=sha,operations=["MODIFY"],regions=[[1,3]])},budget=dict(files=1,addedLines=10,deletedLines=10,hunks=3),materialUnknowns=[],registryIds=["REG-001"],requiredTests=["test"],workspace="fixture",risk="LOW",dependencies=[],exclusions=[])

    def act(self,actor,action,id,rev,key,**extra):
        return self.registry.action(actor,dict(action=action,taskId=id,revision=rev,requestId=key,**extra))

    def propose(self,id,path,dev=None):
        return self.act(dev or self.dev,"propose",id,0,"p"+id,scope=self.scope(path))

    def approve(self,id,proposal,key=None):
        return self.act(self.review,"approve",id,proposal["revision"],key or "a"+id,evidence=proposal["scopeDigest"])

    def test_parallel_incompatible(self):
        p1=self.propose("A","a.ts");p2=self.propose("B","A.ts")
        barrier=Barrier(2)
        def attempt(id,p):
            barrier.wait(timeout=5)
            try: self.approve(id,p);return True
            except Denied: return False
        with ThreadPoolExecutor(2) as pool:
            f1=pool.submit(attempt,"A",p1);f2=pool.submit(attempt,"B",p2)
            self.assertEqual(sorted([f1.result(),f2.result()]),[False,True])

    def test_nonconflicting(self):
        self.approve("A",self.propose("A","a.ts"))
        self.approve("B",self.propose("B","b.ts"))

    def test_self_approval_denied(self):
        p=self.propose("A","a.ts")
        with self.assertRaises(Denied):
            self.act(Principal("dev","reviewer"),"approve","A",1,"self",evidence=p["scopeDigest"])

    def test_claim_check_stale_and_expiry(self):
        approved=self.approve("A",self.propose("A","a.ts"))
        claimed=self.act(self.dev,"claim","A",2,"claim",evidence=approved["scopeDigest"])
        self.assertEqual(self.act(self.dev,"check","A",3,"check",fence=claimed["fence"])["status"],"CURRENT_RESERVATION")
        with self.assertRaises(Denied): self.act(self.dev,"check","A",2,"old",fence=claimed["fence"])
        with self.registry.connect() as c: c.execute("UPDATE zmirs_tasks SET lease_until=clock_timestamp()-interval '1 second' WHERE id='A'")
        with self.assertRaises(Denied): self.act(self.dev,"check","A",3,"expired",fence=claimed["fence"])
        with self.assertRaises(Denied): self.approve("B",self.propose("B","a.ts"))

    def test_expansion_denied_keeps_reservation(self):
        a=self.approve("A",self.propose("A","a.ts"))
        token=self.act(self.dev,"claim","A",2,"claim",evidence=a["scopeDigest"])["fence"]
        self.approve("B",self.propose("B","b.ts"))
        expanded=self.act(self.dev,"expand","A",3,"expand",scope=self.scope("b.ts"),fence=token)
        with self.assertRaises(Denied): self.approve("A",expanded,"expand-approval")
        self.assertEqual(set(self.act(self.dev,"check","A",3,"check",fence=token)["scope"]["paths"]),{"a.ts"})

    def test_idempotency(self):
        p=self.propose("A","a.ts")
        self.assertTrue(self.propose("A","a.ts")["replay"])
        with self.assertRaises(Denied): self.propose("A","b.ts")
        self.assertFalse(p["authorization"])

    def test_auth(self):
        config=[dict(id="dev",role="developer",tokenSha256=hashlib.sha256(b"fixture-token").hexdigest())]
        self.assertEqual(auth(config,"Bearer fixture-token"),self.dev)
        with self.assertRaises(Denied): auth(config,"Bearer wrong")


if __name__=="__main__": unittest.main()
