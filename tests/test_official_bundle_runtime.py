from __future__ import annotations
import json
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

class OfficialBundleRuntimeTests(unittest.TestCase):
    def test_source_backed_runtime_smoke(self):
        result = subprocess.run(
            ["node", str(ROOT / "scripts" / "test_official_bundle_runtime.cjs")],
            cwd=ROOT, text=True, capture_output=True, timeout=120,
        )
        self.assertEqual(result.returncode, 0, msg=result.stderr or result.stdout)
        report = json.loads(result.stdout)
        self.assertTrue(report["ok"])
        self.assertEqual(report["catalog_count"], 275)
        self.assertEqual(report["unique_card_ids"], 275)
        self.assertEqual(report["source_sha256"], "ab30934de0ae28caa5988dea17f29088f1ddda2cf961458db9b022aee5a8a47d")
        self.assertTrue(all(report["checks"].values()))

    def test_every_catalog_card_has_a_runtime_smoke_record(self):
        raw = json.loads((ROOT / "data" / "cards.json").read_text(encoding="utf-8"))
        rows = raw["cards"]
        self.assertEqual(len(rows), 275)
        self.assertEqual(len({row["id"] for row in rows}), 275)
        self.assertTrue(all("source_runtime_smoke_test" in row["implementation"] for row in rows))
        smoke = json.loads((ROOT / "data" / "source_runtime_card_smoke_audit.json").read_text(encoding="utf-8"))
        self.assertEqual(smoke["enabled_smoke_passed"], 248)
        self.assertEqual(smoke["enabled_smoke_unresolved"], 23)
        self.assertEqual(smoke["statuses"]["disabled-by-source-catalog"], 4)

if __name__ == "__main__":
    unittest.main()
