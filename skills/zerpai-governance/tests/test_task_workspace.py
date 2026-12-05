import sys
import tempfile
import unittest
import subprocess
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
from task_workspace import prepare, local_snapshot, Blocked


class TaskWorkspace(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.parent=Path(self.tmp.name).resolve()
        self.repo=self.parent/"source";self.repo.mkdir()
        self.run_git("init","-b","main")
        self.run_git("config","user.name","fixture")
        self.run_git("config","user.email","fixture@example.invalid")
        self.run_git("config","core.autocrlf","false")
        self.run_git("remote","add","origin","https://github.com/ZABNIX/zerpai-new.git")
        (self.repo/"a.txt").write_text("baseline\n",encoding="utf-8")
        (self.repo/"b.txt").write_text("baseline\n",encoding="utf-8")
        (self.repo/".gitignore").write_text("private.local\n",encoding="utf-8")
        self.run_git("add",".");self.run_git("commit","-qm","baseline")
        self.base=self.run_git("rev-parse","HEAD")
        (self.repo/"a.txt").write_text("staged\n",encoding="utf-8");self.run_git("add","a.txt")
        (self.repo/"b.txt").write_text("unstaged\n",encoding="utf-8")
        (self.repo/"untracked.txt").write_text("untracked\n",encoding="utf-8")
        (self.repo/"private.local").write_text("fixture private data\n",encoding="utf-8")

    def run_git(self,*args):
        return subprocess.check_output(["git","-C",str(self.repo),*args],text=True,stderr=subprocess.STDOUT).strip()

    def test_preserves_dirty_checkout(self):
        before=local_snapshot(self.repo,["private.local"])
        dest=self.parent/"isolated"
        result=prepare(self.repo,dest,"task/fixture",self.base,["private.local"],resolve=lambda _:self.base)
        self.assertEqual(result["before"]["fingerprint"],result["after"]["fingerprint"])
        self.assertEqual(before["fingerprint"],local_snapshot(self.repo,["private.local"])["fingerprint"])
        self.assertEqual((dest/"a.txt").read_text().strip(),"baseline")
        self.assertFalse((dest/"untracked.txt").exists())
        self.assertFalse(result["writeAuthorized"])
        self.assertEqual(self.run_git("branch","--show-current"),"main")

    def test_stale_baseline_does_not_create_checkout(self):
        dest=self.parent/"isolated"
        with self.assertRaisesRegex(Blocked,"Canonical main moved"):
            prepare(self.repo,dest,"task/fixture",self.base,resolve=lambda _:"0"*40)
        self.assertFalse(dest.exists())

    def test_existing_destination_untouched(self):
        dest=self.parent/"existing";dest.mkdir()
        (dest/"keep.txt").write_text("keep")
        with self.assertRaisesRegex(Blocked,"already exists"):
            prepare(self.repo,dest,"task/fixture",self.base,resolve=lambda _:self.base)
        self.assertEqual((dest/"keep.txt").read_text(),"keep")

    def test_ignored_file_changes_detected_when_selected(self):
        old=local_snapshot(self.repo,["private.local"])["fingerprint"]
        (self.repo/"private.local").write_text("changed")
        self.assertNotEqual(old,local_snapshot(self.repo,["private.local"])["fingerprint"])


if __name__=="__main__":unittest.main()
