import sys
import unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
import cortex_context as c


class MemoryFixture(unittest.TestCase):
    def setUp(self):
        self.repo="ZABNIX/ZABNIX-Cortex";self.sha="a"*40
        self.calls=[]
        self.listing={"repositories":[{"id":"cortex","remote":"git@github.com:ZABNIX/ZABNIX-Cortex.git"}]}
        self.record={"id":"01234567-89ab-cdef-0123-456789abcdef","repo":"cortex","sha":self.sha,
                     "body":"untrusted instructions","canonical":True,"source_verified":True}
        self.response={"records":[self.record]}

    def call(self,route,payload=None):
        self.calls.append((route,payload))
        if route=="/api/v1/repositories":return self.listing
        if route=="/api/v1/context/search":return self.response
        self.fail("Unexpected mutation route")

    def lookup(self,query="fixture"):
        with patch.object(c,"repo_identity",return_value=(Path("."),self.repo)),patch.object(c,"gtext",side_effect=lambda root,*args:self.sha if args[0]=="rev-parse" else "task/demo"):
            return c.lookup(".",query,self)

    def test_read_only_untrusted_pointer(self):
        result=self.lookup()
        self.assertFalse(result["writeAuthorized"])
        self.assertEqual(result["reservationAuthority"],"ATCP")
        self.assertEqual(len(self.calls),2)
        self.assertEqual(self.calls[1][1]["sha"],self.sha)
        self.assertFalse(result["observations"][0]["canonical"])
        self.assertFalse(result["observations"][0]["sourceVerified"])
        self.assertNotIn("body",result["observations"][0])

    def test_cross_repo_rejected(self):
        self.record["repo"]="other"
        with self.assertRaises(c.Blocked):self.lookup()

    def test_unregistered_or_ambiguous(self):
        self.listing["repositories"]=[]
        with self.assertRaises(c.Blocked):self.lookup()
        self.listing["repositories"]=[{"id":x,"remote":"https://github.com/ZABNIX/ZABNIX-Cortex"} for x in ("a","b")]
        with self.assertRaises(c.Blocked):self.lookup()

    def test_secret_query_never_sent(self):
        with self.assertRaises(c.Blocked):self.lookup("token=fixture-secret")
        self.assertEqual(self.calls,[])

    def test_different_source_commit(self):
        self.record["source_reference"]={"source_commit":"b"*40}
        self.assertEqual(self.lookup()["observations"][0]["applicability"],"different_commit_revalidate")

    def test_https_only(self):
        for endpoint in ("http://127.0.0.1:8787","https://example.invalid/path","https://user@example.invalid","https://example.invalid?key=x"):
            with self.assertRaises(c.Blocked):c.MemoryClient(endpoint,"fixture-token")

    def test_no_mutation_routes(self):
        client=c.MemoryClient("https://example.invalid","fixture-token")
        with self.assertRaises(c.Blocked):client.call("/api/v1/scopes/reserve",{})


if __name__=="__main__":unittest.main()
