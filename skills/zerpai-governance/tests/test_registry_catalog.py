import json
import sys
import tempfile
import unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
from registry_catalog import catalogue, REGISTRY


class RegistryCatalogue(unittest.TestCase):
    def test_preserve_history_and_proposed_rules(self):
        data=catalogue()
        self.assertEqual(sum(r["kind"]=="REG" for r in data["records"].values()),22)
        self.assertEqual(sum(r["kind"]=="INV" for r in data["records"].values()),10)
        self.assertTrue(all(r["testStatus"]=="NOT_RUN" and r["status"]!="VERIFIED" for r in data["records"].values()))
        self.assertEqual(data["records"]["REG-001"]["historicalStatus"],"IMPLEMENTED")
        self.assertEqual(data["revision"],catalogue()["revision"])

    def test_alternate_source_provenance(self):
        original=json.loads(REGISTRY.read_text(encoding="utf-8"))
        original["regressions"][0]["title"]="alternate fixture"
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/"registry.json"
            path.write_text(json.dumps(original),encoding="utf-8")
            record=catalogue(path)["records"]["REG-001"]
            self.assertEqual(record["source"]["path"],str(path.resolve()))
            self.assertEqual(record["title"],"alternate fixture")

    def test_missing_historical_id(self):
        original=json.loads(REGISTRY.read_text(encoding="utf-8"))
        original["regressions"].pop()
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/"registry.json"
            path.write_text(json.dumps(original),encoding="utf-8")
            with self.assertRaisesRegex(ValueError,"identities"):catalogue(path)


if __name__=="__main__":unittest.main()
