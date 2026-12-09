"""Run explicitly against a disposable PostgreSQL database, never an app DB."""
import hashlib
import hmac
from datetime import datetime, timezone
import os
import sys
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Barrier
from urllib.parse import urlsplit

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
from registry_service import Registry, Principal, Denied, canonical, auth
from migration_rehearsal import rehearse
from reliability_gate import sha256, Blocked


def fixture_dsn(value):
    endpoint=urlsplit(value)
    if (endpoint.scheme!="postgresql" or endpoint.query or endpoint.fragment or
        endpoint.hostname!="127.0.0.1" or endpoint.path!="/zmirs_fixture" or
        endpoint.username!="zmirs_fixture" or endpoint.port!=5432):
        raise RuntimeError("Only the dedicated loopback fixture database is allowed")
    # libpq environment defaults can override connection routing or session behavior.
    if any(k.upper().startswith("PG") for k in os.environ):
        raise RuntimeError("Unexpected libpq environment in destructive fixture")
    return value


class RegistryFixture(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if os.environ.get("ZMIRS_DISPOSABLE_FIXTURE") != "1":
            raise RuntimeError("Explicit disposable fixture authorization required")
        cls.key = b"fixture-closure-key-only-32-bytes!"
        cls.registry = Registry(fixture_dsn(os.environ["ZMIRS_REGISTRY_DSN"]),60,cls.key)
        with cls.registry.connect() as conn:
            identity = conn.execute("SELECT current_database() AS db,current_user AS usr,inet_server_port() AS port").fetchone()
            if identity != {"db":"zmirs_fixture","usr":"zmirs_fixture","port":5432}:
                raise RuntimeError("Unexpected fixture database identity")
        cls.registry.initialize()

    def setUp(self):
        with self.registry.connect() as c:
            c.execute("TRUNCATE zmirs_requests,zmirs_events,zmirs_tasks RESTART IDENTITY")
        repos=("zabnix/zerpai-new","zabnix/zabnix-cortex")
        self.dev = Principal("dev","developer","person-dev",{r:"developer" for r in repos})
        self.review = Principal("review","reviewer","person-review",{r:"reviewer" for r in repos})

    def scope(self,path):
        sha = "a"*40
        return dict(repository="ZABNIX/zerpai-new",base=sha,startingHead=sha,branch="fix/task",sessionId="session",objective="fixture",criteria=["C"],criterionOutcomes={"C":"expected"},resources=["file/ZABNIX/zerpai-new/"+path],paths={path:dict(base=sha,operations=["MODIFY"],regions=[[1,3]])},budget=dict(files=1,addedLines=10,deletedLines=10,hunks=3),materialUnknowns=[],registryIds=["REG-001"],requiredTests=["test"],workspace="fixture",risk="LOW",dependencies=[],exclusions=[])

    def act(self,actor,action,id,rev,key,**extra):
        return self.registry.action(actor,dict(action=action,taskId=id,revision=rev,requestId=key,**extra))

    def propose(self,id,path,dev=None):
        return self.act(dev or self.dev,"propose",id,0,"p"+id,scope=self.scope(path))

    def approve(self,id,proposal,key=None,dev=None,fence=None):
        args={"evidence":proposal["scopeDigest"]}
        if fence is not None: args["fence"]=fence
        return self.act(dev or self.dev,"approve",id,proposal["revision"],key or "a"+id,**args)

    def test_cortex_scope_repository(self):
        scope=self.scope("cortex/api.py")
        scope["repository"]="ZABNIX/ZABNIX-Cortex"
        scope["resources"]=["file/ZABNIX/ZABNIX-Cortex/cortex/api.py"]
        proposal=self.act(self.dev,"propose","Cortex",0,"cortex-propose",scope=scope)
        self.assertEqual(self.approve("Cortex",proposal)["status"],"RESERVED")

    def test_gateway_repository_membership(self):
        erp=Principal("dev","developer","person-dev",{"zabnix/zerpai-new":"developer"})
        wrong=Principal("review","reviewer","person-review",{"zabnix/zabnix-cortex":"reviewer"})
        reader=Principal("review","developer","person-review",{"zabnix/zerpai-new":"reviewer"})
        proposal=self.propose("A","a.ts",erp)
        with self.assertRaises(Denied):self.act(wrong,"approve","A",1,"wrong",evidence=proposal["scopeDigest"])
        with self.assertRaises(Denied):self.act(wrong,"inspect","A",1,"inspect")
        with self.assertRaises(Denied):self.act(reader,"approve","A",1,"reviewer",evidence=proposal["scopeDigest"])
        approved=self.act(erp,"approve","A",1,"right",evidence=proposal["scopeDigest"])
        self.assertEqual(approved["status"],"RESERVED")
        self.assertEqual(self.act(wrong,"snapshot","snapshot",0,"snapshot")["activeTasks"],[])
        self.assertEqual(len(self.act(erp,"snapshot","snapshot",0,"snapshot")["activeTasks"]),1)
        with self.assertRaises(Denied):self.propose("B","b.ts",Principal("dev","developer","person-dev",{}))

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

    def test_owner_approval_succeeds(self):
        p=self.propose("A","a.ts")
        with self.assertRaises(Denied):
            self.act(self.dev,"approve","A",1,"wrong-digest",evidence="0"*64)
        self.assertEqual(self.act(self.dev,"approve","A",1,"self",evidence=p["scopeDigest"])["status"],"RESERVED")

    def test_claim_check_stale_and_expiry(self):
        approved=self.approve("A",self.propose("A","a.ts"))
        claimed=self.act(self.dev,"claim","A",2,"claim",evidence=approved["scopeDigest"])
        self.assertEqual(self.act(self.dev,"check","A",3,"check",fence=claimed["fence"])["status"],"CURRENT_RESERVATION")
        with self.assertRaises(Denied): self.act(self.dev,"check","A",2,"old",fence=claimed["fence"])
        with self.registry.connect() as c: c.execute("UPDATE zmirs_tasks SET lease_until=clock_timestamp()-interval '1 second' WHERE id='A'")
        with self.assertRaises(Denied): self.act(self.dev,"check","A",3,"expired",fence=claimed["fence"])
        with self.assertRaises(Denied): self.approve("B",self.propose("B","a.ts"))

    def test_expired_owner_reconciliation_rotates_fence_and_preserves_scope(self):
        approved=self.approve('A',self.propose('A','a.ts'))
        claimed=self.act(self.dev,'claim','A',2,'claim-before-expiry',evidence=approved['scopeDigest'])
        with self.registry.connect() as c: c.execute("UPDATE zmirs_tasks SET lease_until=clock_timestamp()-interval '1 second' WHERE id='A'")
        evidence={'scopeDigest':approved['scopeDigest'],'reason':'owner reconciled preserved work'}
        alias=Principal('alias','developer','person-dev',self.dev.repository_roles)
        with self.assertRaises(Denied): self.act(alias,'reclaim','A',3,'wrong-owner',fence=claimed['fence'],evidence=evidence)
        other_person=Principal('dev','developer','different-person',self.dev.repository_roles)
        with self.assertRaises(Denied): self.act(other_person,'reclaim','A',3,'wrong-person',fence=claimed['fence'],evidence=evidence)
        with self.assertRaises(Denied): self.act(self.dev,'reclaim','A',3,'wrong-fence',fence='f'*64,evidence=evidence)
        with self.assertRaises(Denied): self.act(self.dev,'reclaim','A',3,'wrong-scope',fence=claimed['fence'],evidence={'scopeDigest':'0'*64,'reason':'bad'})
        with self.assertRaises(Denied): self.act(self.dev,'reclaim','A',3,'missing-reason',fence=claimed['fence'],evidence={'scopeDigest':approved['scopeDigest'],'reason':''})
        recovered=self.act(self.dev,'reclaim','A',3,'recover',fence=claimed['fence'],evidence=evidence)
        self.assertEqual(recovered['revision'],4)
        self.assertNotEqual(recovered['fence'],claimed['fence'])
        with self.assertRaises(Denied): self.act(self.dev,'check','A',4,'old-fence',fence=claimed['fence'])
        checked=self.act(self.dev,'check','A',4,'new-fence',fence=recovered['fence'])
        self.assertEqual(set(checked['scope']['paths']),{'a.ts'})
        replay=self.act(self.dev,'reclaim','A',3,'recover',fence=claimed['fence'],evidence=evidence)
        self.assertTrue(replay['replay']); self.assertFalse(replay['authorization']); self.assertNotIn('fence',replay)
        with self.assertRaises(Denied): self.approve('B',self.propose('B','a.ts'))
        with self.assertRaises(Denied): self.act(self.dev,'reclaim','A',4,'not-expired',fence=recovered['fence'],evidence=evidence)
        with self.registry.connect() as c:
            self.assertEqual(c.execute("SELECT count(*) AS n FROM zmirs_events WHERE task_id='A' AND action='reclaim'").fetchone()['n'],1)

    def test_expansion_denied_keeps_reservation(self):
        a=self.approve("A",self.propose("A","a.ts"))
        token=self.act(self.dev,"claim","A",2,"claim",evidence=a["scopeDigest"])["fence"]
        self.approve("B",self.propose("B","b.ts"))
        new=self.scope("a.ts")
        other=self.scope("b.ts")
        new["paths"].update(other["paths"]);new["resources"]+=other["resources"];new["budget"]["files"]=2
        expanded=self.act(self.dev,"expand","A",3,"expand",scope=new,fence=token)
        with self.assertRaises(Denied): self.approve("A",expanded,"expand-approval",fence=token)
        self.assertEqual(set(self.act(self.dev,"check","A",3,"check",fence=token)["scope"]["paths"]),{"a.ts"})

    def test_idempotency(self):
        p=self.propose("A","a.ts")
        replay=self.propose("A","a.ts")
        self.assertTrue(replay["replay"])
        self.assertIs(replay["authorization"],False)
        with self.assertRaises(Denied): self.propose("A","b.ts")
        self.assertFalse(p["authorization"])

    def test_alias_self_approval_denied(self):
        p=self.propose("A","a.ts")
        with self.assertRaises(Denied):
            self.act(Principal("alias","developer","person-dev",self.dev.repository_roles),"approve","A",1,"alias",evidence=p["scopeDigest"])

    def test_owner_approved_expansion_requires_fence_and_new_claim(self):
        approved=self.approve("A",self.propose("A","a.ts"))
        claim=self.act(self.dev,"claim","A",2,"claim-expansion",evidence=approved["scopeDigest"])
        scope=self.scope("a.ts"); extra=self.scope("b.ts")
        scope["paths"].update(extra["paths"]); scope["resources"]+=extra["resources"]; scope["budget"]["files"]=2
        pending=self.act(self.dev,"expand","A",3,"expand-ok",scope=scope,fence=claim["fence"])
        with self.assertRaises(Denied): self.approve("A",pending,"no-fence")
        approved=self.approve("A",pending,"owner-expansion",fence=claim["fence"])
        with self.assertRaises(Denied): self.act(self.dev,"check","A",3,"old-fence",fence=claim["fence"])
        new=self.act(self.dev,"claim","A",approved["revision"],"claim-expanded",evidence=approved["scopeDigest"])
        self.assertEqual(set(self.act(self.dev,"check","A",new["revision"],"expanded-check",fence=new["fence"])["scope"]["paths"]),{"a.ts","b.ts"})

    def test_owner_approval_audit_is_not_independent_review(self):
        self.approve("A",self.propose("A","a.ts"))
        with self.registry.connect() as c:
            event=c.execute("SELECT actor,detail FROM zmirs_events WHERE task_id=%s AND action=%s",("A","approve")).fetchone()
        self.assertEqual(event["actor"],self.dev.id)
        self.assertEqual(event["detail"]["approvalAuthority"],"OWNER")
        self.assertIs(event["detail"]["independentApproval"],False)

    def test_owner_can_reject_pending_expansion_without_losing_reservation(self):
        approved=self.approve("A",self.propose("A","a.ts"))
        claim=self.act(self.dev,"claim","A",2,"claim-reject",evidence=approved["scopeDigest"])
        new=self.scope("a.ts"); extra=self.scope("b.ts")
        new["paths"].update(extra["paths"]); new["resources"]+=extra["resources"]; new["budget"]["files"]=2
        pending=self.act(self.dev,"expand","A",3,"expand-reject",scope=new,fence=claim["fence"])
        with self.assertRaises(Denied): self.act(self.dev,"reject","A",3,"reject-wrong",evidence=pending["scopeDigest"])
        self.act(self.dev,"reject","A",3,"reject-ok",fence=claim["fence"],evidence=pending["scopeDigest"])
        current=self.act(self.dev,"check","A",3,"after-reject",fence=claim["fence"])
        self.assertEqual(set(current["scope"]["paths"]),{"a.ts"})

    def test_owner_close_requires_acceptance_and_no_pending_expansion(self):
        approved=self.approve("A",self.propose("A","a.ts"))
        claim=self.act(self.dev,"claim","A",2,"claim-close-test",evidence=approved["scopeDigest"])
        evidence=dict(scopeDigest=approved["scopeDigest"],disposition="CANCELLED_PRESERVED",ownerAccepted=False,evidenceReference="fixture")
        with self.assertRaises(Denied): self.act(self.dev,"close","A",3,"close-not-accepted",fence=claim["fence"],evidence=evidence)
        new=self.scope("a.ts"); self.act(self.dev,"expand","A",3,"pending-close",scope=new,fence=claim["fence"])
        evidence["ownerAccepted"]=True
        with self.assertRaises(Denied): self.act(self.dev,"close","A",3,"close-pending",fence=claim["fence"],evidence=evidence)

    def test_expansion_cannot_drop_resource(self):
        a=self.approve("A",self.propose("A","a.ts"))
        token=self.act(self.dev,"claim","A",2,"claim",evidence=a["scopeDigest"])["fence"]
        with self.assertRaisesRegex(Denied,"release"):
            self.act(self.dev,"expand","A",3,"expand",scope=self.scope("b.ts"),fence=token)
        with self.assertRaises(Denied):self.approve("B",self.propose("B","a.ts"))

    def test_lease_starts_on_claim(self):
        a=self.approve("A",self.propose("A","a.ts"))
        with self.registry.connect() as c:
            self.assertIsNone(c.execute("SELECT lease_until FROM zmirs_tasks WHERE id='A'").fetchone()["lease_until"])
        self.act(self.dev,"claim","A",2,"claim",evidence=a["scopeDigest"])
        with self.registry.connect() as c:
            self.assertGreater(c.execute("SELECT EXTRACT(EPOCH FROM lease_until-clock_timestamp()) AS seconds FROM zmirs_tasks WHERE id='A'").fetchone()["seconds"],50)

    def test_closure_evidence(self):
        a=self.approve("A",self.propose("A","a.ts"))
        claim=self.act(self.dev,"claim","A",2,"claim-close",evidence=a["scopeDigest"])
        with self.assertRaises(Denied):
            self.act(self.dev,"close","A",3,"arbitrary",fence=claim["fence"],evidence="unverified")
        with self.assertRaises(Denied):self.approve("B",self.propose("B","a.ts"))
        payload=dict(scopeDigest=a["scopeDigest"],disposition="CANCELLED_PRESERVED",ownerAccepted=True,evidenceReference="fixture")
        with self.assertRaises(Denied):
            self.act(self.dev,"close","A",2,"stale",fence=claim["fence"],evidence=payload)
        with self.assertRaises(Denied):
            self.act(self.review,"close","A",3,"forged",fence=claim["fence"],evidence=payload)
        self.assertEqual(self.act(self.dev,"close","A",3,"verified",fence=claim["fence"],evidence=payload)["status"],"CLOSED")

    def test_auth(self):
        config=[dict(id="dev",role="developer",personId="person-dev",tokenSha256=hashlib.sha256(b"fixture-token").hexdigest(),repositoryRoles=self.dev.repository_roles)]
        self.assertEqual(auth(config,"Bearer fixture-token"),self.dev)
        with self.assertRaises(Denied): auth(config,"Bearer wrong")


class FixtureTargetGuard(unittest.TestCase):
    def test_reject_routing_overrides(self):
        from unittest.mock import patch
        safe="postgresql://zmirs_fixture:fixture@127.0.0.1:5432/zmirs_fixture"
        with patch.dict(os.environ,{},clear=True):
            self.assertEqual(fixture_dsn(safe),safe)
            for dsn in (safe+"?host=other-host",safe+"?hostaddr=192.0.2.1",safe+"#fragment",safe.replace("127.0.0.1","example.invalid"),safe.replace(":5432",":5433")):
                with self.assertRaises(RuntimeError):fixture_dsn(dsn)
            os.environ["PGHOSTADDR"]="192.0.2.1"
            with self.assertRaises(RuntimeError):fixture_dsn(safe)


class MigrationRehearsalFixture(unittest.TestCase):
    def setUp(self):
        import tempfile
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name)
        if os.environ.get("ZMIRS_DISPOSABLE_FIXTURE")!="1":
            raise RuntimeError("Explicit disposable fixture authorization required")
        self.dsn=fixture_dsn(os.environ["ZMIRS_REGISTRY_DSN"])
        self.registry=Registry(self.dsn,60)
        with self.registry.connect() as c:
            identity=c.execute("SELECT current_database() AS db,current_user AS usr,inet_server_port() AS port").fetchone()
            if identity!={"db":"zmirs_fixture","usr":"zmirs_fixture","port":5432}:
                raise RuntimeError("Unexpected fixture identity")
            c.execute("DROP TABLE IF EXISTS public.zmirs_fixture_migration_item")
            c.execute("DROP TABLE IF EXISTS public.zmirs_migration_rehearsal_ledger")
        self.front=self.root/"bundle.zip";self.front.write_bytes(b"fixture bundle")
        self.migrations=self.root/"migrations";self.migrations.mkdir()
        (self.migrations/"001.sql").write_text("CREATE TABLE public.zmirs_fixture_migration_item (id integer PRIMARY KEY); INSERT INTO public.zmirs_fixture_migration_item VALUES (1);",encoding="utf-8")
        (self.migrations/"002.sql").write_text("ALTER TABLE public.zmirs_fixture_migration_item ADD COLUMN value integer DEFAULT 0; UPDATE public.zmirs_fixture_migration_item SET value=7;",encoding="utf-8")

    def manifest(self):
        common={"schemaVersion":1,"repository":"ZABNIX/zerpai-new","commit":"a"*40,
                "releaseId":"migration-fixture","frontendBundleDigest":sha256(self.front),
                "backendImageDigest":"sha256:"+"b"*64,"governancePolicyDigest":"sha256:"+"c"*64,
                "migrations":[{"id":p.stem,"digest":sha256(p)} for p in sorted(self.migrations.glob("*.sql"))]}
        return dict(common,environment="staging",certification="PASS"),dict(common,environment="production")

    def apply(self,manifest=None):
        staging,requested=manifest or self.manifest()
        return rehearse(self.dsn,staging,requested,self.front,staging["backendImageDigest"],self.migrations)

    def test_apply_once_and_checksum_drift(self):
        self.assertEqual(self.apply()["applied"],["001","002"])
        self.assertEqual(self.apply()["applied"],[])
        with self.registry.connect() as c:
            self.assertEqual(c.execute("SELECT value FROM public.zmirs_fixture_migration_item WHERE id=1").fetchone()["value"],7)
        (self.migrations/"001.sql").write_text("SELECT 1;",encoding="utf-8")
        with self.assertRaises(Blocked):self.apply()

    def test_concurrent_rehearsal(self):
        with ThreadPoolExecutor(2) as pool:
            results=list(pool.map(lambda _:self.apply(),range(2)))
        self.assertEqual(sorted(len(r["applied"]) for r in results),[0,2])

    def test_failure_rolls_back_schema_and_ledger(self):
        (self.migrations/"002.sql").write_text("SELECT * FROM public.zmirs_fixture_nonexistent;",encoding="utf-8")
        import psycopg
        with self.assertRaises(psycopg.Error):self.apply()
        with self.registry.connect() as c:
            self.assertIsNone(c.execute("SELECT to_regclass('public.zmirs_fixture_migration_item') AS name").fetchone()["name"])
            self.assertIsNone(c.execute("SELECT to_regclass('public.zmirs_migration_rehearsal_ledger') AS name").fetchone()["name"])

    def test_transaction_control_cannot_commit_partial_work(self):
        (self.migrations/"002.sql").write_text("COMMIT;",encoding="utf-8")
        import psycopg
        with self.assertRaises(psycopg.Error):self.apply()
        with self.registry.connect() as c:
            self.assertIsNone(c.execute("SELECT to_regclass('public.zmirs_fixture_migration_item') AS name").fetchone()["name"])


if __name__=="__main__": unittest.main()
