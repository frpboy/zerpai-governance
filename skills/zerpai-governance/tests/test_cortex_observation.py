import sys
import unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
import cortex_observation as c


class ObservationFixture(unittest.TestCase):
    def setUp(self):
        self.session="01234567-89ab-cdef-0123-456789abcdef"
        self.observation={"kind":"CODE_OBSERVATION","title":"Fixture","body":"Sanitized note","source":{"path":"a.py"}}

    def payload(self):
        with patch.object(c,"gtext",side_effect=lambda root,*a:"blob" if a[0]=="cat-file" else "a"*40):
            return c.observation_payload(Path("."),self.observation,self.session)

    def test_payload_contains_pointer_not_source(self):
        result=self.payload()
        self.assertEqual(result["blob_sha"],"a"*40)
        self.assertEqual(result["source"]["path"],"a.py")
        self.assertEqual(len(result["request_id"]),32)

    def test_secret_not_queued(self):
        self.observation["body"]="token=synthetic-secret"
        with self.assertRaises(c.require.__globals__["Blocked"]):self.payload()

    def test_sensitive_file_rejected(self):
        self.observation["source"]["path"]=".env"
        with self.assertRaises(c.require.__globals__["Blocked"]):self.payload()

    def test_raw_scope_fields_rejected(self):
        self.observation["scopeSnapshot"]={}
        with self.assertRaises(c.require.__globals__["Blocked"]):self.payload()


if __name__=="__main__":unittest.main()
