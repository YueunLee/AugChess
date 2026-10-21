import json
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

class V19CardSelectionContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        proc = subprocess.run(
            ["node", str(ROOT / "scripts" / "validate_v19_card_selection_contracts.cjs")],
            cwd=ROOT, capture_output=True, text=True, timeout=120,
        )
        if proc.returncode != 0:
            raise RuntimeError(proc.stderr or proc.stdout)
        cls.report = json.loads((ROOT / "data" / "v19_selection_contract_validation.json").read_text(encoding="utf-8"))

    def test_every_catalog_card_has_a_v19_contract_and_status(self):
        report = self.report
        self.assertEqual(report["catalog_count"], 275)
        self.assertEqual(report["unique_id_count"], 275)
        self.assertEqual(report["contracts_found"], 275)
        self.assertEqual(len(report["cards"]), 275)
        self.assertFalse(report["failures"])
        self.assertTrue(all(row["contract"] is not None for row in report["cards"]))

    def test_all_player_action_selection_contracts_accept_a_valid_and_reject_an_invalid_shape(self):
        report = self.report
        self.assertEqual(report["active_contracts_validated"], 189)
        self.assertEqual(report["disabled_action_contracts_validated"], 1)
        for row in report["cards"]:
            if row["status"] in {"active-action-contract-validated", "disabled-action-contract-validated"}:
                with self.subTest(card=row["id"]):
                    self.assertTrue(row["valid_selection_accepted"])
                    self.assertTrue(row["valid_contract_accepted"])
                    self.assertTrue(row["action_schema_accepted"])
                    self.assertTrue(row["invalid_selection_rejected"])

    def test_passive_acquisition_contracts_are_not_misclassified_as_player_actions(self):
        report = self.report
        self.assertEqual(report["acquisition_only"], 82)
        self.assertEqual(report["disabled_acquisition_only"], 3)
        for row in report["cards"]:
            if row["contract"]["kind"] == "on_acquire":
                self.assertEqual(row["activation"], "PASSIVE")

if __name__ == "__main__":
    unittest.main()
