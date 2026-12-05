import hashlib
import sys
import tempfile
import unittest
from pathlib import Path
from zipfile import ZipFile
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
from handoff_source import verified_documents, DIGESTS


class HandoffSource(unittest.TestCase):
    def test_exact_bytes_and_modified_document(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/"source.zip";raw=b"exact original\r\n"
            expected={"source.md":hashlib.sha256(raw).hexdigest()}
            with ZipFile(path,"w") as z:z.writestr("source.md",raw)
            self.assertEqual(verified_documents(path,expected)["source.md"].encode(),raw)
            with ZipFile(path,"w") as z:z.writestr("source.md",b"modified")
            with self.assertRaisesRegex(ValueError,"digest mismatch"):verified_documents(path,expected)

    def test_unexpected_members_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/"source.zip"
            with ZipFile(path,"w") as z:z.writestr("../unexpected",b"fixture")
            with self.assertRaisesRegex(ValueError,"Unexpected"):verified_documents(path)

    def test_all_nine_source_members_pinned(self):
        self.assertEqual(len(DIGESTS),9)
        self.assertTrue(all(len(v)==64 for v in DIGESTS.values()))


if __name__=="__main__":unittest.main()
