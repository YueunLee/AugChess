import unittest
from augment_chess.gui import _api
from augment_chess.engine import initial_state


class GuiApiTests(unittest.TestCase):
    def test_default_position_and_move_generation(self):
        default = _api({}, "/api/default")
        self.assertTrue(default["ok"])
        result = _api({"state": default["state"]}, "/api/moves")
        self.assertEqual(result["legal_action_count"], 20)
        self.assertEqual(result["state"]["turn"], "white")

    def test_state_in_and_apply_move(self):
        raw = initial_state().to_dict()
        result = _api({"state": raw, "action": {"type": "move", "from": "e2", "to": "e4"}}, "/api/apply")
        self.assertEqual(result["state"]["turn"], "black")
        self.assertNotIn("e2", result["state"]["board"])
        self.assertEqual(result["state"]["board"]["e4"]["kind"], "P")

    def test_normalize_applies_supported_acquisition_passive(self):
        raw = initial_state().to_dict()
        raw["cards"]["white"].append({"id": "iqp", "used": False, "acquired_turn_count": 0})
        result = _api({"state": raw}, "/api/normalize")
        self.assertNotIn("c7", result["state"]["board"])
        self.assertNotIn("e7", result["state"]["board"])

    def test_card_catalog_and_python_handler_registry_cover_all_catalog_ids(self):
        result = _api({}, "/api/cards")
        self.assertFalse(result["not_indexed_complete_deck"])
        self.assertTrue(result["catalog_extraction_complete"])
        self.assertTrue(result["handler_registry_complete"])
        self.assertFalse(result["custom_engine_complete"])
        self.assertFalse(result["official_semantic_parity_verified"])
        self.assertEqual(result["implemented"], 275)
        self.assertEqual(result["tested"], 275)
        self.assertEqual(result["total_indexed"], 275)
        self.assertEqual(len(result["cards"]), 275)

    def test_unsupported_cards_fail_explicitly(self):
        raw = initial_state().to_dict()
        raw["cards"]["white"].append({"id": "not_in_registry", "used": False, "acquired_turn_count": 0})
        with self.assertRaises(NotImplementedError):
            _api({"state": raw}, "/api/moves")

    def test_json_load_does_not_clear_resolved_history(self):
        raw = initial_state().to_dict()
        raw["history"] = ["history-marker"]
        result = _api({"state": raw}, "/api/load")
        self.assertEqual(result["state"]["history"], ["history-marker"])


if __name__ == "__main__":
    unittest.main()
