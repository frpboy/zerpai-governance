import sys
import unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
import cortex_session as s


class SessionFixture(unittest.TestCase):
    def setUp(self):
        self.binding={"taskId":"T","revision":3,"fence":"a"*64,"url":"https://example.invalid/v1/action"}
        self.scope={"taskId":"T"}
        self.base="b"*40
        self.checked={"repository":"ZABNIX/ZABNIX-Cortex","branch":"task/T","base":self.base,"worktreeFingerprint":"fixture"}
        self.result={"reservationAuthority":"ATCP","taskId":"T","repository":"ZABNIX/ZABNIX-Cortex",
                     "branch":"task/T","baseline":self.base,"session":"fixture-session"}
        self.base_url="https://example.invalid";self.calls=0

    @property
    def base(self):return self._base
    @base.setter
    def base(self,value):self._base=value

    def run_link(self,result=None,changes=None):
        client=s.SessionClient(self.base_url,"fixture")
        with patch.object(client,"call",return_value=self.result if result is None else result) as call,patch.object(s,"inspect_current",side_effect=changes or [self.checked,self.checked]):
            out=s.linked_session(Path("."),self.scope,self.binding,client)
            call.assert_called_once_with("/api/v1/governance/session",{"taskId":"T","revision":3,"fence":"a"*64})
            return out

    def test_link_bound_not_authority(self):
        result=self.run_link()
        self.assertFalse(result["writeAuthorized"])
        self.assertNotIn("fence",result)

    def test_wrong_gateway(self):
        self.binding["url"]="https://other.invalid/v1/action"
        with self.assertRaises(s.Blocked if hasattr(s,"Blocked") else Exception):self.run_link()

    def test_changed_scope(self):
        with self.assertRaisesRegex(Exception,"changed"):self.run_link(changes=[self.checked,dict(self.checked,worktreeFingerprint="changed")])

    def test_wrong_task_or_repo(self):
        for result in (dict(self.result,taskId="other"),dict(self.result,repository="other"),dict(self.result,branch="other")):
            with self.assertRaisesRegex(Exception,"Unexpected"):self.run_link(result=result)


if __name__=="__main__":unittest.main()
